from __future__ import annotations
import json
from dataclasses import dataclass, field
from .dsl.ast import (
    LCTerm, LinearCombination, LCExpr, ProductExpr,
    AssignStmt, ConstrainStmt, ComponentDef, Expr,
)
from .layout import WitnessLayout

Vec = dict[int, int]

@dataclass
class R1CS:
    num_vars:        int
    num_public:      int
    num_constraints: int
    constraints:     list[tuple[Vec, Vec, Vec]] = field(default_factory=list)

    def to_json(self, path: str) -> None:
        with open(path, "w") as f:
            json.dump({
                "num_vars":        self.num_vars,
                "num_public":      self.num_public,
                "num_constraints": self.num_constraints,
                "constraints": [
                    {"a": {str(k): v for k, v in a.items()},
                     "b": {str(k): v for k, v in b.items()},
                     "c": {str(k): v for k, v in c.items()}}
                    for a, b, c in self.constraints
                ],
            }, f, indent=2)


def _lc_to_vec(lc: LinearCombination, layout: WitnessLayout) -> Vec:
    vec: Vec = {}
    for i, term in enumerate(lc.terms):
        sign   = -1 if (i > 0 and lc.signs[i - 1] == "-") else 1
        coeff  = (term.coeff if term.coeff is not None else 1) * sign
        col    = 0 if term.signal is None else layout.index(term.signal.name)
        vec[col] = vec.get(col, 0) + coeff
    return {k: v for k, v in vec.items() if v != 0}


def _one() -> Vec:
    return {0: 1}


def _expr_to_ab(expr: Expr, layout: WitnessLayout) -> tuple[Vec, Vec]:
    if isinstance(expr, LCExpr):
        return _one(), _lc_to_vec(expr.lc, layout)
    if isinstance(expr, ProductExpr):
        return _lc_to_vec(expr.left, layout), _lc_to_vec(expr.right, layout)
    raise TypeError(f"r1cs: unexpected {type(expr)}")


def build(comp: ComponentDef, layout: WitnessLayout) -> R1CS:
    constraints: list[tuple[Vec, Vec, Vec]] = []

    for stmt in comp.body:
        if isinstance(stmt, AssignStmt):
            a, b = _expr_to_ab(stmt.value, layout)
            c    = {layout.index(stmt.target.name): 1}
            constraints.append((a, b, c))

        elif isinstance(stmt, ConstrainStmt):
            a, b = _expr_to_ab(stmt.rhs, layout)
            c    = _lc_to_vec(stmt.lhs, layout)
            constraints.append((a, b, c))

    return R1CS(
        num_vars        = layout.num_total,
        num_public      = layout.num_public,
        num_constraints = len(constraints),
        constraints     = constraints,
    )