from __future__ import annotations
from .lexer import Token, TT
from .ast import (
    Node, Signal, Alias, Param,
    Expr, NumberLit, SignalExpr,
    LCTerm, LinearCombination, LCExpr, ProductExpr,
    Stmt, AssignStmt, ConstrainStmt,
    UseStmt, IfStmt, ForStmt, ReturnStmt,
    ComponentDef, ExportStmt, Program,
)

from typing import Union


class ParseError(SyntaxError):
    pass


class Parser:

    def __init__(self, tokens: list[Token]) -> None:
        self.tokens = tokens
        self.pos    = 0

    # ── core helpers ──────────────────────────────────────────────────────────

    def peek(self) -> Token:
        return self.tokens[self.pos]

    def consume(self, expected: TT) -> Token:
        tok = self.peek()
        if tok.type != expected:
            raise ParseError(
                f"Expected {expected.name}, "
                f"got {tok.type.name} ({tok.value!r}) "
                f"at line {tok.line}, col {tok.col}"
            )
        self.pos += 1
        return tok

    def match(self, *types: TT) -> bool:
        return self.peek().type in types

    def _advance(self) -> Token:
        tok = self.peek()
        self.pos += 1
        return tok

    # ── top-level ─────────────────────────────────────────────────────────────

    def parse_program(self) -> Program:
        """program ::= component_definition* export_statement"""
        components: list[ComponentDef] = []
        while self.match(TT.KW_COMPONENT):
            components.append(self.parse_component_def())
        export = self.parse_export_stmt()
        self.consume(TT.EOF)
        return Program(components, export)

    # ── component ─────────────────────────────────────────────────────────────

    def parse_component_def(self) -> ComponentDef:
        """
        component_definition
            ::= "component" IDENT "(" param_list? ")"
                "{" statement* return_statement "}"
        """
        self.consume(TT.KW_COMPONENT)
        name = self.consume(TT.IDENTIFIER).value
        self.consume(TT.LPAREN)
        params = self._parse_param_list()
        self.consume(TT.RPAREN)
        self.consume(TT.LBRACE)

        body: list[Stmt] = []
        while not self.match(TT.KW_RETURN):
            body.append(self.parse_stmt())

        ret = self._parse_return_stmt()
        self.consume(TT.RBRACE)
        return ComponentDef(name, params, body, ret)

    def _parse_param_list(self) -> list[Param]:
        """param_list ::= param ("," param)*"""
        params: list[Param] = []
        if self.match(TT.IDENTIFIER):
            params.append(self._parse_param())
            while self.match(TT.COMMA):
                self.consume(TT.COMMA)
                params.append(self._parse_param())
        return params

    def _parse_param(self) -> Param:
        """param ::= IDENT ("[" NUMBER "]")*"""
        name = self.consume(TT.IDENTIFIER).value
        size: list[int] = []
        while self.match(TT.LBRACKET):
            self.consume(TT.LBRACKET)
            size.append(int(self.consume(TT.NUMBER).value))
            self.consume(TT.RBRACKET)
        return Param(name, size)

    # ── export ────────────────────────────────────────────────────────────────

    def parse_export_stmt(self) -> ExportStmt:
        """export_statement ::= "export" IDENT "(" signal_list? ")" ";"  """
        self.consume(TT.KW_EXPORT)
        name = self.consume(TT.IDENTIFIER).value
        self.consume(TT.LPAREN)
        signals: list[Signal] = []
        if self.match(TT.IDENTIFIER):
            signals.append(self.parse_signal())
            while self.match(TT.COMMA):
                self.consume(TT.COMMA)
                signals.append(self.parse_signal())
        self.consume(TT.RPAREN)
        self.consume(TT.SEMI)
        return ExportStmt(name, signals)

    # ── statements ────────────────────────────────────────────────────────────

    def parse_stmt(self) -> Stmt:
        """
        statement ::= if_statement
                    | for_statement
                    | use_statement
                    | assign_or_constrain
        (comments are stripped by the lexer)
        """
        if self.match(TT.KW_IF):
            return self._parse_if_stmt()
        if self.match(TT.KW_FOR):
            return self._parse_for_stmt()
        if self.match(TT.KW_USE):
            return self._parse_use_stmt()
        # IDENTIFIER or NUMBER → assign / constrain
        return self._parse_assign_or_constrain()

    def _parse_return_stmt(self) -> ReturnStmt:
        """return_statement ::= "return" signal ";"  """
        self.consume(TT.KW_RETURN)
        sig = self.parse_signal()
        self.consume(TT.SEMI)
        return ReturnStmt(sig)

    # -- if -------------------------------------------------------------------

    def _parse_if_stmt(self) -> IfStmt:
        """
        if_statement ::= "if" "(" signal ")" "{" statement* "}"
                         ("else" "{" statement* "}")?
        """
        self.consume(TT.KW_IF)
        self.consume(TT.LPAREN)
        condition = self.parse_signal()
        self.consume(TT.RPAREN)
        self.consume(TT.LBRACE)
        then_body: list[Stmt] = []
        while not self.match(TT.RBRACE):
            then_body.append(self.parse_stmt())
        self.consume(TT.RBRACE)

        else_body: list[Stmt] | None = None
        if self.match(TT.KW_ELSE):
            self.consume(TT.KW_ELSE)
            self.consume(TT.LBRACE)
            else_body = []
            while not self.match(TT.RBRACE):
                else_body.append(self.parse_stmt())
            self.consume(TT.RBRACE)

        return IfStmt(condition, then_body, else_body)

    # -- for ------------------------------------------------------------------

    def _parse_for_stmt(self) -> ForStmt:
        """
        for_statement ::= "for" "(" IDENT "in" NUMBER ".." NUMBER ")"
                          "{" statement* "}"
        """
        self.consume(TT.KW_FOR)
        self.consume(TT.LPAREN)
        var = self.consume(TT.IDENTIFIER).value
        self.consume(TT.KW_IN)
        start = int(self.consume(TT.NUMBER).value)
        self.consume(TT.DOTDOT)
        end   = int(self.consume(TT.NUMBER).value)
        self.consume(TT.RPAREN)
        self.consume(TT.LBRACE)
        body: list[Stmt] = []
        while not self.match(TT.RBRACE):
            body.append(self.parse_stmt())
        self.consume(TT.RBRACE)
        return ForStmt(var, start, end, body)

    # -- use ------------------------------------------------------------------

    def _parse_use_stmt(self) -> UseStmt:
        """
        use_statement ::= "use" IDENT "(" arg_list? ")" ("as" alias)? ";"
        """
        self.consume(TT.KW_USE)
        name = self.consume(TT.IDENTIFIER).value
        self.consume(TT.LPAREN)
        args: list[Union[Expr, Signal]] = []
        if not self.match(TT.RPAREN):
            args.append(self._parse_arg())
            while self.match(TT.COMMA):
                self.consume(TT.COMMA)
                args.append(self._parse_arg())
        self.consume(TT.RPAREN)
        alias: Alias | None = None
        if self.match(TT.KW_AS):
            self.consume(TT.KW_AS)
            alias = self._parse_alias()
        self.consume(TT.SEMI)
        return UseStmt(name, args, alias)

    def _parse_arg(self) -> Union[Expr, Signal]:
        """
        arg ::= expression | signal
        expression always starts with "(" → unambiguous LL(1) split.
        """
        if self.match(TT.LPAREN):
            return self.parse_expression()
        return self.parse_signal()

    def _parse_alias(self) -> Alias:
        """
        alias ::= IDENT ("[" (NUMBER | IDENT) "]")*
        """
        name = self.consume(TT.IDENTIFIER).value
        indices: list[Union[int, str]] = []
        while self.match(TT.LBRACKET):
            self.consume(TT.LBRACKET)
            if self.match(TT.NUMBER):
                indices.append(int(self._advance().value))
            else:
                indices.append(self.consume(TT.IDENTIFIER).value)
            self.consume(TT.RBRACKET)
        return Alias(name, indices)

    # ── assign / constrain ────────────────────────────────────────────────────

    def _parse_assign_or_constrain(self) -> Stmt:
        """
        assign_or_constrain
            ::= signal  signal_led_tail ";"
              | NUMBER  number_led_tail ";"

        LL(1): IDENTIFIER → signal-led; NUMBER → number-led.
        """
        if self.match(TT.NUMBER):
            num = int(self._advance().value)
            return self._number_led_tail(num)
        sig = self.parse_signal()
        return self._signal_led_tail(sig)

    def _signal_led_tail(self, sig: Signal) -> Stmt:
        """
        signal_led_tail
            ::= "<==" expression                    → AssignStmt
              | lc_extension "===" expression       → ConstrainStmt  (LC on LHS)
              | "===" expression                    → ConstrainStmt  (signal alone)
        """
        # Assignment: signal <== expression
        if self.match(TT.ASSIGN):
            self.consume(TT.ASSIGN)
            rhs = self.parse_expression()
            self.consume(TT.SEMI)
            return AssignStmt(sig, rhs)

        first = LCTerm(None, sig)

        # Constraint: signal === expression  (signal alone on LHS)
        if self.match(TT.CONSTRAIN):
            self.consume(TT.CONSTRAIN)
            rhs = self.parse_expression()
            self.consume(TT.SEMI)
            return ConstrainStmt(LinearCombination([first], []), rhs)

        # Constraint: signal lc_extension === expression
        ext_signs, ext_terms = self._parse_lc_extension()
        lhs = LinearCombination([first] + ext_terms, ext_signs)
        self.consume(TT.CONSTRAIN)
        rhs = self.parse_expression()
        self.consume(TT.SEMI)
        return ConstrainStmt(lhs, rhs)

    def _number_led_tail(self, num: int) -> Stmt:
        """
        number_led_tail
            ::= "*" signal lc_extension? "===" expression
              | lc_extension             "===" expression
              | "===" expression
        """
        # NUMBER "*" signal  (optionally extend LC)
        if self.match(TT.STAR):
            self.consume(TT.STAR)
            sig   = self.parse_signal()
            first = LCTerm(num, sig)

            if self.match(TT.CONSTRAIN):
                self.consume(TT.CONSTRAIN)
                rhs = self.parse_expression()
                self.consume(TT.SEMI)
                return ConstrainStmt(LinearCombination([first], []), rhs)

            ext_signs, ext_terms = self._parse_lc_extension()
            lhs = LinearCombination([first] + ext_terms, ext_signs)
            self.consume(TT.CONSTRAIN)
            rhs = self.parse_expression()
            self.consume(TT.SEMI)
            return ConstrainStmt(lhs, rhs)

        first = LCTerm(num, None)  # pure constant term

        # NUMBER "===" expression
        if self.match(TT.CONSTRAIN):
            self.consume(TT.CONSTRAIN)
            rhs = self.parse_expression()
            self.consume(TT.SEMI)
            return ConstrainStmt(LinearCombination([first], []), rhs)

        # NUMBER lc_extension "===" expression
        ext_signs, ext_terms = self._parse_lc_extension()
        lhs = LinearCombination([first] + ext_terms, ext_signs)
        self.consume(TT.CONSTRAIN)
        rhs = self.parse_expression()
        self.consume(TT.SEMI)
        return ConstrainStmt(lhs, rhs)

    # ── linear combination helpers ────────────────────────────────────────────

    def _parse_lc_extension(self) -> tuple[list[str], list[LCTerm]]:
        """
        lc_extension ::= ("+" | "-") lc_term (("+" | "-") lc_term)*
        Returns (signs, terms) where len(signs) == len(terms).
        Caller prepends the already-parsed first term.
        """
        signs: list[str]    = []
        terms: list[LCTerm] = []
        while self.match(TT.PLUS, TT.MINUS):
            signs.append(self._advance().value)
            terms.append(self._parse_lc_term())
        return signs, terms

    def _parse_lc_term(self) -> LCTerm:
        """
        lc_term ::= NUMBER ("*" signal)?   e.g.  42  or  3 * x
                  | signal                 e.g.  x   or  sub.out[0]
        """
        if self.match(TT.NUMBER):
            num = int(self._advance().value)
            if self.match(TT.STAR):
                self.consume(TT.STAR)
                sig = self.parse_signal()
                return LCTerm(num, sig)
            return LCTerm(num, None)
        sig = self.parse_signal()
        return LCTerm(None, sig)

    # ── expression ────────────────────────────────────────────────────────────

    def parse_expression(self) -> Expr:
        """
        expression ::= "(" linear_combination ")" ("*" "(" linear_combination ")")?

        All expressions are fully parenthesised by design.
        """
        self.consume(TT.LPAREN)
        lc = self._parse_linear_combination()
        self.consume(TT.RPAREN)
        if self.match(TT.STAR):
            self.consume(TT.STAR)
            self.consume(TT.LPAREN)
            right = self._parse_linear_combination()
            self.consume(TT.RPAREN)
            return ProductExpr(lc, right)
        return LCExpr(lc)

    def _parse_linear_combination(self) -> LinearCombination:
        """
        linear_combination ::= lc_term (("+" | "-") lc_term)*
        """
        first = self._parse_lc_term()
        ext_signs, ext_terms = self._parse_lc_extension()
        return LinearCombination([first] + ext_terms, ext_signs)

    # ── signal ────────────────────────────────────────────────────────────────

    def parse_signal(self) -> Signal:
        """
        signal      ::= signal_part ("." signal_part)*
        signal_part ::= IDENT ("[" NUMBER "]")*
        """
        name    = self.consume(TT.IDENTIFIER).value
        indices: list[int] = []
        while self.match(TT.LBRACKET):
            self.consume(TT.LBRACKET)
            if self.match(TT.NUMBER):
                indices.append(int(self.consume(TT.NUMBER).value))
            else:
                indices.append(self.consume(TT.IDENTIFIER).value)
            self.consume(TT.RBRACKET)
        sub: Signal | None = None
        if self.match(TT.DOT):
            self.consume(TT.DOT)
            sub = self.parse_signal()          # recurse for next part
        return Signal(name, indices, sub)


# ── smoke-test ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    sample = """\
// Groth16 pairing-based verifier
component PairingCheck(vk[8], proof[3]) {
    use MillerLoop(vk[0], proof[0]) as ml;
    use FinalExp(ml) as fe;

    // assignment: signal <== expr
    ml <== (vk[0] + 2 * proof[0]);
    fe <== (ml) * (proof[1]);

    // constraint: lc === expr
    ml + 2 * fe === (vk[0] + 1);
    2 * ml - fe === (proof[0]);
    3           === (vk[1]);

    for (i in 0..8) {
        vk[0] <== (vk[0] + 1);
    }

    if (fe) {
        fe <== (1);
    } else {
        fe <== (0);
    }

    return fe;
}

export PairingCheck(vk, proof);
"""
    from .lexer import Lexer

    tokens  = Lexer(sample).tokenize()
    program = Parser(tokens).parse_program()

    # Pretty-print top-level nodes
    print("=== Program ===")
    print(f"Components : {[c.name for c in program.components]}")
    print(f"Export     : {program.export.name}({[str(s) for s in program.export.signals]})")

    comp = program.components[0]
    print(f"\n=== {comp.name} ===")
    print(f"Params : {comp.params}")
    print(f"Return : {comp.ret}")
    print(f"\nStatements ({len(comp.body)}):")
    for stmt in comp.body:
        print(f"  {stmt}")

    