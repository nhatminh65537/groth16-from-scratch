import re
from dataclasses import dataclass
from enum import Enum, auto
from typing import Iterator


# ----------------------------------------------------------------
#  Token types
# ----------------------------------------------------------------

class TT(Enum):
    # Keywords
    KW_EXPORT    = auto()   # export
    KW_COMPONENT = auto()   # component
    KW_USE       = auto()   # use
    KW_AS        = auto()   # as
    KW_RETURN    = auto()   # return
    KW_IF        = auto()   # if
    KW_ELSE      = auto()   # else
    KW_FOR       = auto()   # for
    KW_IN        = auto()   # in

    # Operators
    ASSIGN       = auto()   # <==   assignment
    CONSTRAIN    = auto()   # ===   constraint
    DOTDOT       = auto()   # ..    range separator
    PLUS         = auto()   # +
    MINUS        = auto()   # -
    STAR         = auto()   # *

    # Delimiters
    LPAREN       = auto()   # (
    RPAREN       = auto()   # )
    LBRACE       = auto()   # {
    RBRACE       = auto()   # }
    LBRACKET     = auto()   # [
    RBRACKET     = auto()   # ]
    DOT          = auto()   # .
    COMMA        = auto()   # ,
    SEMI         = auto()   # ;

    # Literals
    NUMBER       = auto()   # [0-9]+
    IDENTIFIER   = auto()   # [a-zA-Z_][a-zA-Z0-9_]*

    EOF          = auto()


KEYWORDS: dict[str, TT] = {
    "export":    TT.KW_EXPORT,
    "component": TT.KW_COMPONENT,
    "use":       TT.KW_USE,
    "as":        TT.KW_AS,
    "return":    TT.KW_RETURN,
    "if":        TT.KW_IF,
    "else":      TT.KW_ELSE,
    "for":       TT.KW_FOR,
    "in":        TT.KW_IN,
}


# ----------------------------------------------------------------
#  Token spec  (ORDER MATTERS — longer patterns must come first)
# ----------------------------------------------------------------

_TOKEN_SPEC: list[tuple[str, str]] = [
    # Comments (stripped)
    ("COMMENT",   r'//[^\n]*'),

    # Multi-char operators — must precede single-char prefixes
    ("ASSIGN",    r'<=='),       # <==
    ("CONSTRAIN", r'==='),       # ===
    ("DOTDOT",    r'\.\.'),      # ..

    # Arithmetic
    ("PLUS",      r'\+'),
    ("MINUS",     r'-'),
    ("STAR",      r'\*'),

    # Delimiters
    ("LPAREN",    r'\('),
    ("RPAREN",    r'\)'),
    ("LBRACE",    r'\{'),
    ("RBRACE",    r'\}'),
    ("LBRACKET",  r'\['),
    ("RBRACKET",  r'\]'),
    ("DOT",       r'\.'),
    ("COMMA",     r','),
    ("SEMI",      r';'),

    # Literals
    ("NUMBER",    r'[0-9]+'),
    ("IDENTIFIER",r'[a-zA-Z_][a-zA-Z0-9_]*'),

    # Whitespace (stripped)
    ("SKIP",      r'[ \t\r\n]+'),

    # Catch-all for illegal characters
    ("MISMATCH",  r'.'),
]


# ----------------------------------------------------------------
#  Token dataclass
# ----------------------------------------------------------------

@dataclass(frozen=True)
class Token:
    type:  TT
    value: str
    line:  int
    col:   int

    def __repr__(self) -> str:
        return f"Token({self.type.name:<16} {self.value!r:<20} {self.line}:{self.col})"


class LexError(Exception):
    pass


# ----------------------------------------------------------------
#  Lexer
# ----------------------------------------------------------------

class Lexer:
    _MASTER_RE = re.compile(
        '|'.join(f'(?P<{name}>{pattern})' for name, pattern in _TOKEN_SPEC),
        re.UNICODE,
    )

    def __init__(self, source: str) -> None:
        self.source = source

    def _scan(self) -> Iterator[Token]:
        line       = 1
        line_start = 0

        for m in self._MASTER_RE.finditer(self.source):
            kind  = m.lastgroup
            value = m.group()
            col   = m.start() - line_start + 1

            # Skip whitespace and comments; update line counter
            if kind in ("SKIP", "COMMENT"):
                nl = value.count('\n')
                if nl:
                    line      += nl
                    line_start = m.start() + value.rfind('\n') + 1
                continue

            if kind == "MISMATCH":
                raise LexError(
                    f"Unexpected character {value!r} at line {line}, col {col}"
                )

            # Promote identifiers that are keywords
            if kind == "IDENTIFIER" and value in KEYWORDS:
                kind = KEYWORDS[value].name

            yield Token(TT[kind], value, line, col)

        yield Token(TT.EOF, "", line, 0)

    def __iter__(self) -> Iterator[Token]:
        return self._scan()

    def tokenize(self) -> list[Token]:
        return list(self._scan())


# ----------------------------------------------------------------
#  Quick smoke-test
# ----------------------------------------------------------------

if __name__ == "__main__":
    sample = """\
// Miller loop component
component MillerLoop(P[2], Q[2]) {
    use FpDouble(P[0], P[1]) as f;
    use LineEval(Q[0], Q[1]) as l;

    f <== (f) * (l);

    for (i in 0..6) {
        f <== (f) * (l);
    }

    if (f) {
        2 * f - 1 === (f);
    } else {
        0 === (f);
    }

    // final constraint
    f + 3 * l === (1);

    return f;
}

export MillerLoop(f);
"""

    lexer  = Lexer(sample)
    tokens = lexer.tokenize()

    print(f"{'TYPE':<20} {'VALUE':<25} {'LOC'}")
    print("-" * 55)
    for tok in tokens:
        loc = f"{tok.line}:{tok.col}"
        print(f"{tok.type.name:<20} {tok.value!r:<25} {loc}")