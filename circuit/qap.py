from __future__ import annotations
import json
from dataclasses import dataclass, field
from .r1cs import R1CS
from field.fr import Fr

Poly = list[Fr]


def poly_add(p: Poly, q: Poly) -> Poly:
    l = max(len(p), len(q))
    p = p + [Fr(0)] * (l - len(p))
    q = q + [Fr(0)] * (l - len(q))
    return [a + b for a, b in zip(p, q)]


def poly_sub(p: Poly, q: Poly) -> Poly:
    l = max(len(p), len(q))
    p = p + [Fr(0)] * (l - len(p))
    q = q + [Fr(0)] * (l - len(q))
    return [a - b for a, b in zip(p, q)]

def poly_mul(p: Poly, q: Poly) -> Poly:
    l = len(p) + len(q) - 1
    result = [Fr(0)] * l
    for i, a in enumerate(p):
        for j, b in enumerate(q):
            result[i + j] += a * b
    return result

def poly_divmod(f, g):
    q = [Fr(0)] * (len(f) - len(g) + 1)
    r = f[:]
    while len(r) >= len(g):
        d = len(r) - len(g)
        coeff = r[-1] / g[-1]
        q[d] = coeff
        for i in range(len(g)):
            r[d + i] -= coeff * g[i]
        while len(r) > 0 and r[-1] == Fr(0):
            r.pop()
    return q, r

def poly_scale(p: Poly, scalar: Fr) -> Poly:
    return [c * scalar for c in p]

def poly_eval(p: Poly, x: Fr) -> Fr:
    acc = Fr(0)
    for c in reversed(p):
        acc = acc * x + c
    return acc

def _trim(p: Poly) -> Poly:
    while len(p) > 1 and p[-1] == Fr(0):
        p.pop()
    return p


def lagrange_basis(i: int, roots: list[int]) -> Poly:
    numerator = [Fr(1)]
    for j, r in enumerate(roots):
        if j == i:
            continue
        numerator = poly_mul(numerator, [-Fr(r), Fr(1)])
    denominator = Fr(1)
    for j, r in enumerate(roots):
        if j == i:
            continue
        denominator *= Fr(roots[i]) - Fr(r)
    return poly_scale(numerator, Fr(1) / denominator)


def interpolate(points: list[tuple[int, int]]) -> Poly:
    result = [Fr(0)]
    for i, (x_i, y_i) in enumerate(points):
        b_i = lagrange_basis(i, [x for x, _ in points])
        term = poly_scale(b_i, Fr(y_i))
        result = poly_add(result, term)
    return _trim(result)


def target_poly(roots: list[int]) -> Poly:
    result = [Fr(1)]
    for r in roots:
        result = poly_mul(result, [-Fr(r), Fr(1)])
    return result


def _extract_columns(
    constraints: list[tuple[dict, dict, dict]],
    num_vars: int,
    matrix: int,
) -> dict[int, dict[int, int]]:
    cols: dict[int, dict[int, int]] = {j: {} for j in range(num_vars)}
    for i, (a, b, c) in enumerate(constraints):
        vec = [a, b, c][matrix]
        for col, coeff in vec.items():
            cols[col][i] = coeff
    return cols


@dataclass
class QAP:
    num_vars:        int
    num_public:      int
    num_constraints: int
    roots:           list[int]
    target:          Poly
    u: dict[int, Poly]
    v: dict[int, Poly]
    w: dict[int, Poly]

    def to_json(self, path: str) -> None:
        # Convert Fp coefficients to ints for JSON serialization.
        def fp_to_int(p: Poly) -> Poly:
            return [c.value for c in p]
        with open(path, "w") as f:
            json.dump({
                "num_vars":        self.num_vars,
                "num_public":      self.num_public,
                "num_constraints": self.num_constraints,
                "roots":           self.roots,
                "target":          fp_to_int(self.target),
                "u": {str(k): fp_to_int(v) for k, v in self.u.items()},
                "v": {str(k): fp_to_int(v) for k, v in self.v.items()},
                "w": {str(k): fp_to_int(v) for k, v in self.w.items()},
            }, f, indent=2)


def build(r1cs: R1CS) -> QAP:
    roots = list(range(1, r1cs.num_constraints + 1))
    target = target_poly(roots)
    u = {}
    v = {}
    w = {}
    for matrix in [0, 1, 2]:
        cols = _extract_columns(r1cs.constraints, r1cs.num_vars, matrix)
        for col, col_vec in cols.items():
            points = [(roots[row], coeff) for row, coeff in col_vec.items()]
            for row in range(r1cs.num_constraints):
                if row not in col_vec:
                    points.append((roots[row], 0))
            poly = interpolate(points)
            [u, v, w][matrix][col] = poly

    return QAP(
        num_vars=r1cs.num_vars,
        num_public=r1cs.num_public,
        num_constraints=r1cs.num_constraints,
        roots=roots,
        target=target,
        u=u,
        v=v,
        w=w
    )