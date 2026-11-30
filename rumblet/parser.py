"""Parse queries with Lark and convert its parse trees to Rumblet expression trees."""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache
from itertools import groupby

from lark import Lark
from lark.exceptions import (
    UnexpectedCharacters,
    UnexpectedInput,
    UnexpectedToken,
    VisitError,
)
from lark.visitors import Transformer_NonRecursive

from rumblet.errors import StaticError
from rumblet.values import NULL, AtomicValue, BooleanValue, NumberValue, StringValue


@dataclass(frozen=True, slots=True)
class LiteralExpr:
    value: AtomicValue


@dataclass(frozen=True, slots=True)
class EmptySequenceExpr:
    """The expression ()."""


@dataclass(frozen=True, slots=True)
class VariableRefExpr:
    name: str


@dataclass(frozen=True, slots=True)
class LetExpr:
    bindings: tuple[tuple[str, Expr], ...]
    return_expr: Expr
    where_expr: Expr | None = None


@dataclass(frozen=True, slots=True)
class ForExpr:
    name: str
    source: Expr
    return_expr: Expr
    where_expr: Expr | None = None


@dataclass(frozen=True, slots=True)
class ArithmeticExpr:
    operator: str
    operands: tuple[Expr, ...]


@dataclass(frozen=True, slots=True)
class ArithmeticChainExpr:
    first: Expr
    steps: tuple[tuple[str, Expr], ...]


@dataclass(frozen=True, slots=True)
class LogicalExpr:
    operator: str
    operands: tuple[Expr, ...]


@dataclass(frozen=True, slots=True)
class ComparisonExpr:
    operator: str
    left: Expr
    right: Expr


@dataclass(frozen=True, slots=True)
class InstanceOfExpr:
    operand: Expr
    type_name: str


@dataclass(frozen=True, slots=True)
class IfExpr:
    test: Expr
    then_branch: Expr
    else_branch: Expr


@dataclass(frozen=True, slots=True)
class CommaExpr:
    operands: tuple[Expr, ...]


@dataclass(frozen=True, slots=True)
class ObjectExpr:
    members: tuple[tuple[str, Expr], ...]


@dataclass(frozen=True, slots=True)
class ArrayExpr:
    elements: tuple[Expr, ...]


@dataclass(frozen=True, slots=True)
class FunctionCallExpr:
    name: str
    arguments: tuple[Expr, ...]


@dataclass(frozen=True, slots=True)
class ObjectLookupExpr:
    source: Expr
    key: str


@dataclass(frozen=True, slots=True)
class ArrayLookupExpr:
    source: Expr
    index: Expr


Expr = (
    LiteralExpr | EmptySequenceExpr | ArithmeticExpr | ArithmeticChainExpr | LogicalExpr
    | ComparisonExpr | InstanceOfExpr | IfExpr | CommaExpr | ObjectExpr | ArrayExpr
    | VariableRefExpr | LetExpr | ForExpr | FunctionCallExpr
    | ObjectLookupExpr | ArrayLookupExpr
)

@cache
def _query_parser() -> Lark:
    return Lark.open(
        "query.lark", rel_to=__file__, start="expr",
        parser="lalr", lexer="contextual", maybe_placeholders=True,
    )


def parse(expression: str) -> Expr:
    try:
        tree = _query_parser().parse(expression)
        return _ExpressionTreeBuilder().transform(tree)
    except UnexpectedInput as error:
        raise StaticError(_syntax_message(error, expression)) from error
    except VisitError as error:
        if isinstance(error.orig_exc, StaticError):
            raise error.orig_exc from None
        raise


_EXPECTED_SYNTAX = {
    "_IN": "expected 'in' after for variable",
    "_ASSIGN": "expected ':=' after let variable",
    "_ELSE": "expected 'else' after then branch",
    "_THEN": "expected 'then' after if test",
    "_OF": "expected 'of' after 'instance'",
    "TYPE_NAME": "expected a built-in type name after 'instance of'",
    "COLON": "expected ':' after object pair name",
}


def _syntax_message(error: UnexpectedInput, expression: str) -> str:
    expected = error.allowed if isinstance(error, UnexpectedCharacters) else error.expected
    if len(expected) == 1:
        message = _EXPECTED_SYNTAX.get(next(iter(expected)))
        if message is not None:
            return message
    if (
        isinstance(error, UnexpectedCharacters)
        and "VAR_REF" in expected
        and expression[error.pos_in_stream] == "$"
    ):
        return "expected a variable name immediately after '$'"
    if isinstance(error, UnexpectedToken) and error.token.type == "$END":
        line = expression.count("\n") + 1
        column = len(expression) - expression.rfind("\n")
    else:
        line, column = error.line, error.column
    return f"invalid syntax at line {line}, column {column}"


class _ExpressionTreeBuilder(Transformer_NonRecursive):
    """Lower grammar rules into the expression nodes used by the iterator planner."""

    def expr(self, operands):
        return CommaExpr(tuple(operands))

    def for_clause(self, children):
        name, source = children
        return ("for", name[1:], source)

    def let_clause(self, children):
        name, binding = children
        return ("let", name[1:], binding)

    def where_clause(self, children):
        (predicate,) = children
        return predicate

    def flwor_expr(self, children):
        *clauses, where_expr, result = children
        # Only the innermost clause sees the complete tuple.
        for kind, group in groupby(reversed(clauses), key=lambda clause: clause[0]):
            if kind == "let":
                bindings = [(name, binding) for _, name, binding in group]
                result = LetExpr(tuple(reversed(bindings)), result, where_expr)
                where_expr = None
            else:
                for _, name, source in group:
                    result = ForExpr(name, source, result, where_expr)
                    where_expr = None
        return result

    def if_expr(self, children):
        return IfExpr(*children)

    def or_expr(self, operands):
        return self._logical_chain("or", operands)

    def and_expr(self, operands):
        return self._logical_chain("and", operands)

    @staticmethod
    def _logical_chain(operator, operands):
        first, *rest = operands
        for operand in rest:
            first = LogicalExpr(operator, (first, operand))
        return first

    def logical_not(self, operands):
        return LogicalExpr("not", tuple(operands))

    def value_comparison(self, children):
        left, operator, right = children
        return ComparisonExpr(str(operator), left, right)

    def instance_test(self, children):
        operand, type_name = children
        return InstanceOfExpr(operand, str(type_name))

    def additive(self, children):
        return self._arithmetic_chain(children)

    def multiplicative(self, children):
        return self._arithmetic_chain(children)

    @staticmethod
    def _arithmetic_chain(children):
        first, *steps = children
        pairs = zip(steps[::2], steps[1::2], strict=True)
        return ArithmeticChainExpr(first, tuple((str(operator), operand) for operator, operand in pairs))

    def unary(self, children):
        *operators, node = children
        for operator in reversed(operators):
            node = ArithmeticExpr(str(operator), (node,))
        return node

    def postfix(self, children):
        node, *lookups = children
        for lookup in lookups:
            if isinstance(lookup, str):
                node = ObjectLookupExpr(node, lookup)
            else:
                node = ArrayLookupExpr(node, lookup)
        return node

    def object_lookup(self, children):
        (key,) = children
        if key.type == "STRING":
            return _parse_literal(key).value.value
        return str(key)

    def array_lookup(self, children):
        (index,) = children
        return index

    def literal(self, children):
        (token,) = children
        return _parse_literal(token)

    def empty_sequence(self, children):
        return EmptySequenceExpr()

    def variable_ref(self, children):
        (name,) = children
        return VariableRefExpr(name[1:])

    def object_pair(self, children):
        name, value = children
        return (_parse_literal(name).value.value, value)

    def object_constructor(self, members):
        return ObjectExpr(tuple(members))

    def array_constructor(self, elements):
        return ArrayExpr(tuple(elements))

    def function_call(self, children):
        name, *arguments = children
        return FunctionCallExpr(str(name), tuple(arguments))


def _parse_literal(source: str) -> LiteralExpr:
    try:
        payload = json.loads(source)
        if payload is None:
            return LiteralExpr(NULL)
        if type(payload) is bool:
            return LiteralExpr(BooleanValue(payload))
        if type(payload) is str:
            return LiteralExpr(StringValue(payload))
        return LiteralExpr(NumberValue(payload))
    except (ValueError, TypeError) as error:
        raise StaticError("invalid atomic literal") from error
