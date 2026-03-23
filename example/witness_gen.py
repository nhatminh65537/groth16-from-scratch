# ============================================================
#  Auto-generated witness generator — DO NOT EDIT
# ============================================================
from __future__ import annotations
import json, sys
from pathlib import Path
from typing import Any


# (param_name, size) — used by flatten_inputs
PARAMS: list[tuple[str, list[int]]] = [("a", [2, 2]), ("b", [2, 2])]

NUM_TOTAL = 14
PUBLIC_TOTAL = 8


# ── flatten_inputs ────────────────────────────────────────────────────────────

def _flatten_value(name: str, size: list[int], value: Any) -> dict[str, int]:
    if not size:
        if not isinstance(value, int):
            raise TypeError(f"Signal '{name}': expected int, got {type(value).__name__}")
        return {name: int(value)}
    if not isinstance(value, (list, tuple)) or len(value) != size[0]:
        raise ValueError(f"Signal '{name}': expected list[{size[0]}], got {value!r}")
    result: dict[str, int] = {}
    for i, v in enumerate(value):
        result.update(_flatten_value(f"{name}__i{i}", size[1:], v))
    return result


def flatten_inputs(raw: dict[str, Any]) -> dict[str, int]:
    """Expand nested input dict into flat {signal_name: int}."""
    flat: dict[str, int] = {}
    for name, size in PARAMS:
        if name not in raw:
            raise ValueError(f"Missing input: '{name}'")
        flat.update(_flatten_value(name, size, raw[name]))
    return flat


# ── compute ───────────────────────────────────────────────────────────────────

def compute(flat: dict[str, int]) -> dict[str, int]:
    """
    Unpack inputs, run intermediate assignments, assert constraints.
    Returns a dict of all signal values (inputs + intermediates).
    """
    # unpack inputs
    a__i0__i0 = flat["a__i0__i0"]
    a__i0__i1 = flat["a__i0__i1"]
    a__i1__i0 = flat["a__i1__i0"]
    a__i1__i1 = flat["a__i1__i1"]
    b__i0__i0 = flat["b__i0__i0"]
    b__i0__i1 = flat["b__i0__i1"]
    b__i1__i0 = flat["b__i1__i0"]
    b__i1__i1 = flat["b__i1__i1"]
    # assignments + constraints
    c__i0__i0 = a__i0__i0 * b__i0__i0
    c__i0__i1 = a__i0__i1 * b__i0__i1
    c__i1__i0 = a__i1__i0 * b__i1__i0
    c__i1__i1 = a__i1__i1 * b__i1__i1
    sum = c__i0__i0 + c__i0__i1 + c__i1__i0 + c__i1__i1
    return {"a__i0__i0": a__i0__i0, "a__i0__i1": a__i0__i1, "a__i1__i0": a__i1__i0, "a__i1__i1": a__i1__i1, "b__i0__i0": b__i0__i0, "b__i0__i1": b__i0__i1, "b__i1__i0": b__i1__i0, "b__i1__i1": b__i1__i1, "c__i0__i0": c__i0__i0, "c__i0__i1": c__i0__i1, "c__i1__i0": c__i1__i0, "c__i1__i1": c__i1__i1, "sum": sum}


# ── make_witness ──────────────────────────────────────────────────────────────

def make_witness(signal_values: dict[str, int]) -> list[int]:
    """Assemble the flat witness vector w from signal_values."""
    w = [0] * NUM_TOTAL
    w[0] = 1
    w[1] = signal_values["a__i0__i0"]
    w[2] = signal_values["a__i0__i1"]
    w[3] = signal_values["a__i1__i0"]
    w[4] = signal_values["a__i1__i1"]
    w[5] = signal_values["b__i0__i0"]
    w[6] = signal_values["b__i0__i1"]
    w[7] = signal_values["b__i1__i0"]
    w[8] = signal_values["b__i1__i1"]
    w[9] = signal_values["c__i0__i0"]
    w[10] = signal_values["c__i0__i1"]
    w[11] = signal_values["c__i1__i0"]
    w[12] = signal_values["c__i1__i1"]
    w[13] = signal_values["sum"]
    return w

def make_public_inputs(signal_values: dict[str, int]) -> list[int]:
    """Extract the public inputs from signal_values."""
    inputs = [0] * PUBLIC_TOTAL
    inputs[0] = 1
    inputs[1] = signal_values["a__i0__i0"]
    inputs[2] = signal_values["a__i0__i1"]
    inputs[3] = signal_values["a__i1__i0"]
    inputs[4] = signal_values["a__i1__i1"]
    inputs[5] = signal_values["b__i0__i0"]
    inputs[6] = signal_values["b__i0__i1"]
    inputs[7] = signal_values["b__i1__i0"]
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

    output_path.write_text(json.dumps({"witness": w}, indent=2))
    public_path.write_text(json.dumps({"public_inputs": public_inputs}, indent=2))
    print(f"Witness written to {output_path}  ({len(w)} entries)")
    print(f"Public inputs written to {public_path}  ({len(public_inputs)} entries)")
    


if __name__ == "__main__":
    main()
