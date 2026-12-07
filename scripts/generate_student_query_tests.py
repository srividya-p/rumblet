"""Generate the student-facing rumblet-tests corpus from tests/queries."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

_ERROR_CATEGORY = re.compile(r"\b(Static|Dynamic)Error\b")
_BOOLEAN_LOGIC_CASES = (*range(12, 20), 21, 22)


@dataclass(frozen=True)
class Suite:
    order_number: int
    source_slice: int | None
    section: str
    name: str
    fixture: str
    source_cases: tuple[int, ...]

    @property
    def directory(self) -> str:
        return f"{self.section}/{self.order_number:02d}-{self.name}"


def _case_range(stop: int) -> tuple[int, ...]:
    return tuple(range(1, stop + 1))


SUITES = (
    Suite(1, 5, "required", "atomic-literals", "slice05", _case_range(19)),
    Suite(2, 6, "required", "parenthesized-expressions", "slice06", _case_range(13)),
    Suite(3, 7, "required", "arithmetic", "slice07", _case_range(28)),
    Suite(4, 8, "required", "comma-expressions", "slice08", _case_range(10)),
    Suite(5, 9, "required", "object-constructors", "slice09", _case_range(15)),
    Suite(6, 10, "required", "array-constructors", "slice10", _case_range(11)),
    Suite(7, 11, "required", "object-and-array-navigation", "slice11", _case_range(24)),
    # Keep only the boolean-logic cases from the broader slice-12 regression set.
    Suite(8, 12, "required", "boolean-logic", "slice12", _BOOLEAN_LOGIC_CASES),
    Suite(9, 13, "required", "value-comparisons", "slice13", _case_range(15)),
    Suite(10, 14, "required", "instance-tests", "slice14", _case_range(9)),
    Suite(11, 15, "required", "conditional-expressions", "slice15", _case_range(10)),
    Suite(12, 16, "required", "variables-and-let", "slice16", _case_range(22)),
    Suite(13, 17, "required", "for-expressions", "slice17", _case_range(12)),
    Suite(14, 18, "required", "where-clauses", "slice18", _case_range(12)),
    Suite(15, 19, "required", "flwor-expressions", "slice19", _case_range(24)),
    Suite(16, 20, "required", "static-function-calls", "slice20", tuple(range(9, 13))),
    Suite(17, 20, "optional", "function-library", "slice20", _case_range(8)),
    Suite(18, 21, "optional", "json-file", "slice21", _case_range(14)),
    Suite(19, None, "optional", "stress-and-resource-limits", "query_limits", _case_range(18)),
)


def _safe_relative_path(name: str) -> Path:
    path = Path(name)
    if path.is_absolute() or not path.parts or ".." in path.parts:
        raise ValueError(f"unsafe relative path: {name!r}")
    return path


def build_corpus(fixtures_root: Path) -> dict[str, bytes]:
    """Build a relative-path-to-bytes map for the complete student corpus."""
    generated: dict[str, bytes] = {}
    repository_root = fixtures_root.resolve().parents[1]
    order_numbers = [suite.order_number for suite in SUITES]
    if order_numbers != list(range(1, len(SUITES) + 1)):
        raise ValueError("SUITES must have consecutive order numbers starting at 1")
    source_slices = [
        suite.source_slice if suite.source_slice is not None else float("inf")
        for suite in SUITES
    ]
    if source_slices != sorted(source_slices):
        raise ValueError("SUITES must be ordered by ascending source slice")

    def add_file(path: Path, contents: str) -> None:
        relative = path.as_posix()
        if relative in generated:
            raise ValueError(f"duplicate generated path: {relative}")
        generated[relative] = contents.encode("utf-8")

    for suite in SUITES:
        fixture_path = fixtures_root / suite.fixture / "cases.json"
        fixture_data = json.loads(fixture_path.read_text(encoding="utf-8"))
        cases = fixture_data["cases"]

        for output_number, source_number in enumerate(suite.source_cases, start=1):
            if source_number > len(cases):
                raise ValueError(
                    f"{suite.fixture}: case {source_number} does not exist"
                )
            case = cases[source_number - 1]
            expression = case["expr"]
            if "example" in case:
                example_path = (
                    repository_root / _safe_relative_path(case["example"])
                ).resolve()
                if repository_root not in example_path.parents or not example_path.is_file():
                    raise ValueError(f"invalid example query path: {case['example']}")
                example_expression = example_path.read_text(encoding="utf-8")
                if expression != example_expression:
                    raise ValueError(
                        f"{case['example']}: query differs from its slice-19 fixture"
                    )
                expression = example_expression
            if "repeat_suffix" in case:
                expression += case["repeat_suffix"] * case["repetitions"]

            case_dir = Path(suite.directory) / f"{output_number:03}"
            add_file(case_dir / "query.rq", expression)

            if case.get("exit_code", 0) == 0:
                if "stdout" not in case:
                    raise ValueError(
                        f"{suite.fixture}: case {source_number} has no stdout"
                    )
                add_file(case_dir / "expected.out", case["stdout"])
            else:
                match = _ERROR_CATEGORY.search(case.get("stderr", ""))
                if match is None:
                    raise ValueError(
                        f"{suite.fixture}: case {source_number} has no error category"
                    )
                add_file(
                    case_dir / "expected.error",
                    match.group(1).lower() + "\n",
                )

            for name, contents in case.get("files", {}).items():
                add_file(case_dir / _safe_relative_path(name), contents)

    return generated


def _tree_contents(directory: Path) -> dict[str, bytes]:
    return {
        path.relative_to(directory).as_posix(): path.read_bytes()
        for path in directory.rglob("*")
        if path.is_file()
    }


def compare_corpus(directory: Path, expected: dict[str, bytes]) -> list[str]:
    if not directory.is_dir():
        return [f"output directory does not exist: {directory}"]

    actual = _tree_contents(directory)
    differences = []
    for name in sorted(expected.keys() - actual.keys()):
        differences.append(f"missing: {name}")
    for name in sorted(actual.keys() - expected.keys()):
        differences.append(f"unexpected: {name}")
    for name in sorted(expected.keys() & actual.keys()):
        if actual[name] != expected[name]:
            differences.append(f"content differs: {name}")

    expected_dirs = {
        parent.as_posix()
        for name in expected
        for parent in Path(name).parents
        if parent.as_posix() != "."
    }
    actual_dirs = {
        path.relative_to(directory).as_posix()
        for path in directory.rglob("*")
        if path.is_dir()
    }
    differences.extend(f"unexpected directory: {name}" for name in sorted(actual_dirs - expected_dirs))
    return differences


def write_corpus(
    destination: Path, generated: dict[str, bytes], *, force: bool = False
) -> None:
    if destination.exists() and not force:
        raise FileExistsError(
            f"{destination} already exists; use --force to replace it"
        )
    if destination.is_symlink() or (destination.exists() and not destination.is_dir()):
        raise ValueError(f"output path must be a directory, not a file or symlink: {destination}")

    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix=f".{destination.name}-", dir=destination.parent
    ) as temporary:
        staging = Path(temporary) / destination.name
        staging.mkdir()
        for name, contents in generated.items():
            path = staging / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(contents)

        if destination.exists():
            shutil.rmtree(destination)
        staging.replace(destination)


def main() -> int:
    repository_root = Path(__file__).resolve().parents[1]
    project_files = (repository_root / "project_files").resolve()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=project_files / "rumblet-tests",
        help="destination under project_files (default: project_files/rumblet-tests)",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--check",
        action="store_true",
        help="compare the existing corpus without writing files",
    )
    mode.add_argument(
        "--force",
        action="store_true",
        help="replace an existing output directory",
    )
    args = parser.parse_args()

    destination = args.output.resolve()
    if destination == project_files or project_files not in destination.parents:
        parser.error(f"--output must be a directory beneath {project_files}")

    generated = build_corpus(repository_root / "tests" / "queries")
    if args.check:
        differences = compare_corpus(destination, generated)
        if differences:
            print("\n".join(differences), file=sys.stderr)
            print(f"Found {len(differences)} corpus difference(s).", file=sys.stderr)
            return 1
        print(f"Verified {len(generated)} files in {destination}.")
        return 0

    try:
        write_corpus(destination, generated, force=args.force)
    except (FileExistsError, OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    print(f"Generated {len(generated)} files in {destination}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
