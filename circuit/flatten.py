from __future__ import annotations
from itertools import product
from typing import Union
from .dsl.ast import (
    Node, Signal, Alias, Param,
    Expr, LCTerm, LinearCombination, LCExpr, ProductExpr,
    Stmt, AssignStmt, ConstrainStmt,
    UseStmt, IfStmt, ForStmt, ReturnStmt,
    ComponentDef, ExportStmt, Program,
    Transformer, Visitor,
)


# ═══════════════════════════════════════════════════════════════════════════════
#  Shared utilities
# ═══════════════════════════════════════════════════════════════════════════════

def _sig_path(sig: Signal) -> str:
    """
    Canonical string path for a signal node.

    Examples
    ────────
      Signal("a")            →  "a"
      Signal("a", [0])       →  "a[0]"
      Signal("a", [], sub=Signal("b", [1]))  →  "a.b[1]"
    """
    idx  = "".join(f"[{i}]" for i in sig.indices)
    base = f"{sig.name}{idx}"
    return f"{base}.{_sig_path(sig.sub)}" if sig.sub else base


def _signals_in_lc(lc: LinearCombination):
    """Yield every non-None signal in the terms of a LinearCombination."""
    for term in lc.terms:
        if term.signal is not None:
            yield term.signal


def _signals_in_expr(expr: Expr):
    """Yield every signal referenced inside an expression node."""
    if isinstance(expr, LCExpr):
        yield from _signals_in_lc(expr.lc)
    elif isinstance(expr, ProductExpr):
        yield from _signals_in_lc(expr.left)
        yield from _signals_in_lc(expr.right)


def _lc_const(lc: LinearCombination) -> int | None:
    """Return the single constant value if lc is a lone constant term, else None."""
    if len(lc.terms) == 1 and lc.terms[0].signal is None:
        return lc.terms[0].coeff
    return None


def _wrap_signal(sig: Signal) -> LCExpr:
    """Wrap a bare Signal into the simplest valid Expr: (sig)."""
    return LCExpr(LinearCombination([LCTerm(coeff=None, signal=sig)], []))


# ═══════════════════════════════════════════════════════════════════════════════
#  Pass 1 — ForUnrollTransformer
# ═══════════════════════════════════════════════════════════════════════════════

class ForUnrollTransformer(Transformer):
    """
    Replace each ForStmt(var, start, end, body) with (end - start) copies of
    body, substituting the loop variable with the concrete iteration value.

    Nested for-loops are unrolled inside-out thanks to the recursive call to
    self.transform() before VarSubstitutor runs.
    """

    def transform_ForStmt(self, node: ForStmt) -> list[Stmt]:
        result: list[Stmt] = []
        for i in range(node.start, node.end):
            subst = VarSubstitutor(var=node.var, value=i)
            for stmt in node.body:
                expanded = self.transform(stmt)          # recurse (handles nesting)
                if isinstance(expanded, list):
                    result.extend(subst.transform(s) for s in expanded)
                else:
                    result.append(subst.transform(expanded))
        return result


class VarSubstitutor(Transformer):
    """
    Substitute one loop variable with a concrete integer.

    The variable can only appear as a bare signal in an LCTerm — the grammar
    does not allow loop variables inside signal index brackets.

    Substitution rules
    ──────────────────
      LCTerm(coeff=None, signal=Signal(var)) → LCTerm(coeff=value,       signal=None)
      LCTerm(coeff=c,    signal=Signal(var)) → LCTerm(coeff=c * value,   signal=None)
    """

    def __init__(self, var: str, value: int) -> None:
        self.var   = var
        self.value = value
 
    def transform_Signal(self, node: Signal) -> Signal:
        # Substitute the loop variable wherever it appears as a string index.
        new_indices = [
            self.value if (isinstance(idx, str) and idx == self.var) else idx
            for idx in node.indices
        ]
        # Seeing the var as the signal *name* itself (not an index) is a bug —
        # the grammar does not allow bare loop variables as signal identifiers.
        if node.name == self.var:
            raise ValueError(
                f"Loop variable '{self.var}' used as a signal base name — "
                f"unexpected position: {node!r}"
            )
        new_sub = self.transform(node.sub) if node.sub is not None else None
        return Signal(name=node.name, indices=new_indices, sub=new_sub)
 
    def transform_LCTerm(self, node: LCTerm) -> LCTerm:
        sig = node.signal
        if sig is not None and sig.name == self.var and not sig.indices and sig.sub is None:
            new_coeff = self.value if node.coeff is None else node.coeff * self.value
            return LCTerm(coeff=new_coeff, signal=None)
        # Not the target variable — recurse into sub-fields only.
        new_sig = self.transform(sig) if sig is not None else None
        return LCTerm(coeff=node.coeff, signal=new_sig)
    

# ═══════════════════════════════════════════════════════════════════════════════
#  Pass 2 — ConstantFoldTransformer
# ═══════════════════════════════════════════════════════════════════════════════

class ConstantFoldTransformer(Transformer):
    """
    Collapse constant-only arithmetic known at compile time.

    LinearCombination
      All constant terms (signal=None) are summed and replaced by a single
      trailing constant term.  If the entire LC is constant it is reduced to
      a single LCTerm.  A zero-sum with no live terms becomes LCTerm(coeff=0).

    ProductExpr
      If both operand LCs are single constants the product becomes a single
      constant LCExpr.

    The transformer is bottom-up (children folded first), so one pass suffices.
    """

    def transform_LinearCombination(self, node: LinearCombination) -> LinearCombination:
        # Fold children first.
        folded = [self.transform(t) for t in node.terms]

        # Accumulate constants; keep signal terms in order.
        # Invariant: signs[i] is the operator *between* terms[i] and terms[i+1],
        # so terms[0] carries an implicit leading '+'.
        const_sum = 0
        live_terms: list[LCTerm] = []
        live_signs: list[str]    = []

        for idx, term in enumerate(folded):
            sign = node.signs[idx - 1] if idx > 0 else "+"
            if term.signal is None:
                c = term.coeff if term.coeff is not None else 0
                const_sum += c if sign == "+" else -c
            else:
                if idx > 0:
                    live_signs.append(sign)
                live_terms.append(term)

        # Append folded constant (skip if zero and there are other terms).
        if const_sum != 0:
            if live_terms:
                live_signs.append("+" if const_sum > 0 else "-")
                live_terms.append(LCTerm(coeff=abs(const_sum), signal=None))
            else:
                live_terms.append(LCTerm(coeff=const_sum, signal=None))

        # Guard: all terms vanished (e.g. +1 - 1).
        if not live_terms:
            live_terms = [LCTerm(coeff=0, signal=None)]

        return LinearCombination(terms=live_terms, signs=live_signs)

    def transform_ProductExpr(self, node: ProductExpr) -> Expr:
        left  = self.transform(node.left)
        right = self.transform(node.right)
        lv = _lc_const(left)
        rv = _lc_const(right)
        if lv is not None and rv is not None:
            return LCExpr(LinearCombination(
                terms=[LCTerm(coeff=lv * rv, signal=None)],
                signs=[],
            ))
        return ProductExpr(left=left, right=right)


# ═══════════════════════════════════════════════════════════════════════════════
#  Pass 3 — ComponentInliner
# ═══════════════════════════════════════════════════════════════════════════════

class SignalPrefixer(Transformer):
    """
    Rewrite every Signal so it becomes  alias.original_signal.
    Used internally by ComponentInliner to namespace inlined signals.

    Example:  alias=Alias("ml")  transforms Signal("out") → Signal("ml", sub=Signal("out"))
    """

    def __init__(self, alias: Alias) -> None:
        self.alias = alias

    def transform_Signal(self, node: Signal) -> Signal:
        return Signal(
            name    = self.alias.name,
            indices = self.alias.indices,
            sub     = node,
        )


class ComponentInliner(Transformer):
    """
    Replace each UseStmt with the inlined body of the referenced component.

    For  use Foo(a, b) as f  with component Foo(p, q) { body; return r; }

    Emits
    ──────
      f.p  <==  a          (param binding — one per parameter)
      f.q  <==  b
      <inlined body with every signal prefixed by f.>
      f    <==  f.r        (return binding)

    Recursively handles nested UseStmts inside the inlined body.

    IMPORTANT: self.components is built from the program passed to the
    constructor.  Always pass the program in its current state so that ForStmt
    bodies (if any remain) are already expanded.
    """

    def __init__(self, program: Program) -> None:
        self.components: dict[str, ComponentDef] = {
            c.name: c for c in program.components
        }

    def transform_UseStmt(self, node: UseStmt) -> list[Stmt]:
        if node.name not in self.components:
            raise ValueError(f"ComponentInliner: undefined component '{node.name}'")

        comp  = self.components[node.name]
        alias = node.alias or Alias(name=node.name.lower(), indices=[])

        if len(node.args) != len(comp.params):
            raise ValueError(
                f"ComponentInliner: '{node.name}' expects {len(comp.params)} "
                f"args, got {len(node.args)}"
            )

        prefixer = SignalPrefixer(alias)

        def _to_expr(arg: Union[Expr, Signal]) -> Expr:
            """Lift a bare Signal arg to an Expr; leave Exprs unchanged."""
            return arg if isinstance(arg, Expr) else _wrap_signal(arg)

        result: list[Stmt] = []

        # ── Param bindings:  alias.param_name  <==  arg ──────────────────
        for param, arg in zip(comp.params, node.args):
            target = Signal(
                name    = alias.name,
                indices = alias.indices,
                sub     = Signal(name=param.name, indices=[], sub=None),
            )
            result.append(AssignStmt(target=target, value=_to_expr(arg)))

        # ── Inlined body (recursive: handles nested UseStmts) ─────────────
        for stmt in comp.body:
            expanded = self.transform(stmt)
            stmts    = expanded if isinstance(expanded, list) else [expanded]
            result.extend(prefixer.transform(s) for s in stmts)

        # ── Return binding:  alias  <==  alias.ret_signal ─────────────────
        ret_signal = prefixer.transform(comp.ret.signal)
        alias_sig  = Signal(name=alias.name, indices=alias.indices, sub=None)
        result.append(AssignStmt(target=alias_sig, value=_wrap_signal(ret_signal)))

        return result


# ═══════════════════════════════════════════════════════════════════════════════
#  Pass 4 — ConstraintHoister
# ═══════════════════════════════════════════════════════════════════════════════

class ConstraintHoister(Transformer):
    """
    Lift ConstrainStmts out of if-branches by multiplying them with the
    branch guard.

    For a ConstrainStmt  lhs === rhs  inside the then-branch (guard = c):

        __hN  <==  rhs                     (stays inside the branch)
        0  ===  (c) * (lhs - __hN)         (hoisted after the IfStmt)

    For the else-branch the guard is  (1 - c).

    AssignStmts and nested IfStmts are left in place; only ConstrainStmts
    are lifted.  The fresh temporaries __h0, __h1, … are unique per instance.
    """

    def __init__(self) -> None:
        self._counter = 0

    def _gensym(self) -> Signal:
        sig = Signal(name=f"__h{self._counter}", indices=[], sub=None)
        self._counter += 1
        return sig

    def _hoist_branch(
        self,
        stmts:  list[Stmt],
        guard:  LinearCombination,
    ) -> tuple[list[Stmt], list[ConstrainStmt]]:
        """
        Returns (new_stmts, hoisted_constraints).
        new_stmts   — original stmts with ConstrainStmts replaced by temps
        hoisted     — guard-multiplied constraints to place after the IfStmt
        """
        new_stmts: list[Stmt]          = []
        hoisted:   list[ConstrainStmt] = []

        for stmt in stmts:
            if isinstance(stmt, IfStmt):
                # Recurse: nested IfStmts are hoisted independently.
                expanded = self.transform(stmt)
                new_stmts.extend(expanded if isinstance(expanded, list) else [expanded])

            elif isinstance(stmt, ConstrainStmt):
                tmp = self._gensym()
                # Keep assignment to temp inside the branch.
                new_stmts.append(AssignStmt(target=tmp, value=stmt.rhs))
                # Hoisted: 0 === guard * (lhs - tmp)
                # lhs - tmp has len(lhs.terms)+1 terms, len(lhs.signs)+1 signs ✓
                lhs_minus_tmp = LinearCombination(
                    terms = stmt.lhs.terms + [LCTerm(coeff=None, signal=tmp)],
                    signs = stmt.lhs.signs + ["-"],
                )
                hoisted.append(ConstrainStmt(
                    lhs = LinearCombination([LCTerm(coeff=0, signal=None)], []),
                    rhs = ProductExpr(left=guard, right=lhs_minus_tmp),
                ))

            else:
                new_stmts.append(stmt)

        return new_stmts, hoisted

    def transform_IfStmt(self, node: IfStmt) -> list[Stmt]:
        c = node.condition

        # Guard for then-branch: (c);  for else-branch: (1 - c)
        lc_c         = LinearCombination([LCTerm(coeff=None, signal=c)], [])
        lc_one_minus = LinearCombination(
            [LCTerm(coeff=1, signal=None), LCTerm(coeff=None, signal=c)], ["-"]
        )

        then_stmts, then_hoisted = self._hoist_branch(node.then_body, lc_c)

        else_stmts: list[Stmt] | None = None
        else_hoisted: list[ConstrainStmt] = []
        if node.else_body is not None:
            else_stmts, else_hoisted = self._hoist_branch(node.else_body, lc_one_minus)

        new_if = IfStmt(condition=c, then_body=then_stmts, else_body=else_stmts)
        return [new_if] + then_hoisted + else_hoisted


# ═══════════════════════════════════════════════════════════════════════════════
#  Pass 5 — IfNormalizer
# ═══════════════════════════════════════════════════════════════════════════════

class IfNormalizer(Transformer):
    """
    Ensure both branches of every IfStmt assign exactly the same set of
    signals (by path).

    A signal assigned in the then-branch but not in the else-branch receives a
    zero-assignment in the else-branch, and vice versa.

    Pre-condition:  ConstraintHoister has already run — branches contain only
                    AssignStmts and nested IfStmts.
    Post-condition: IfFlattener can safely assume symmetric branches.
    """

    @staticmethod
    def _assigned_paths(stmts: list[Stmt]) -> dict[str, Signal]:
        """Map signal path → target Signal for each direct AssignStmt."""
        return {
            _sig_path(s.target): s.target
            for s in stmts
            if isinstance(s, AssignStmt)
        }

    @staticmethod
    def _zero_assign(target: Signal) -> AssignStmt:
        return AssignStmt(
            target = target,
            value  = LCExpr(LinearCombination([LCTerm(coeff=0, signal=None)], [])),
        )

    def transform_IfStmt(self, node: IfStmt) -> IfStmt:
        then_body = [self.transform(s) for s in node.then_body]
        else_body = [self.transform(s) for s in (node.else_body or [])]

        then_map = self._assigned_paths(then_body)
        else_map = self._assigned_paths(else_body)

        # Pad missing assignments with zero in each branch.
        for path, target in then_map.items():
            if path not in else_map:
                else_body.append(self._zero_assign(target))

        for path, target in else_map.items():
            if path not in then_map:
                then_body.append(self._zero_assign(target))

        return IfStmt(condition=node.condition, then_body=then_body, else_body=else_body)


# ═══════════════════════════════════════════════════════════════════════════════
#  Pass 6 — IfFlattener
# ═══════════════════════════════════════════════════════════════════════════════

class SignalRenamer(Transformer):
    """
    Rename signals whose full path appears in `rmap`.
 
    rmap: _sig_path(signal) -> new root name  (e.g. "f.a" -> "__if_f")
 
    If the full path matches, only the root .name is replaced; indices and
    sub-fields are preserved.  Otherwise the node is traversed normally.
 
    Used by IfFlattener to generate fresh temporaries for each branch.
    """
 
    def __init__(self, rmap: dict[str, str]) -> None:
        self.rmap = rmap
 
    def transform_Signal(self, node: Signal) -> Signal:
        # Match by full path (for checking only); rename the root, keep structure.
        path = _sig_path(node)
        if path in self.rmap:
            return Signal(
                name    = self.rmap[path],
                indices = node.indices,
                sub     = node.sub,
            )
        return Signal(
            name    = node.name,
            indices = node.indices,
            sub     = self.transform(node.sub) if node.sub is not None else None,
        )
 
 
class IfFlattener(Transformer):
    """
    Convert if/else into multiplexer assignments (no IfStmt remains).
 
    Pre-conditions (both must hold):
      • IfNormalizer ran — both branches assign identical signal sets.
      • Branches contain only AssignStmts (ConstraintHoister already lifted
        any ConstrainStmts out).
 
    For  if (c) { a <== E_if } else { a <== E_else }  emits:
 
        __if_a    <==  E_if
        __else_a  <==  E_else
        0         ===  (c) * (1 - c)                    [boolean gate]
        __oN      <==  (c) * (__if_a - __else_a)        [mux wire]
        a         <==  __else_a + __oN                  [reconstruct]
 
    Note: signal names are used as rename keys; indexed signals (a[0], a[1])
    sharing the same base name are treated as one entry.  The DSL's for-loops
    should be unrolled before this pass to avoid overlapping names.
    """
 
    def __init__(self) -> None:
        self._counter = 0
 
    def _gensym(self) -> Signal:
        sig = Signal(name=f"__o{self._counter}", indices=[], sub=None)
        self._counter += 1
        return sig
 
    def transform_IfStmt(self, node: IfStmt) -> list[Stmt]:
        assert node.else_body is not None, (
            "IfFlattener requires IfNormalizer to have run first "
            "(else_body must not be None)"
        )
 
        c = node.condition
 
        # ── Flatten nested IfStmts recursively ────────────────────────────
        then_flat: list[Stmt] = []
        for s in node.then_body:
            expanded = self.transform(s)
            then_flat.extend(expanded if isinstance(expanded, list) else [expanded])
 
        else_flat: list[Stmt] = []
        for s in node.else_body:
            expanded = self.transform(s)
            else_flat.extend(expanded if isinstance(expanded, list) else [expanded])
 
        # ── Build rename maps ──────────────────────────────────────────────
        # Key:   full _sig_path of the original target  (e.g. "f.a")
        # Value: fresh flat temp name                   (e.g. "__if_f_a")
        def _rename_map(stmts: list[Stmt], prefix: str) -> dict[str, str]:
            # Key:   full path (used by SignalRenamer.transform_Signal for exact match)
            # Value: new root name only  (structure is preserved by SignalRenamer)
            return {
                _sig_path(s.target): f"__{prefix}_{s.target.name}"
                for s in stmts
                if isinstance(s, AssignStmt)
            }
 
        if_map   = _rename_map(then_flat, "if")
        else_map = _rename_map(else_flat, "else")
 
        ir = SignalRenamer(if_map)
        er = SignalRenamer(else_map)
 
        result: list[Stmt] = []
 
        # ── Renamed branch assignments ─────────────────────────────────────
        for s in then_flat:
            result.append(ir.transform(s))
        for s in else_flat:
            result.append(er.transform(s))
 
        # ── Boolean gate:  0 === (c) * (1 - c) ────────────────────────────
        result.append(ConstrainStmt(
            lhs = LinearCombination([LCTerm(coeff=0, signal=None)], []),
            rhs = ProductExpr(
                left  = LinearCombination([LCTerm(coeff=None, signal=c)], []),
                right = LinearCombination(
                    [LCTerm(coeff=1, signal=None), LCTerm(coeff=None, signal=c)],
                    ["-"],
                ),
            ),
        ))
 
        # ── Mux per assigned signal:
        #    __oN  <==  (c) * (__if_a - __else_a)
        #    orig  <==  __else_a + __oN
        for s in then_flat:
            if not isinstance(s, AssignStmt):
                continue
            orig     = s.target
            orig_path = _sig_path(orig)
            if_sig   = Signal(if_map[orig_path],   [], orig.sub)
            else_sig = Signal(else_map[orig_path], [], orig.sub)
            wire     = self._gensym()
            result.append(AssignStmt(
                target = wire,
                value  = ProductExpr(
                    left  = LinearCombination([LCTerm(coeff=None, signal=c)], []),
                    right = LinearCombination(
                        [LCTerm(coeff=None, signal=if_sig), LCTerm(coeff=None, signal=else_sig)],
                        ["-"],
                    ),
                ),
            ))
            result.append(AssignStmt(
                target = orig,
                value  = LCExpr(LinearCombination(
                    [LCTerm(coeff=None, signal=else_sig), LCTerm(coeff=None, signal=wire)],
                    ["+"],
                )),
            ))
 
        return result

# ═══════════════════════════════════════════════════════════════════════════════
#  Pass 7 — DeadSignalEliminator
# ═══════════════════════════════════════════════════════════════════════════════

class ReadCollector(Visitor):
    """Collect every signal base-name that appears in a read position."""

    def __init__(self) -> None:
        self.names: set[str] = set()

    def visit_Signal(self, node: Signal) -> None:
        self.names.add(node.name)
        if node.sub is not None:
            self.visit(node.sub)


class DeadSignalEliminator(Transformer):
    """
    Drop top-level AssignStmts whose target signal is never read anywhere in
    the same component (body + return statement).

    Two-pass algorithm:
      Pass 1  Collect all signal names that appear in read positions.
      Pass 2  Remove AssignStmts whose target.name is not in that set.

    Safe to run after IfFlattener (no IfStmts / ForStmts remain at top level).
    """

    def transform_ComponentDef(self, node: ComponentDef) -> ComponentDef:
        col = ReadCollector()

        def _collect_reads(stmt: Stmt) -> None:
            if isinstance(stmt, AssignStmt):
                col.visit(stmt.value)
            elif isinstance(stmt, ConstrainStmt):
                for sig in _signals_in_lc(stmt.lhs):  col.visit(sig)
                col.visit(stmt.rhs)
            elif isinstance(stmt, UseStmt):
                for arg in stmt.args:                  col.visit(arg)
            elif isinstance(stmt, IfStmt):
                col.visit(stmt.condition)
                for s in stmt.then_body:               _collect_reads(s)
                for s in (stmt.else_body or []):       _collect_reads(s)
            elif isinstance(stmt, ForStmt):
                for s in stmt.body:                    _collect_reads(s)
            elif isinstance(stmt, ReturnStmt):
                col.visit(stmt.signal)

        for stmt in node.body:
            _collect_reads(stmt)
        _collect_reads(node.ret)

        live = col.names
        new_body = [
            self.transform(s) for s in node.body
            if not (isinstance(s, AssignStmt) and s.target.name not in live)
        ]
        return ComponentDef(
            name   = node.name,
            params = node.params,
            body   = new_body,
            ret    = self.transform(node.ret),
        )


# ═══════════════════════════════════════════════════════════════════════════════
#  Static checks — Visitors (raise on error; return nothing)
# ═══════════════════════════════════════════════════════════════════════════════

class ReassignError(Exception):
    pass


class ReassignChecker(Visitor):
    """
    Raise ReassignError if any signal path is the LHS of more than one
    AssignStmt in the same component body.

    a[0] and a[1] are distinct paths and are checked independently.
    Only top-level statements are checked (call after IfFlattener so that no
    assignments are hidden inside if-branches).
    """

    def check_program(self, program: Program) -> None:
        for comp in program.components:
            self._check_component(comp)

    def _check_component(self, comp: ComponentDef) -> None:
        assigned: set[str] = set()
        for stmt in comp.body:
            if isinstance(stmt, AssignStmt):
                path = _sig_path(stmt.target)
                if path in assigned:
                    raise ReassignError(
                        f"[{comp.name}] Signal '{path}' assigned more than once."
                    )
                assigned.add(path)


class ScopeError(Exception):
    pass


class ScopeChecker(Visitor):
    """
    Raise ScopeError if a signal is read before it is declared.

    Declaration rules (in statement order):
      • Component params are declared at entry (base name + indexed variants).
      • An AssignStmt declares its LHS path *after* its RHS is checked.
      • A ConstrainStmt checks both sides but declares nothing new.

    A reference is valid if its full _sig_path OR its base name is declared;
    the base-name fallback permits dotted access on declared aliases (e.g.
    ml.out after ml is declared).
    """

    def check_program(self, program: Program) -> None:
        for comp in program.components:
            # for stmt in comp.body:
            #     print(f"   {stmt}")
            self._check_component(comp)

    def _check_component(self, comp: ComponentDef) -> None:
        declared: set[str] = set()

        for param in comp.params:
            declared.add(param.name)
            if param.size:
                ranges = [range(dim) for dim in param.size]
                for idx in product(*ranges):
                    suffix = "__".join(f"i{i}" for i in idx)
                    declared.add(f"{param.name}__{suffix}")

        for stmt in comp.body:
            if isinstance(stmt, AssignStmt):
                # Check RHS first, then declare LHS.
                for sig in _signals_in_expr(stmt.value):
                    self._require(sig, declared, comp.name)
                declared.add(_sig_path(stmt.target))

            elif isinstance(stmt, ConstrainStmt):
                for sig in _signals_in_lc(stmt.lhs):
                    self._require(sig, declared, comp.name)
                for sig in _signals_in_expr(stmt.rhs):
                    self._require(sig, declared, comp.name)

        self._require(comp.ret.signal, declared, comp.name)

    def _require(self, sig: Signal, declared: set[str], comp: str) -> None:
        if _sig_path(sig) not in declared and sig.name not in declared:
            raise ScopeError(
                f"[{comp}] Undeclared signal '{_sig_path(sig)}'.\n"
                f"  Declared so far: {sorted(declared)}"
            )


# ═══════════════════════════════════════════════════════════════════════════════
#  Flatten signal name
# ═══════════════════════════════════════════════════════════════════════════════


class SignalFlattener(Transformer):
    """
    Flatten every Signal to a single-level name by concatenating all name parts
    with underscores.

    Example:  Signal("a", [0], sub=Signal("b", [1]))  →  Signal("a_0_b_1", [], None)

    This is a final pass before codegen, not required for the other passes.  It simplifies codegen by making all signal references a single name, but it can be skipped if the codegen can handle nested signals.
    """

    def transform_Signal(self, node: Signal) -> Signal:
        parts = [node.name] + [f"i{i}" for i in node.indices]
        if node.sub is not None:
            sub_flat = self.transform(node.sub)
            parts.append(sub_flat.name)
            parts.extend(f"i{i}" for i in sub_flat.indices)
        flat_name = "__".join(parts)
        return Signal(name=flat_name, indices=[], sub=None)


# ═══════════════════════════════════════════════════════════════════════════════
#  ExportChecker
# ═══════════════════════════════════════════════════════════════════════════════
 
class ExportError(Exception):
    pass
 
 
class ExportChecker:
    """
    Validate the export statement.
 
    Rules
    ─────
    1. The exported component name must exist in program.components.
    2. Every signal listed in the export must match a param name of that
       component (array subscripts are ignored — export vk[0] is valid when
       the param is  vk[8]).
    """
 
    def check(self, program: Program) -> None:
        export = program.export
        comp   = self._find_component(program, export.name)
        param_names = {p.name for p in comp.params}
 
        for sig in export.signals:
            # Only the root name is checked; subscripts are allowed.
            base = sig.name
            if base not in param_names:
                raise ExportError(
                    f"Export signal '{_sig_path(sig)}' does not match any "
                    f"param of component '{export.name}'.\n"
                    f"  Params: {sorted(param_names)}"
                )
 
    # ── helpers ───────────────────────────────────────────────────────────────
 
    def _find_component(self, program: Program, name: str) -> ComponentDef:
        for comp in program.components:
            if comp.name == name:
                return comp
        raise ExportError(
            f"Exported component '{name}' not found.\n"
            f"  Available: {[c.name for c in program.components]}"
        )
    

# ═══════════════════════════════════════════════════════════════════════════════
#  Export component extractor
# ═══════════════════════════════════════════════════════════════════════════════


class ExportComponentExtractor(Transformer):
    """
    Extract the exported component as a new Program with a single component.
    """

    def transform_Program(self, node: Program) -> Program:
        export = node.export
        comp   = ExportChecker()._find_component(node, export.name)
        return Program(
            components = [comp],
            export     = node.export,
        )
    

# ═══════════════════════════════════════════════════════════════════════════════
#  Pipeline
# ═══════════════════════════════════════════════════════════════════════════════

class CompileError(Exception):
    pass


class Pipeline:
    """
    Ordered sequence of compilation passes.

    Each pass is a callable  (Program) → Program.
    Checker wrappers call  checker.check_program(p)  then return  p  unchanged.

    Usage
    ─────
      pipeline = Pipeline.default()
      flat_program = pipeline.run(program)

    Custom pipeline (skip or reorder passes)
    ─────────────────────────────────────────
      pipeline = Pipeline([
          Pipeline.pass_for_unroll(),
          Pipeline.pass_constant_fold(),
          Pipeline.pass_check_reassign(),
      ])
    """

    def __init__(self, passes: list) -> None:
        self._passes = passes       # list[Callable[[Program], Program]]

    # ── individual pass factories ─────────────────────────────────────────────

    @staticmethod
    def pass_for_unroll():
        return lambda p: ForUnrollTransformer().transform(p)

    @staticmethod
    def pass_constant_fold():
        return lambda p: ConstantFoldTransformer().transform(p)

    @staticmethod
    def pass_component_inline():
        # ComponentInliner needs the program as its component library.
        return lambda p: ComponentInliner(p).transform(p)

    @staticmethod
    def pass_constraint_hoist():
        return lambda p: ConstraintHoister().transform(p)

    @staticmethod
    def pass_if_normalize():
        return lambda p: IfNormalizer().transform(p)

    @staticmethod
    def pass_if_flatten():
        return lambda p: IfFlattener().transform(p)

    @staticmethod
    def pass_dead_signal_elim():
        return lambda p: DeadSignalEliminator().transform(p)

    @staticmethod
    def pass_check_reassign():
        def _run(p: Program) -> Program:
            ReassignChecker().check_program(p)
            return p
        return _run

    @staticmethod
    def pass_check_scope():
        def _run(p: Program) -> Program:
            ScopeChecker().check_program(p)
            return p
        return _run
    
    @staticmethod
    def pass_flatten_signals():
        return lambda p: SignalFlattener().transform(p)
    
    @staticmethod
    def pass_check_export():
        return lambda p: (ExportChecker().check(p) or p)
    
    @staticmethod
    def pass_extract_export():
        return lambda p: ExportComponentExtractor().transform(p)

    # ── default full pipeline ─────────────────────────────────────────────────

    @classmethod
    def default(cls) -> "Pipeline":
        """
        Full lowering pipeline in correct dependency order:

          1.  component-inline  — expand use-statements (must be first)
          2.  for-unroll        — expand loops
          3.  constant-fold     — simplify constants
          4.  constraint-hoist  — lift constraints out of if-branches
          5.  if-normalize      — symmetrize branches
          6.  if-flatten        — mux wires, no IfStmts remain
          7.  dead-signal-elim  — clean up temporaries
          ─── checks ──────────────────────────────────────────────
          8.  check-reassign    — no double assignment
          9.  check-scope       — no use-before-declare
          10. flatten-signals   — final pass before codegen
          11. check-export      — validate export statement
        """
        return cls([
            cls.pass_component_inline(),
            cls.pass_for_unroll(),
            cls.pass_constant_fold(),
            cls.pass_constraint_hoist(),
            cls.pass_if_normalize(),
            cls.pass_if_flatten(),
            cls.pass_dead_signal_elim(),
            cls.pass_check_reassign(),
            cls.pass_flatten_signals(),
            cls.pass_check_scope(),
            cls.pass_check_export(),
            cls.pass_extract_export(),
        ])

    # ── runner ────────────────────────────────────────────────────────────────

    def run(self, program: Program, *, verbose: bool = False) -> Program:
        """
        Apply all passes in sequence.  Returns the transformed Program.

        Parameters
        ──────────
        verbose : bool
            If True, print a one-line summary after each pass.
        """
        p = program
        for i, pass_fn in enumerate(self._passes, start=1):
            try:
                p = pass_fn(p)
            except (ReassignError, ScopeError, ValueError) as exc:
                raise CompileError(f"Pass {i} failed: {exc}") from exc
            if verbose:
                total_stmts = sum(len(c.body) for c in p.components)
                print(f"  [{i:2d}] {pass_fn.__name__ if hasattr(pass_fn, '__name__') else '?':<26} "
                      f"→ {total_stmts} stmts across {len(p.components)} component(s)")
        return p


def compile(program: Program, *, verbose: bool = False) -> Program:
    """
    Convenience function: run the default pipeline on *program*.

    Equivalent to  Pipeline.default().run(program, verbose=verbose).
    """
    return Pipeline.default().run(program, verbose=verbose)


if __name__ == "__main__":
    source = """
component Foo(p, q) {
    a <== (p + 1);
    if (a) {
        b  <== (a) * (2);
        2*a === (3*b);
    } else {
    //    b <== (a) * (3);
    }
    // v[0] <== (b);
    // v[1] <== (b + 1);
    return b;
}

component Main(x) {
    use Foo((x), (4)) as f;
       for (i in 0..2) {
           f.v[i] === (1337);
       }
    return f;
}

export Main(x);
"""
    from .dsl.lexer import Lexer
    from .dsl.parser import Parser
    
    program = Parser(Lexer(source).tokenize()).parse_program()
    pipeline = Pipeline(
        [
            Pipeline.pass_component_inline(),
            Pipeline.pass_for_unroll(),
            Pipeline.pass_constant_fold(),
            Pipeline.pass_constraint_hoist(),
            Pipeline.pass_if_normalize(),
            Pipeline.pass_if_flatten(),
            Pipeline.pass_dead_signal_elim(),
            Pipeline.pass_check_reassign(),
            Pipeline.pass_check_scope(),
            Pipeline.pass_check_export(),
            Pipeline.pass_flatten_signals(),
            Pipeline.pass_extract_export(),
        ]
    )
    flat_program = pipeline.run(program)
    print("\n=== Flattened program ===")
    main = flat_program.components[0]
    print(f"Component {main.name} with params {[p.name for p in main.params]}:\n")
    for stmt in main.body:
        print(f"    {stmt}\n")
    print(f"Return {main.ret.signal}")