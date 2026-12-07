# Rumblet Test Corpus

The `rumblet-tests/` folder in the provided ZIP file contains 278 cases: 238 required and 40 optional. Run `required` folders in ascending numeric order, followed by `optional` folders.

## Layout

The corpus folder contains the following feature directories. Each feature directory contains numbered case folders; those numbers are omitted here for readability.

```text
rumblet-tests/
├── required/
│   ├── 01-atomic-literals/
│   ├── 02-parenthesized-expressions/
│   ├── 03-arithmetic/
│   ├── 04-comma-expressions/
│   ├── 05-object-constructors/
│   ├── 06-array-constructors/
│   ├── 07-object-and-array-navigation/
│   ├── 08-boolean-logic/
│   ├── 09-value-comparisons/
│   ├── 10-instance-tests/
│   ├── 11-conditional-expressions/
│   ├── 12-variables-and-let/
│   ├── 13-for-expressions/
│   ├── 14-where-clauses/
│   ├── 15-flwor-expressions/
│   └── 16-static-function-calls/
└── optional/
    ├── 17-function-library/
    ├── 18-json-file/
    └── 19-stress-and-resource-limits/
```

Each case folder contains `query.rq` and either `expected.out` or `expected.error`. Cases that read files include their input files alongside `query.rq`.

Numbered case folders show the order for cases within each suite. Optional function-library cases follow the required static-function-call cases.

## Checking a case

Run the query using your implementation's own interface. For cases with input files, use the case directory as the working directory so relative paths in the query resolve to the included files.

For a successful case, compare the result sequence with `expected.out` using the serialization rules in the [Mini Query Language specification](specs/mini-query-language.html). The file shows a canonical rendering; accept equivalent JSON string escapes and numeric spellings where the specification permits them. An empty sequence is printed as `()`.

For an error case, `expected.error` contains only the required error category: `static` or `dynamic`. The exact message, output stream, and process exit code are not part of this corpus.

## Optional cases

The Mini Query Language specification does not define a standard function library, so these suites are optional.

`optional/17-function-library/` tests these functions:

| Function | Behavior tested |
| --- | --- |
| `count` | Returns the number of items in a sequence. |
| `head` | Returns the first item, or the empty sequence if there is none. |
| `tail` | Returns all items after the first. |
| `exists` | Returns whether a sequence is nonempty. |
| `empty` | Returns whether a sequence is empty. |

If you implement additional functions, remember to add your own query cases to test them.

`optional/18-json-file/` tests JSON-file loading with `json_file`, an optional implementation-defined function.

`optional/19-stress-and-resource-limits/` contains large and deeply nested queries. Implementations may impose resource limits, so these cases are examples for exploring robustness and scaling.
