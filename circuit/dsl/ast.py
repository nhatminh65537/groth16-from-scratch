from __future__ import annotations
from dataclasses import dataclass, field
from typing import Union, Optional
from abc import ABC


# ----------------------------------------------------------------
#  Base
# ----------------------------------------------------------------

class Node(ABC):
    def __repr__(self) -> str:
        body = ", ".join(f"{k}={v!r}" for k, v in self.__dict__.items())
        return f"{self.__class__.__name__}({body})"


# ----------------------------------------------------------------
#  Primitives
# ----------------------------------------------------------------

IndexValue = Union[int, str]


@dataclass
class Signal(Node):
    """
    signal ::= signal_part ("." signal_part)*
    signal_part ::= IDENT ("[" (NUMBER | IDENT) "]")*

    Example:  sub.arr[2].field  →  Signal("sub", [], Signal("arr", [2], Signal("field", [], None)))
    """
    name:    str
    indices: list[IndexValue]           = field(default_factory=list)
    sub:     Optional["Signal"]         = None   # next part after "."


@dataclass
class Alias(Node):
    """
    alias ::= IDENT ("[" (NUMBER | IDENT) "]")*

    Indices may be integers (literal) or strings (loop variable).
    Example:  p[i][0]
    """
    name:    str
    indices: list[IndexValue]           = field(default_factory=list)


@dataclass
class Param(Node):
    """
    param ::= IDENT ("[" NUMBER "]")*
    """
    name: str
    size: list[int] = field(default_factory=list)   # [] → scalar


# ----------------------------------------------------------------
#  Expressions
# ----------------------------------------------------------------

class Expr(Node, ABC):
    pass


@dataclass
class NumberLit(Expr):
    value: int


@dataclass
class SignalExpr(Expr):
    signal: Signal


@dataclass
class LCTerm(Node):
    """
    lc_term ::= NUMBER ("*" signal)?   e.g.  42  or  3 * x
              | signal                 e.g.  x   or  sub.out[0]

    coeff  is None  ⇒ implicit coefficient 1  (signal-only term)
    signal is None  ⇒ pure constant term      (e.g.  42)
    """
    coeff:  Optional[int]    = None
    signal: Optional[Signal] = None


@dataclass
class LinearCombination(Node):
    """
    linear_combination ::= lc_term (("+"|"-") lc_term)*

    signs[i] is the operator between terms[i] and terms[i+1].
    Invariant: len(signs) == len(terms) - 1
    """
    terms: list[LCTerm]
    signs: list[str]


@dataclass
class LCExpr(Expr):
    """
    expression ::= "(" linear_combination ")"

    A single parenthesised linear combination.
    """
    lc: LinearCombination


@dataclass
class ProductExpr(Expr):
    """
    expression ::= "(" linear_combination ")" "*" "(" linear_combination ")"
    """
    left:  LinearCombination
    right: LinearCombination


# ----------------------------------------------------------------
#  Statements
# ----------------------------------------------------------------

class Stmt(Node, ABC):
    pass


@dataclass
class AssignStmt(Stmt):
    """
    signal <== expression ;

    target must be a single signal (not a linear combination).
    """
    target: Signal
    value:  Expr            # LCExpr | ProductExpr


@dataclass
class ConstrainStmt(Stmt):
    """
    lc_lhs === expression ;

    lhs is a full LinearCombination (may be a single term).
    """
    lhs: LinearCombination
    rhs: Expr               # LCExpr | ProductExpr


@dataclass
class UseStmt(Stmt):
    """
    use_statement ::= "use" IDENT "(" arg_list? ")" ("as" alias)? ";"

    args: Signal entries are raw signals; Expr entries are parenthesised expressions.
    """
    name:  str
    args:  list[Union[Expr, Signal]]    = field(default_factory=list)
    alias: Optional[Alias]              = None


@dataclass
class IfStmt(Stmt):
    """
    if_statement ::= "if" "(" signal ")" "{" statement* "}"
                     ("else" "{" statement* "}")?

    condition is a signal (not a boolean expression).
    """
    condition:  Signal
    then_body:  list[Stmt]
    else_body:  Optional[list[Stmt]]    = None


@dataclass
class ForStmt(Stmt):
    """
    for_statement ::= "for" "(" IDENT "in" NUMBER ".." NUMBER ")"
                      "{" statement* "}"
    """
    var:   str
    start: int
    end:   int
    body:  list[Stmt]


@dataclass
class ReturnStmt(Stmt):
    """
    return_statement ::= "return" signal ";"
    """
    signal: Signal


# ----------------------------------------------------------------
#  Top-level nodes
# ----------------------------------------------------------------

@dataclass
class ComponentDef(Node):
    """
    component_definition ::= "component" IDENT "(" param_list? ")"
                             "{" statement* return_statement "}"
    """
    name:   str
    params: list[Param]
    body:   list[Stmt]
    ret:    ReturnStmt


@dataclass
class ExportStmt(Node):
    """
    export_statement ::= "export" IDENT "(" signal_list? ")" ";"
    """
    name:    str
    signals: list[Signal]


@dataclass
class Program(Node):
    """
    program ::= component_definition* export_statement
    """
    components: list[ComponentDef]
    export:     ExportStmt


# ----------------------------------------------------------------
#  Visitor  (read-only traversal)
# ----------------------------------------------------------------

class Visitor(ABC):

    def visit(self, node: Node):
        method  = f"visit_{type(node).__name__}"
        handler = getattr(self, method, self.generic_visit)
        return handler(node)

    def generic_visit(self, node: Node):
        for value in node.__dict__.values():
            if isinstance(value, Node):
                self.visit(value)
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, Node):
                        self.visit(item)


# ----------------------------------------------------------------
#  Transformer  (structural transformation → new tree)
# ----------------------------------------------------------------

class Transformer(ABC):

    def transform(self, node: Node) -> Node:
        method  = f"transform_{type(node).__name__}"
        handler = getattr(self, method, self.generic_transform)
        return handler(node)

    def generic_transform(self, node: Node) -> Node:
        new_fields: dict = {}
        for k, v in node.__dict__.items():
            if isinstance(v, Node):
                new_fields[k] = self.transform(v)
            elif isinstance(v, list):
                new_list = []
                for item in v:
                    if isinstance(item, Node):
                        result = self.transform(item)
                        if isinstance(result, list):
                            new_list.extend(result)
                        else:
                            new_list.append(result)
                    else:
                        new_list.append(item)
                new_fields[k] = new_list
            else:
                new_fields[k] = v
        return node.__class__(**new_fields)