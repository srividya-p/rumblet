"""Postfix navigation query cases and iterator lifecycle."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from rumblet.__main__ import main
from rumblet.context import DynamicContext
from rumblet.engine import evaluate
from rumblet.errors import DynamicError
from rumblet.runtime import (
    ArrayLookupIterator,
    EmptySequenceIterator,
    LiteralIterator,
    ObjectLookupIterator,
    VariableIterator,
)
from rumblet.sequence import Sequence
from rumblet.values import NULL, ArrayValue, NumberValue, ObjectValue

CASES = json.loads((Path(__file__).parent / "queries/slice11/cases.json").read_text())["cases"]


class NavigationTests(unittest.TestCase):
    def test_query_cases(self):
        for case in CASES:
            with self.subTest(expression=case["expr"]):
                stdout, stderr = io.StringIO(), io.StringIO()
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    exit_code = main(["run", "--expr", case["expr"]])
                self.assertEqual((exit_code, stdout.getvalue(), stderr.getvalue()),
                                 (case["exit_code"], case["stdout"], case["stderr"]))

    def test_chain_preserves_value_identity_across_reset_and_reopen(self):
        member = ObjectValue({})
        source = LiteralIterator(ObjectValue({"items": ArrayValue([member])}))
        lookup = ArrayLookupIterator(
            ObjectLookupIterator(source, "items"), LiteralIterator(NumberValue(0)),
        )
        for _ in range(2):
            lookup.open()
            try:
                for _ in range(2):
                    self.assertIs(lookup.next(), member)
                    with self.assertRaises(StopIteration):
                        lookup.next()
                    lookup.reset()
            finally:
                lookup.close()

    def test_deep_lookup_chain(self):
        depth = 1500
        expression = "[" * depth + "null" + "]" * depth + "[0]" * depth
        self.assertEqual(tuple(evaluate(expression)), (NULL,))

    def test_empty_source_never_opens_index(self):
        class UnusedIndex(LiteralIterator):
            def _restart(self):
                raise AssertionError("index opened for an empty source")

        lookup = ArrayLookupIterator(EmptySequenceIterator(), UnusedIndex(NumberValue(0)))
        lookup.open()
        try:
            with self.assertRaises(StopIteration):
                lookup.next()
        finally:
            lookup.close()

    def test_failed_index_closes_children_and_can_reset_with_new_context(self):
        source = LiteralIterator(ArrayValue([NULL]))
        index = VariableIterator("index")
        lookup = ArrayLookupIterator(source, index)
        lookup.open()
        try:
            with self.assertRaisesRegex(DynamicError, "missing runtime binding: index"):
                lookup.next()
            for child in (source, index):
                with self.assertRaisesRegex(DynamicError, "iterator is not open"):
                    child.next()
            lookup.reset(DynamicContext({"index": Sequence([NumberValue(0)])}))
            self.assertIs(lookup.next(), NULL)
            with self.assertRaises(StopIteration):
                lookup.next()
        finally:
            lookup.close()
