from __future__ import annotations
from typing import Any

from .dsl.ast import (
    Signal, LCTerm, LinearCombination, LCExpr, ProductExpr,
    AssignStmt, ConstrainStmt, ComponentDef, Expr,
)
from .layout import WitnessLayout


# ─────────────────────────────────────────────────────────────────────────────
#  Template
#  Injection points:
#    {params_repr}     – Python list-of-tuples literal for PARAMS
#    {num_total}       – int
#    {input_load}      – lines unpacking flat dict into local variables
#    {compute_lines}   – assignment + assert lines
#    {return_dict}     – dict literal mapping name → variable
#    {witness_lines}   – w[idx] = signal_values["name"] lines
#    {public_inputs}   – list of public input variable names
#    {public_total}    – the number of public inputs
# ─────────────────────────────────────────────────────────────────────────────

_TEMPLATE = '''\
# ============================================================
#  Auto-generated witness generator — DO NOT EDIT
# ============================================================
from __future__ import annotations
import json, sys
from pathlib import Path
from typing import Any


# (param_name, size) — used by flatten_inputs
PARAMS: list[tuple[str, list[int]]] = {params_repr}

NUM_TOTAL = {num_total}
PUBLIC_TOTAL = {public_total}


# ── flatten_inputs ────────────────────────────────────────────────────────────

def _flatten_value(name: str, size: list[int], value: Any) -> dict[str, int]:
    if not size:
        if not isinstance(value, int):
            raise TypeError(f"Signal \'{{name}}\': expected int, got {{type(value).__name__}}")
        return {{name: int(value)}}
    if not isinstance(value, (list, tuple)) or len(value) != size[0]:
        raise ValueError(f"Signal \'{{name}}\': expected list[{{size[0]}}], got {{value!r}}")
    result: dict[str, int] = {{}}
    for i, v in enumerate(value):
        result.update(_flatten_value(f"{{name}}__i{{i}}", size[1:], v))
    return result


def flatten_inputs(raw: dict[str, Any]) -> dict[str, int]:
    """Expand nested input dict into flat {{signal_name: int}}."""
    flat: dict[str, int] = {{}}
    for name, size in PARAMS:
        if name not in raw:
            raise ValueError(f"Missing input: \'{{name}}\'")
        flat.update(_flatten_value(name, size, raw[name]))
    return flat


# ── compute ───────────────────────────────────────────────────────────────────

def compute(flat: dict[str, int]) -> dict[str, int]:
    """
    Unpack inputs, run intermediate assignments, assert constraints.
    Returns a dict of all signal values (inputs + intermediates).
    """
    # unpack inputs
{input_load}
    # assignments + constraints
{compute_lines}
    return {return_dict}


# ── make_witness ──────────────────────────────────────────────────────────────

def make_witness(signal_values: dict[str, int]) -> list[int]:
    """Assemble the flat witness vector w from signal_values."""
    w = [0] * NUM_TOTAL
    w[0] = 1
{witness_lines}
    return w

def make_public_inputs(signal_values: dict[str, int]) -> list[int]:
    """Extract the public inputs from signal_values."""
    inputs = [0] * PUBLIC_TOTAL
    inputs[0] = 1
{public_inputs}
    return inputs


# ── main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python witness_gen.py input.json [output.json] [public.json]")
        sys.exit(1)
    input_path  = Path(sys.argv[1])
    output_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("witness.json")
    public_path = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("public.witness.json")

    raw           = json.loads(input_path.read_text())
    flat          = flatten_inputs(raw)
    signal_values = compute(flat)
    w             = make_witness(signal_values)
    public_inputs = make_public_inputs(signal_values)

    output_path.write_text(json.dumps({{"witness": w}}, indent=2))
    public_path.write_text(json.dumps({{"public_inputs": public_inputs}}, indent=2))
    print(f"Witness written to {{output_path}}  ({{len(w)}} entries)")
    print(f"Public inputs written to {{public_path}}  ({{len(public_inputs)}} entries)")
    


if __name__ == "__main__":
    main()
'''


# ─────────────────────────────────────────────────────────────────────────────
#  Expression → Python source  (signal name used directly as variable)
# ─────────────────────────────────────────────────────────────────────────────

def _sig_name(sig: Signal) -> str:
    """After SignalFlattener, sig.name is already a valid Python identifier."""
    return sig.name


def _term_to_py(term: LCTerm) -> str:
    if term.signal is None:
        return str(term.coeff if term.coeff is not None else 0)
    var = _sig_name(term.signal)
    if term.coeff is None:  return var
    if term.coeff == 1:     return var
    if term.coeff == -1:    return f"-{var}"
    return f"{term.coeff}*{var}"


def _lc_to_py(lc: LinearCombination) -> str:
    if not lc.terms:
        return "0"
    parts = [_term_to_py(lc.terms[0])]
    for sign, term in zip(lc.signs, lc.terms[1:]):
        t = _term_to_py(term)
        if sign == "-" and t.startswith("-"):
            parts.append(f"+ {t[1:]}")
        else:
            parts.append(f"{sign} {t}")
    return " ".join(parts)


def _expr_to_py(expr: Expr) -> str:
    if isinstance(expr, LCExpr):
        return _lc_to_py(expr.lc)
    if isinstance(expr, ProductExpr):
        l = _lc_to_py(expr.left)
        r = _lc_to_py(expr.right)
        lp = f"({l})" if len(expr.left.terms)  > 1 else l
        rp = f"({r})" if len(expr.right.terms) > 1 else r
        return f"{lp} * {rp}"
    raise TypeError(f"Unknown Expr: {type(expr)}")


def _ind(lines: list[str], spaces: int = 4) -> str:
    return "\n".join(" " * spaces + ln for ln in lines)


def _build_input_load(layout: WitnessLayout) -> str:
    """Unpack every input from flat dict into a local variable."""
    lines: list[str] = []
    for name, idx in sorted(layout.signal_to_index.items(), key=lambda x: x[1]):
        if name == "__one__":
            continue
        if idx > layout.num_public + layout.num_private:
            break
        lines.append(f'{name} = flat["{name}"]')
    return _ind(lines)


def _build_compute_lines(comp: ComponentDef) -> str:
    lines: list[str] = []
    n = 0
    for stmt in comp.body:
        if isinstance(stmt, AssignStmt):
            var = _sig_name(stmt.target)
            rhs = _expr_to_py(stmt.value)
            lines.append(f"{var} = {rhs}")
        elif isinstance(stmt, ConstrainStmt):
            lhs = _lc_to_py(stmt.lhs)
            rhs = _expr_to_py(stmt.rhs)
            lines.append(f'assert {lhs} == {rhs}, "constraint {n} failed"')
            n += 1
        else:
            raise TypeError(
                f"witness_gen: unexpected {type(stmt).__name__} — run full pipeline first"
            )
    return _ind(lines) if lines else _ind(["pass"])


def _build_return_dict(layout: WitnessLayout) -> str:
    names = [
        name for name, _ in
        sorted(layout.signal_to_index.items(), key=lambda x: x[1])
        if name != "__one__"
    ]
    inner = ", ".join(f'"{n}": {n}' for n in names)
    return "{" + inner + "}"


def _build_witness_lines(layout: WitnessLayout) -> str:
    lines: list[str] = []
    for name, idx in sorted(layout.signal_to_index.items(), key=lambda x: x[1]):
        if name == "__one__":
            continue
        lines.append(f'w[{idx}] = signal_values["{name}"]')
    return _ind(lines)


def _build_params_repr(layout: WitnessLayout) -> str:
    items = [f'("{p.name}", {p.size!r})' for p in layout.params]
    return "[" + ", ".join(items) + "]"


def _build_public_inputs(layout: WitnessLayout) -> str:
    lines: list[str] = []
    for name, idx in sorted(layout.signal_to_index.items(), key=lambda x: x[1]):
        if name == "__one__":
            continue
        if idx < layout.num_public:
            lines.append(f'inputs[{idx}] = signal_values["{name}"]')
    return _ind(lines)


def generate(comp: ComponentDef, layout: WitnessLayout) -> str:
    return _TEMPLATE.format(
        params_repr   = _build_params_repr(layout),
        num_total     = layout.num_total,
        input_load    = _build_input_load(layout),
        compute_lines = _build_compute_lines(comp),
        return_dict   = _build_return_dict(layout),
        witness_lines = _build_witness_lines(layout),
        public_total    = layout.num_public,
        public_inputs   = _build_public_inputs(layout),
    )



def write(comp: ComponentDef, layout: WitnessLayout, path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write(generate(comp, layout))
    print(f"witness_gen written → {path}")