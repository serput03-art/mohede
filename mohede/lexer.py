"""Lexer (tokenizer) Mohede.

Mengubah teks sumber menjadi deretan Token. Setiap token mengingat
posisi baris/komnya agar Parser dan Interpreter dapat melaporkan
error dengan penunjuk baris yang akurat.

Kata kunci mendukung dua bahasa sekaligus (alias):
    Indonesia : jika, selainnya, untuk, saat, fungsi, kembalikan, ...
    English   : if,   else,      for,   while, fn,    return,      ...
"""

import math
from dataclasses import dataclass
from typing import Optional

from .errors import MohedeError


@dataclass
class Token:
    type: str
    value: object
    line: int
    col: int
    suffix: Optional[str] = None
    base: int = 10

    def describe(self):
        if self.type == "EOF":
            return "akhir file"
        if self.type == "NEWLINE":
            return "akhir baris"
        return f"'{self.value}'"


# Kata kunci -> tipe token. Alias Indonesia & Inggris dipetakan sama.
KEYWORDS = {
    # deklarasi (v3: buat/tetap/tugas adalah standar utama)
    "let": "LET", "var": "LET", "variabel": "LET", "buat": "LET",
    "const": "CONST", "konstanta": "CONST", "tetap": "CONST",
    "fn": "FN", "func": "FN", "fungsi": "FN", "function": "FN",
    "tugas": "FN",
    # percabangan & perulangan
    "if": "IF", "jika": "IF",
    "else": "ELSE", "selainnya": "ELSE", "selain": "ELSE",
    "while": "WHILE", "saat": "WHILE", "selama": "WHILE",
    "for": "FOR", "untuk": "FOR",
    "ulangi": "REPEAT", "kali": "KALI", "setiap": "SETIAP",
    "in": "IN", "dari": "IN", "dalam": "IN",
    "return": "RETURN", "kembalikan": "RETURN",
    "break": "BREAK", "berhenti": "BREAK",
    "continue": "CONTINUE", "lanjut": "CONTINUE",
    # penanganan error v3
    "coba": "TRY", "tangkap": "CATCH",
    # literal & logika
    "true": "TRUE", "benar": "TRUE", "True": "TRUE",
    "false": "FALSE", "salah": "FALSE", "False": "FALSE",
    "null": "NULL", "kosong": "NULL", "nil": "NULL",
    "and": "AND", "dan": "AND",
    "or": "OR", "atau": "OR",
    "not": "NOT", "bukan": "NOT",
    # struktur aplikasi & modul
    "component": "COMPONENT", "komponen": "COMPONENT",
    "module": "MODULE", "modul": "MODULE",
    "import": "IMPORT", "impor": "IMPORT",
    "as": "AS", "sebagai": "AS",
    # v4.0 reaktif klien & komponen deklaratif
    "klien": "CLIENT",
    "tampilan": "VIEW",
    # v2.0 Future-Gen: konkurensi, kontrak, izin, reaktif/kekal,
    # metaprogramming kompilasi, dan paket lokal
    "jalankan": "JALANKAN", "latar": "LATAR",
    "izin": "IZIN",
    "syarat": "SYARAT", "jamin": "JAMIN",
    "reaktif": "REAKTIF", "kekal": "KEKAL",
    "kompilasi": "COMPILEBLOCK",
    "gunakan": "GUNAKAN", "paket": "PAKET",
    # v2.0.1 async/await
    "asinkron": "ASYNC", "tunggu": "AWAIT",
    # v2.1.0 pattern matching (`pola` & `lainnya` kontekstual di parser)
    "cocokkan": "MATCH",
}

_SINGLE = {
    "+": "PLUS", "-": "MINUS", "*": "STAR", "/": "SLASH", "%": "PERCENT",
    "(": "LPAREN", ")": "RPAREN", "{": "LBRACE", "}": "RBRACE",
    "[": "LBRACK", "]": "RBRACK", ",": "COMMA", ";": "SEMI", ":": "COLON",
    ".": "DOT", "=": "ASSIGN", "<": "LT", ">": "GT", "!": "BANG",
    "?": "QUESTION", "|": "PIPE",
    "&": "AMP", "^": "CARET", "~": "TILDE", "@": "AT",
}
_THREE_TYPE = {
    "...": "SPREAD",
    "<<=": "SHL_ASSIGN",
    ">>=": "SHR_ASSIGN",
}
_MULTI_TYPE = {
    "??": "COALESCE",
    "**": "POWER", "==": "EQ", "!=": "NE", "<=": "LE", ">=": "GE",
    "+=": "PLUS_ASSIGN", "-=": "MINUS_ASSIGN", "*=": "STAR_ASSIGN",
    "/=": "SLASH_ASSIGN", "%=": "PERCENT_ASSIGN", "&&": "AND", "||": "OR",
    "++": "PLUSPLUS", "--": "MINUSMINUS", "=>": "ARROW", "..": "DOTDOT",
    "<<": "SHL", ">>": "SHR",
    "&=": "AMP_ASSIGN", "|=": "PIPE_ASSIGN", "^=": "CARET_ASSIGN",
    "+%": "WRAP_PLUS", "-%": "WRAP_MINUS", "*%": "WRAP_STAR",
    "::": "COLONCOLON", "->": "THIN_ARROW",
}

_UINT64_MAX = (1 << 64) - 1
_INT64_MAX = (1 << 63) - 1
_INT_SUFFIX_MAX = {
    "u8": 0xFF, "u16": 0xFFFF, "u32": 0xFFFFFFFF,
    "u64": _UINT64_MAX, "usize": _UINT64_MAX,
    "i8": 0x7F, "i16": 0x7FFF, "i32": 0x7FFFFFFF,
    "i64": _INT64_MAX, "isize": _INT64_MAX,
}
_SIGNED_SUFFIX_MIN_MAG = {
    "i8": 0x80, "i16": 0x8000, "i32": 0x80000000,
    "i64": 0x8000000000000000, "isize": 0x8000000000000000,
}
_FLOAT_SUFFIXES = frozenset({"f32", "f64"})
_EXPR_END_TOKEN_TYPES = frozenset({
    "NUMBER", "IDENT", "STRING", "RAW_STRING",
    "TRUE", "FALSE", "NULL",
    "RPAREN", "RBRACK", "RBRACE",
    "PLUSPLUS", "MINUSMINUS",
})


def unescape_string(raw):
    """Ubah escape sequence dalam isi string mentah menjadi karakter asli."""
    out = []
    i = 0
    while i < len(raw):
        ch = raw[i]
        if ch == "\\" and i + 1 < len(raw):
            nxt = raw[i + 1]
            mapping = {"n": "\n", "t": "\t", "r": "\r", "0": "\0",
                       "\\": "\\", '"': '"', "'": "'", "$": "$"}
            if nxt == "u" and i + 5 < len(raw) + 1 and \
                    all(c in "0123456789abcdefABCDEF" for c in raw[i + 2:i + 6]) \
                    and len(raw[i + 2:i + 6]) == 4:
                out.append(chr(int(raw[i + 2:i + 6], 16)))
                i += 6
                continue
            out.append(mapping.get(nxt, nxt))
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


class Lexer:
    def __init__(self, source, filename="<input>",
                 start_line=1, start_col=1):
        self.source = source
        self.filename = filename
        self.pos = 0
        self.line = start_line
        self.col = start_col
        self.tokens = []

    # -- utilitas posisi -------------------------------------------------
    def _peek(self, offset=0):
        idx = self.pos + offset
        return self.source[idx] if idx < len(self.source) else "\0"

    def _advance_char(self):
        ch = self.source[self.pos]
        self.pos += 1
        if ch == "\n":
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return ch

    def _error(self, message, line=None, col=None):
        raise MohedeError(message, line or self.line, col or self.col,
                        self.filename, self.source, kind="Error Leksikal")

    # -- tokenisasi ------------------------------------------------------
    def tokenize(self):
        src = self.source
        while self.pos < len(src):
            ch = src[self.pos]
            line, col = self.line, self.col

            if ch in " \t\r":
                self._advance_char()
                continue
            if ch == "\n":
                self._advance_char()
                self.tokens.append(Token("NEWLINE", "\n", line, col))
                continue
            # komentar: // , #, /* ... */
            if ch == "#" or (ch == "/" and self._peek(1) == "/"):
                while self.pos < len(src) and src[self.pos] != "\n":
                    self._advance_char()
                continue
            if ch == "/" and self._peek(1) == "*":
                self._skip_block_comment(line, col)
                continue

            if ch.isdigit():
                self.tokens.append(self._number())
                continue
            if ch in "rR" and self._peek(1) in "\"'":
                self.tokens.append(self._string(raw_mode=True))
                continue
            if ch == '"' or ch == "'":
                self.tokens.append(self._string(raw_mode=False))
                continue
            if ch.isalpha() or ch == "_" or ch == "$":
                self.tokens.append(self._identifier())
                continue

            # operator 3-karakter (spread ..., <<=, >>=)
            three = src[self.pos:self.pos + 3]
            if three in _THREE_TYPE:
                self._advance_char()
                self._advance_char()
                self._advance_char()
                self.tokens.append(Token(_THREE_TYPE[three], three, line, col))
                continue

            # operator multi-karakter
            two = src[self.pos:self.pos + 2]
            if two in _MULTI_TYPE:
                self._advance_char()
                self._advance_char()
                self.tokens.append(
                    Token(_MULTI_TYPE[two], two, line, col))
                continue
            if ch in _SINGLE:
                self._advance_char()
                self.tokens.append(Token(_SINGLE[ch], ch, line, col))
                continue
            self._error(f"Karakter tidak dikenal: {ch!r}", line, col)

        self.tokens.append(Token("EOF", "", self.line, self.col))
        return self.tokens

    def _skip_block_comment(self, start_line, start_col):
        self._advance_char()  # /
        self._advance_char()  # *
        while self.pos < len(self.source):
            if self.source[self.pos] == "*" and self._peek(1) == "/":
                self._advance_char()
                self._advance_char()
                return
            self._advance_char()
        self._error("Komentar /* tidak ditutup", start_line, start_col)

    def _prev_is_unary_minus(self):
        if not self.tokens or self.tokens[-1].type != "MINUS":
            return False
        if len(self.tokens) == 1:
            return True
        return self.tokens[-2].type not in _EXPR_END_TOKEN_TYPES

    def _validate_int_range(self, value, base, suffix, line, col):
        if value > _UINT64_MAX:
            self._error(
                "Literal bilangan bulat melebihi batas 64-bit "
                "(maksimum 18446744073709551615)", line, col)
        unary_minus = self._prev_is_unary_minus()
        if suffix is not None:
            limit = _INT_SUFFIX_MAX[suffix]
            if suffix in _SIGNED_SUFFIX_MIN_MAG and unary_minus:
                limit = _SIGNED_SUFFIX_MIN_MAG[suffix]
            if value > limit:
                self._error(
                    f"Literal bilangan bulat di luar jangkauan tipe '{suffix}'",
                    line, col)
            return
        if base == 10:
            limit = 0x8000000000000000 if unary_minus else _INT64_MAX
            if value > limit:
                self._error(
                    "Literal bilangan bulat melebihi batas bertanda 64-bit (INT64_MAX); "
                    "tambahkan akhiran u64 untuk nilai tak bertanda",
                    line, col)

    def _read_num_suffix(self):
        if not (self._peek().isalnum() or self._peek() == "_"):
            return None
        s_start = self.pos
        while self._peek().isalnum() or self._peek() == "_":
            self._advance_char()
        return self.source[s_start:self.pos]

    def _number(self):
        line, col = self.line, self.col
        if self._peek() == "0" and self._peek(1) in "xXbBoO":
            prefix = self._peek(1).lower()
            self._advance_char()
            self._advance_char()
            if prefix == "x":
                base, valid_digits, label = 16, "0123456789abcdefABCDEF", "heksadesimal"
            elif prefix == "b":
                base, valid_digits, label = 2, "01", "biner"
            else:
                base, valid_digits, label = 8, "01234567", "oktal"
            digits = []
            while True:
                ch = self._peek()
                if ch in valid_digits:
                    digits.append(self._advance_char())
                elif ch == "_":
                    self._advance_char()
                else:
                    break
            suffix = self._read_num_suffix()
            if not digits:
                self._error(f"Literal {label} tidak memiliki digit valid", line, col)
            if suffix is not None and suffix not in _INT_SUFFIX_MAX:
                self._error(
                    f"Digit atau akhiran tidak valid pada literal {label}: '{suffix}'",
                    line, col)
            value = int("".join(digits), base)
            self._validate_int_range(value, base, suffix, line, col)
            return Token("NUMBER", value, line, col, suffix=suffix, base=base)

        start = self.pos
        while self._peek().isdigit() or self._peek() == "_":
            self._advance_char()
        is_float = False
        if self._peek() == "." and self._peek(1).isdigit():
            is_float = True
            self._advance_char()
            while self._peek().isdigit() or self._peek() == "_":
                self._advance_char()
        if self._peek() in "eE":
            nxt = self._peek(1)
            nxt2 = self._peek(2)
            if nxt.isdigit() or (nxt in "+-" and nxt2.isdigit()):
                is_float = True
                self._advance_char()
                if self._peek() in "+-":
                    self._advance_char()
                while self._peek().isdigit() or self._peek() == "_":
                    self._advance_char()
        num_end = self.pos
        suffix = None
        if self._peek().isalpha():
            suffix = self._read_num_suffix()
        if suffix is not None:
            if is_float:
                if suffix not in _FLOAT_SUFFIXES:
                    self._error(f"Akhiran tipe pecahan tidak valid: '{suffix}'", line, col)
            elif suffix in _FLOAT_SUFFIXES:
                is_float = True
            elif suffix not in _INT_SUFFIX_MAX:
                self._error(f"Akhiran tipe angka tidak valid: '{suffix}'", line, col)

        text = self.source[start:num_end].replace("_", "")
        try:
            value = float(text) if is_float else int(text)
        except ValueError:
            self._error("Angka tidak valid atau di luar jangkauan", line, col)
        if is_float:
            if not math.isfinite(value):
                self._error("Angka tidak valid atau di luar jangkauan", line, col)
            return Token("NUMBER", value, line, col, suffix=suffix)
        self._validate_int_range(value, 10, suffix, line, col)
        return Token("NUMBER", value, line, col, suffix=suffix, base=10)

    def _string(self, raw_mode=False):
        line, col = self.line, self.col
        if raw_mode:
            self._advance_char()  # lewati r / R
        quote = self._advance_char()
        is_triple = (self._peek() == quote and self._peek(1) == quote)
        if is_triple:
            self._advance_char()
            self._advance_char()
        raw = []
        depth = 0          # kedalaman ${ ... } (interpolasi)
        inner_quote = None  # string di dalam interpolasi
        while self.pos < len(self.source):
            ch = self.source[self.pos]
            if not is_triple and ch == "\n":
                self._error("String tidak ditutup (string harus "
                            "sebaris)", line, col)
            if raw_mode:
                if is_triple:
                    if ch == quote and self._peek(1) == quote and self._peek(2) == quote:
                        self._advance_char()
                        self._advance_char()
                        self._advance_char()
                        return Token("RAW_STRING", "".join(raw), line, col)
                else:
                    if ch == quote:
                        self._advance_char()
                        return Token("RAW_STRING", "".join(raw), line, col)
                raw.append(self._advance_char())
                continue
            if depth > 0:
                # di dalam ${ ... }: lacak kurung & string bersarang
                if inner_quote:
                    raw.append(self._advance_char())
                    if ch == "\\" and self.pos < len(self.source):
                        raw.append(self._advance_char())
                    elif ch == inner_quote:
                        inner_quote = None
                    continue
                if ch in "\"'":
                    inner_quote = ch
                    raw.append(self._advance_char())
                    continue
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                raw.append(self._advance_char())
                continue
            if ch == "\\":
                raw.append(self._advance_char())
                if self.pos < len(self.source):
                    raw.append(self._advance_char())
                continue
            if ch == "$" and self._peek(1) == "{":
                depth = 1
                raw.append(self._advance_char())
                raw.append(self._advance_char())
                continue
            if is_triple:
                if ch == quote and self._peek(1) == quote and self._peek(2) == quote:
                    self._advance_char()
                    self._advance_char()
                    self._advance_char()
                    return Token("STRING", "".join(raw), line, col)
            elif ch == quote:
                self._advance_char()
                return Token("STRING", "".join(raw), line, col)
            raw.append(self._advance_char())
        self._error("String tidak ditutup", line, col)

    def _identifier(self):
        line, col = self.line, self.col
        start = self.pos
        while True:
            ch = self._peek()
            if ch.isalnum() or ch in "_$":
                self._advance_char()
            else:
                break
        word = self.source[start:self.pos]
        ttype = KEYWORDS.get(word, "IDENT")
        return Token(ttype, word, line, col)
