"""Regression tests for translating Lark parse trees to Rumblet expressions."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

from rumblet.parser import (
    ArithmeticChainExpr,
    CommaExpr,
    ComparisonExpr,
    ForExpr,
    FunctionCallExpr,
    LetExpr,
    LiteralExpr,
    VariableRefExpr,
    parse,
)
from rumblet.values import NumberValue

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / "tests/queries/parser_migration/cases.json").read_text())["cases"]


class ParserMigrationTests(unittest.TestCase):
    def test_cli_queries(self):
        for case in CASES:
            with self.subTest(expression=case["expr"]):
                result = subprocess.run(
                    [sys.executable, "-m", "rumblet", "run", "--expr", case["expr"]],
                    cwd=ROOT, capture_output=True, text=True, check=False,
                )
                self.assertEqual(
                    (result.returncode, result.stdout, result.stderr),
                    (case["exit_code"], case["stdout"], case["stderr"]),
                )

    def test_grouping_and_pass_through_rules_add_no_expression_nodes(self):
        self.assertEqual(parse("((1))"), LiteralExpr(NumberValue(1)))
        chain, precedence, _ = parse(CASES[0]["expr"]).operands
        self.assertIsInstance(chain, ArithmeticChainExpr)
        self.assertEqual(chain.steps, (
            ("-", LiteralExpr(NumberValue(3))),
            ("-", LiteralExpr(NumberValue(2))),
        ))
        self.assertIsInstance(precedence.steps[0][1], ArithmeticChainExpr)

    def test_grouped_comma_expression_is_one_function_argument(self):
        call, _ = parse(CASES[1]["expr"]).operands
        self.assertIsInstance(call, FunctionCallExpr)
        (argument,) = call.arguments
        self.assertIsInstance(argument, CommaExpr)
        self.assertEqual(len(argument.operands), 2)

    def test_flwor_conversion_groups_let_bindings_and_attaches_predicate(self):
        outer = parse(CASES[2]["expr"])
        self.assertIsInstance(outer, ForExpr)
        self.assertIsInstance(outer.source, ForExpr)
        self.assertIsNone(outer.where_expr)
        inner = outer.return_expr
        self.assertIsInstance(inner, LetExpr)
        self.assertEqual(tuple(name for name, _ in inner.bindings), ("a", "b"))
        self.assertIsInstance(inner.where_expr, ComparisonExpr)
        self.assertEqual(inner.return_expr, VariableRefExpr("b"))
