from __future__ import annotations
import json, warnings
from dataclasses import dataclass, field
from itertools import product as iproduct
from typing import Any

from .dsl.ast import Signal, Param, ComponentDef, ExportStmt, AssignStmt


def _expand_param(p: Param) -> list[str]:
    if not p.size:
        return [p.name]
    return [
        p.name + "__" + "__".join(f"i{i}" for i in combo)
        for combo in iproduct(*[range(n) for n in p.size])
    ]


def _flatten_value(name: str, size: list[int], value: Any) -> dict[str, int]:
    if not size:
        if not isinstance(value, int):
            raise TypeError(
                f"Signal '{name}': expected scalar, got {type(value).__name__}"
            )
        return {name: int(value)}

    if not isinstance(value, (list, tuple)):
        raise TypeError(
            f"Signal '{name}': expected list of length {size[0]}, "
            f"got {type(value).__name__}"
        )
    if len(value) != size[0]:
        raise ValueError(
            f"Signal '{name}': expected {size[0]} elements, got {len(value)}"
        )
    result: dict[str, int] = {}
    for i, v in enumerate(value):
        result.update(_flatten_value(f"{name}__i{i}", size[1:], v))
    return result


@dataclass
class WitnessLayout:
    signal_to_index: dict[str, int]
    params:          list[Param]
    num_public:      int
    num_private:     int
    num_total:       int

    def index(self, name: str) -> int:
        try:
            return self.signal_to_index[name]
        except KeyError:
            raise KeyError(f"Signal '{name}' not in witness layout") from None

    def flatten_inputs(self, raw: dict[str, Any]) -> dict[str, int]:
        """
        Convert raw input.json dict into flat {expanded_signal_name: int}.
        Validates presence and shape of every param.
        """
        param_names = {p.name for p in self.params}
        extra = set(raw.keys()) - param_names
        if extra:
            raise ValueError(f"Unexpected input keys: {sorted(extra)}")

        flat: dict[str, int] = {}
        for p in self.params:
            if p.name not in raw:
                raise ValueError(f"Missing input for param '{p.name}'")
            flat.update(_flatten_value(p.name, p.size, raw[p.name]))
        return flat

    def make_witness(self, signal_values: dict[str, int]) -> list[int]:
        """
        Assemble witness vector from a flat {signal_name: value} dict.

        Typical usage:
            flat   = layout.flatten_inputs(raw_inputs)
            interms = witness_gen.compute(flat)      # from witness_gen.py
            w      = layout.make_witness({**flat, **interms})

        Missing signals default to 0 (warns). Extra keys are silently ignored.
        """
        w = [0] * self.num_total
        w[0] = 1

        missing = []
        for name, idx in self.signal_to_index.items():
            if name == "__one__":
                continue
            if name in signal_values:
                w[idx] = int(signal_values[name])
            else:
                missing.append(name)

        if missing:
            warnings.warn(
                f"make_witness: {len(missing)} signal(s) missing, defaulting to 0: "
                + ", ".join(missing[:5]) + (" ..." if len(missing) > 5 else ""),
                stacklevel=2,
            )
        return w

    def example_input(self) -> dict[str, Any]:
        """Zero-filled input template preserving the nested array structure."""
        def _zero(size: list[int]) -> Any:
            return 0 if not size else [_zero(size[1:]) for _ in range(size[0])]
        return {p.name: _zero(p.size) for p in self.params}

    def to_json(self, path: str) -> None:
        with open(path, "w") as f:
            json.dump({
                "num_total":       self.num_total,
                "num_public":      self.num_public,
                "num_private":     self.num_private,
                "signal_to_index": self.signal_to_index,
            }, f, indent=2)


def build(comp: ComponentDef, export: ExportStmt) -> WitnessLayout:
    """Build WitnessLayout from the flat Main component and export statement."""
    layout: dict[str, int] = {}
    idx = 0

    layout["__one__"] = idx; idx += 1

    param_map: dict[str, Param] = {p.name: p for p in comp.params}

    public_names: list[str] = []
    for sig in export.signals:
        base = sig.name
        if base in param_map:
            expanded = _expand_param(param_map[base])
        else:
            expanded = [base]

        for name in expanded:
            if name in layout:
                raise ValueError(f"Duplicate public signal: '{name}'")
            layout[name] = idx; idx += 1
            public_names.append(name)

    public_set = set(public_names)

    private_count = 0
    for p in comp.params:
        for name in _expand_param(p):
            if name in public_set:
                continue
            if name in layout:
                raise ValueError(f"Duplicate private signal: '{name}'")
            layout[name] = idx; idx += 1
            private_count += 1

    for stmt in comp.body:
        if isinstance(stmt, AssignStmt):
            name = stmt.target.name
            if name not in layout:
                layout[name] = idx; idx += 1

    return WitnessLayout(
        signal_to_index = layout,
        params          = comp.params,
        num_public      = len(public_names),
        num_private     = private_count,
        num_total       = idx,
    )