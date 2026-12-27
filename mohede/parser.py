"""Parser Mohede: token -> AST (recursive descent + precedence).

Titik koma bersifat opsional (gaya modern): parser memakai token
NEWLINE sebagai pemisah pernyataan, tetapi juga menerima ';'.
"""

from . import ast_nodes as ast
from .errors import MohedeError
from .lexer import Lexer, unescape_string

_KEYWORD_TOKEN_TYPES = {
    "LET", "CONST", "FN", "IF", "ELSE", "WHILE", "FOR", "REPEAT",
    "TRY", "CATCH", "TRUE", "FALSE", "NULL", "AND", "OR", "NOT", "IN",
    "COMPONENT", "MODULE", "IMPORT", "AS", "KALI", "SETIAP", "RETURN",
    "BREAK", "CONTINUE", "CLIENT", "VIEW",
    "JALANKAN", "LATAR", "IZIN", "SYARAT", "JAMIN", "REAKTIF", "KEKAL",
    "COMPILEBLOCK", "GUNAKAN", "PAKET", "ASYNC", "AWAIT", "MATCH",
}
_KAPABILITAS_IZIN = {
    "murni", "berkas", "jaringan", "basisdata", "layanan", "antarmuka",
    "masukan", "semua",
}
_ASSIGN_OPS = {
    "ASSIGN": "=", "PLUS_ASSIGN": "+=", "MINUS_ASSIGN": "-=",
    "STAR_ASSIGN": "*=", "SLASH_ASSIGN": "/=", "PERCENT_ASSIGN": "%=",
    "AMP_ASSIGN": "&=", "PIPE_ASSIGN": "|=", "CARET_ASSIGN": "^=",
    "SHL_ASSIGN": "<<=", "SHR_ASSIGN": ">>=",
}
_SEPARATORS = ("NEWLINE", "SEMI", "EOF")
_SIGNED_INT_SUFFIX_MAX = {
    "i8": 0x7F, "i16": 0x7FFF, "i32": 0x7FFFFFFF,
    "i64": 0x7FFFFFFFFFFFFFFF, "isize": 0x7FFFFFFFFFFFFFFF,
}
_SIGNED_INT_MIN_MAG = {
    "i8": 0x80, "i16": 0x8000, "i32": 0x80000000,
    "i64": 0x8000000000000000, "isize": 0x8000000000000000,
}
_POSTFIX_START_TYPES = ("LPAREN", "LBRACK", "DOT", "PLUSPLUS", "MINUSMINUS")
_PRIMITIVE_TYPE_NAMES = frozenset({
    # Primitif sistem (profil inti)
    "u8", "u16", "u32", "u64",
    "i8", "i16", "i32", "i64",
    "usize", "isize",
    "f32", "f64",
    "logika", "kosong", "tak_kembali",
    # Primitif aplikasi & alias dwibahasa
    "bulat", "pecahan", "angka", "teks",
    "daftar", "objek", "semua", "tugas",
    "int", "integer", "float", "number",
    "string", "str", "bool", "boolean",
    "list", "array", "map", "dict",
    "null", "nil", "any", "fn", "fungsi", "function",
})
_GENERIC_CAPABLE_PRIMITIVES = frozenset({
    "daftar", "objek", "list", "array", "map", "dict",
})
_POST_IDENT_WORDS = frozenset({
    "adalah", "itu", "jadi", "menjadi",
    "lebih", "kurang", "sama", "tidak", "jikaKosong",
})
_CONTEXTUAL_STOP_WORDS = _POST_IDENT_WORDS | frozenset({
    "maka", "lakukan", "sampai", "hingga",
    "langkah", "loncat", "selesai", "akhir",
})
_POST_CAST_FOLLOW_TOKS = frozenset({
    "QUESTION", "AS", "COLON", "COMMA", "SEMI", "NEWLINE", "EOF",
    "RPAREN", "RBRACK", "RBRACE", "DOTDOT", "ARROW", "ELSE",
    "POWER", "STAR", "SLASH", "PERCENT", "WRAP_STAR",
    "PLUS", "MINUS", "WRAP_PLUS", "WRAP_MINUS",
    "SHL", "SHR", "AMP", "CARET", "PIPE",
    "LT", "LE", "GT", "GE", "IN", "EQ", "NE",
    "AND", "OR", "COALESCE",
})
_TERNARY_PRESCAN_STOP_TOKS = frozenset({
    "EOF", "LET", "WHILE", "FOR", "REPEAT",
    "TRY", "CATCH", "RETURN", "BREAK", "CONTINUE",
    "IMPORT", "COMPONENT", "MODULE", "VIEW",
    "GUNAKAN", "PAKET", "COMPILEBLOCK",
})
_TERNARY_LINE_CONT_TOKS = frozenset({
    "QUESTION", "COLON", "COMMA",
    "ASSIGN", "PLUS_ASSIGN", "MINUS_ASSIGN", "STAR_ASSIGN", "SLASH_ASSIGN",
    "PERCENT_ASSIGN", "AMP_ASSIGN", "PIPE_ASSIGN", "CARET_ASSIGN",
    "SHL_ASSIGN", "SHR_ASSIGN",
    "COALESCE", "OR", "AND", "EQ", "NE", "LT", "LE", "GT", "GE", "IN",
    "PIPE", "CARET", "AMP", "SHL", "SHR",
    "PLUS", "MINUS", "WRAP_PLUS", "WRAP_MINUS",
    "STAR", "SLASH", "PERCENT", "WRAP_STAR", "POWER",
    "BANG", "NOT", "TILDE", "AWAIT",
    "AS", "ARROW", "THIN_ARROW", "DOT", "COLONCOLON",
    "LPAREN", "LBRACK", "LBRACE",
})
_TERNARY_EXPR_END_TOKS = frozenset({
    "NEWLINE", "SEMI", "EOF",
    "RPAREN", "RBRACK", "RBRACE",
    "COMMA", "LBRACE", "ELSE", "ARROW", "DOTDOT",
    "JAMIN", "KALI", "SETIAP",
})


class Parser:
    def __init__(self, tokens, filename="<input>", source=""):
        self.tokens = tokens
        self.filename = filename
        self.source = source
        self.pos = 0
        self._in_match_guard = False
        self._paper_depth = 0
        self._stop_on_maka = False
        self._disallow_struct_literal = False
        self._pending_gt = 0
        self._generic_depth = 0
        self._in_struct_init_value = False
        self._spec_frames = ()
        self._ternary_q_cache = {}

    def _parse_expr_no_struct_literal(self, push_match=False):
        prev = self._disallow_struct_literal
        prev_frames = self._spec_frames
        prev_gd = self._generic_depth
        prev_gt = self._pending_gt
        prev_siv = self._in_struct_init_value
        self._disallow_struct_literal = True
        self._spec_frames = (
            prev_frames + (("match", prev),) if push_match else ()
        )
        self._generic_depth = 0
        self._pending_gt = 0
        self._in_struct_init_value = False
        try:
            return self.parse_expression()
        finally:
            self._disallow_struct_literal = prev
            self._spec_frames = prev_frames
            self._generic_depth = prev_gd
            self._pending_gt = prev_gt
            self._in_struct_init_value = prev_siv

    def _parse_expr_allow_struct_literal(self, in_struct_init_value=False):
        prev = self._disallow_struct_literal
        prev_frames = self._spec_frames
        prev_gd = self._generic_depth
        prev_gt = self._pending_gt
        prev_siv = self._in_struct_init_value
        self._disallow_struct_literal = False
        self._spec_frames = ()
        self._generic_depth = 0
        self._pending_gt = 0
        self._in_struct_init_value = in_struct_init_value
        try:
            return self.parse_expression()
        finally:
            self._disallow_struct_literal = prev
            self._spec_frames = prev_frames
            self._generic_depth = prev_gd
            self._pending_gt = prev_gt
            self._in_struct_init_value = prev_siv

    def _is_ident(self, *names, offset=0):
        tok = self.current() if offset == 0 else self.peek(offset)
        return tok.type == "IDENT" and tok.value in names

    def _is_paper_closer(self, stop_words):
        if self.at_end():
            return True
        tok = self.current()
        if "else" in stop_words and tok.type == "ELSE":
            return True
        if "catch" in stop_words and tok.type == "CATCH":
            return True
        if tok.type == "IDENT" and tok.value in stop_words:
            nxt = self.peek().type
            if nxt in ("NEWLINE", "SEMI", "EOF", "RBRACE"):
                return True
        return False

    def _parse_paper_block(self, open_tok, label, stop_words=("selesai", "akhir"),
                           consume_end=True):
        """Parse blok bergaya kertas (tanpa `{ }`) sampai kata penutup `selesai`."""
        statements = []
        self._paper_depth += 1
        try:
            self.skip_separators()
            while not self._is_paper_closer(stop_words):
                statements.append(self.parse_statement())
                self.skip_separators()
        finally:
            self._paper_depth -= 1
        if consume_end:
            if self._is_ident("selesai", "akhir") and \
                    self.peek().type in ("NEWLINE", "SEMI", "EOF", "RBRACE"):
                self.advance()
            else:
                raise self._error(
                    f"Blok '{label}' yang dimulai di baris {open_tok.line} belum ditutup "
                    f"— tambahkan kata 'selesai' di akhirnya (atau gunakan kurung '{{ ... }}')",
                    self.current())
        return ast.Block(statements, open_tok.line, open_tok.col)

    def _parse_inline_args(self):
        """Parse daftar argumen tanpa tanda kurung hingga akhir baris (untuk `tulis "Halo", nama`)."""
        args = []
        stop_types = ("NEWLINE", "SEMI", "RBRACE", "EOF", "ELSE", "CATCH")
        if self.check(*stop_types):
            return args
        if self._paper_depth > 0 and self._is_ident("selesai", "akhir") \
                and self.peek().type in ("NEWLINE", "SEMI", "EOF", "RBRACE"):
            return args
        args.append(self.parse_expression())
        while self.match("COMMA"):
            self.skip_newlines()
            args.append(self.parse_expression())
        return args

    # ------------------------------------------------------------ util
    def current(self):
        return self.tokens[min(self.pos, len(self.tokens) - 1)]

    def peek(self, offset=1):
        idx = min(self.pos + offset, len(self.tokens) - 1)
        return self.tokens[idx]

    def previous(self):
        return self.tokens[max(self.pos - 1, 0)]

    def at_end(self):
        return self.current().type == "EOF"

    def advance(self):
        tok = self.current()
        if not self.at_end():
            self.pos += 1
        return tok

    def check(self, *types):
        return self.current().type in types

    def match(self, *types):
        if self.check(*types):
            return self.advance()
        return None

    def expect(self, ttype, message):
        if self.check(ttype):
            return self.advance()
        tok = self.current()
        raise self._error(f"{message}; ditemukan {tok.describe()}", tok)

    def _error(self, message, tok=None):
        tok = tok or self.current()
        return MohedeError(message, tok.line, tok.col,
                         self.filename, self.source, kind="Error Sintaks")

    def skip_newlines(self):
        while self.check("NEWLINE"):
            self.advance()

    def skip_separators(self):
        while self.check("NEWLINE", "SEMI"):
            self.advance()

    # ------------------------------------------------------------ program
    def parse(self):
        first = self.current()
        statements = []
        self.skip_separators()
        while not self.at_end():
            statements.append(self.parse_statement())
            self.skip_separators()
        return ast.Program(statements, first.line, first.col)

    def parse_expression_only(self):
        """Untuk sub-parser interpolasi string ${ ... }."""
        self.skip_separators()
        expr = self.parse_expression()
        self.skip_separators()
        if not self.at_end():
            raise self._error(
                f"Isi interpolasi tidak valid; ditemukan "
                f"{self.current().describe()}")
        return expr

    # ------------------------------------------------------------ pernyataan
    def parse_statement(self):
        tok = self.current()
        t = tok.type
        if t == "AT":
            return self.parse_annotated_decl()
        if t == "FN" and self.peek().type == "IDENT":
            return self.parse_fn_decl()
        if t == "ASYNC" and self.peek().type == "FN" and self.peek(2).type == "IDENT":
            self.advance()
            return self.parse_fn_decl(is_async=True)
        if t == "IDENT" and tok.value == "ekspor" and (
                (self.peek().type == "FN" and self.peek(2).type == "IDENT")
                or (self.peek().type == "ASYNC" and self.peek(2).type == "FN"
                    and self.peek(3).type == "IDENT")):
            self.advance()  # ekspor
            is_async = bool(self.match("ASYNC"))
            return self.parse_fn_decl(is_async=is_async, is_export=True)
        if t == "IDENT" and tok.value == "struktur" and self.peek().type == "IDENT" \
                and self.peek().value not in _POST_IDENT_WORDS:
            return self.parse_struct_decl()
        if t == "IDENT" and tok.value == "gabungan" and self.peek().type == "IDENT" \
                and self.peek().value not in _POST_IDENT_WORDS:
            return self.parse_union_decl()
        if t == "IDENT" and tok.value == "enum" and self.peek().type == "IDENT" \
                and self.peek().value not in _POST_IDENT_WORDS:
            return self.parse_enum_decl()
        if t == "IDENT" and tok.value == "eksternal" \
                and self.peek().type in ("STRING", "RAW_STRING", "LBRACE"):
            return self.parse_extern_decl()
        if t == "IDENT" and tok.value == "statis" and (
                self.peek().type == "CONST"
                or (self.peek().type == "IDENT"
                    and self.peek().value not in _POST_IDENT_WORDS
                    and self.peek(2).type in ("COLON", "ASSIGN"))):
            return self.parse_static_decl()
        if t == "IDENT" and tok.value == "bahaya" and (
                self.peek().type == "LBRACE"
                or (self.peek().type == "NEWLINE" and self.peek(2).type == "LBRACE")):
            return self.parse_unsafe_block()
        if t == "IDENT" and tok.value == "rakitan" and (
                self.peek().type == "LBRACE"
                or (self.peek().type == "NEWLINE" and self.peek(2).type == "LBRACE")):
            return self.parse_inline_asm()
        if t == "IDENT" and tok.value == "pastikan_kompilasi" \
                and self.peek().type == "LPAREN":
            return self.parse_compile_assert()
        if t == "IDENT" and tok.value == "tunda" and (
                self.peek().type == "LBRACE"
                or (self.peek().type == "NEWLINE" and self.peek(2).type == "LBRACE")
                or (self.peek().type in ("IF", "WHILE", "FOR", "RETURN", "LET", "CONST"))
                or (self.peek().type == "IDENT"
                    and self.peek().value not in _CONTEXTUAL_STOP_WORDS)):
            return self.parse_defer_stmt()
        if t == "VIEW" and self.peek().type == "IDENT":
            return self.parse_view_decl()
        if t in ("COMPONENT", "MODULE"):
            return self.parse_component_or_module()
        if t == "IDENT" and tok.value in ("kelas", "class") \
                and self.peek().type == "IDENT":
            return self.parse_class()
        if t == "IDENT" and tok.value in ("sifat", "antarmuka", "trait", "interface") \
                and self.peek().type == "IDENT":
            return self.parse_trait()
        if t == "IDENT" and tok.value in ("terapkan", "implementasi", "impl") \
                and self.peek().type in ("IDENT", "LT"):
            return self.parse_impl()
        if t == "IDENT" and tok.value == "hitung" and (
                self.peek().type == "IN"
                or (self.peek().type == "IDENT" and self.peek(2).type == "IN")):
            return self.parse_hitung()
        if t == "IF":
            return self.parse_if()
        if t == "WHILE":
            return self.parse_while()
        if t == "FOR":
            return self.parse_for()
        if t == "REPEAT":
            return self.parse_repeat()
        if t == "TRY":
            return self.parse_try()
        if t == "RETURN":
            self.advance()
            value = None
            if not self.check("NEWLINE", "SEMI", "RBRACE", "EOF", "ELSE", "CATCH") \
                    and not (self._paper_depth > 0 and self._is_ident("selesai", "akhir")):
                value = self.parse_expression()
            return ast.ReturnStmt(value, tok.line, tok.col)
        if t == "BREAK":
            self.advance()
            return ast.BreakStmt(tok.line, tok.col)
        if t == "CONTINUE":
            self.advance()
            return ast.ContinueStmt(tok.line, tok.col)
        if t in ("LET", "CONST", "REAKTIF", "KEKAL"):
            return self.parse_let_decl()
        if t == "IDENT" and tok.value == "simpan" and self.peek().type == "IDENT":
            return self.parse_paper_simpan()
        if t == "IDENT" and tok.value == "tanya" and self.peek().type == "IDENT" \
                and self.peek(2).type not in ("LPAREN", "DOT", "LBRACK", "ASSIGN",
                                              "PLUS_ASSIGN", "MINUS_ASSIGN",
                                              "STAR_ASSIGN", "SLASH_ASSIGN",
                                              "PERCENT_ASSIGN", "AMP_ASSIGN",
                                              "PIPE_ASSIGN", "CARET_ASSIGN",
                                              "SHL_ASSIGN", "SHR_ASSIGN"):
            return self.parse_paper_tanya()
        if t == "IDENT" and tok.value in ("ubah", "ganti") \
                and self.peek().type == "IDENT" \
                and (self.peek(2).type == "ASSIGN"
                     or self._is_ident("jadi", "menjadi", offset=2)):
            return self.parse_paper_ubah()
        if t == "IDENT" and tok.value in ("tambah", "kurangi") \
                and self.peek().type == "IDENT" \
                and self._is_ident("dengan", offset=2):
            return self.parse_paper_compound()
        # Bedakan argumen daftar di 'tulis [1]' dari indeks 'tulis[1]'.
        if t == "IDENT" and tok.value in ("tulis", "ucapkan", "bilang", "cetak", "tampilkan") \
                and not (self.peek().type == "LBRACK" and self.peek().col == tok.col + len(tok.value)) \
                and self.peek().type not in (
                    "LPAREN", "DOT", "ASSIGN",
                    "PLUS_ASSIGN", "MINUS_ASSIGN", "STAR_ASSIGN",
                    "SLASH_ASSIGN", "PERCENT_ASSIGN",
                    "AMP_ASSIGN", "PIPE_ASSIGN", "CARET_ASSIGN",
                    "SHL_ASSIGN", "SHR_ASSIGN",
                    "PLUSPLUS", "MINUSMINUS", "ARROW",
                    "NEWLINE", "SEMI", "RBRACE", "EOF", "ELSE", "CATCH"):
            self.advance()
            args = self._parse_inline_args()
            call = ast.Call(ast.Var(tok.value, tok.line, tok.col),
                            args, tok.line, tok.col)
            return ast.ExprStmt(call, tok.line, tok.col)
        if t == "IDENT" and self._is_ident("adalah", "itu", offset=1) \
                and not (self.peek().value == "adalah" and self.peek(2).type == "LPAREN"):
            return self.parse_paper_adalah()
        if t == "IDENT" and self._is_ident("jadi", "menjadi", offset=1):
            return self.parse_paper_jadi()
        if t == "IMPORT":
            return self.parse_import()
        if t == "GUNAKAN":
            return self.parse_use()
        if t == "IZIN":
            return self.parse_izin_statement()
        if t == "COMPILEBLOCK":
            self.advance()
            self.skip_newlines()
            body = self.parse_block()
            return ast.KompilasiStmt(body, tok.line, tok.col)
        if t == "JALANKAN":
            if self.peek().type == "LATAR" or (
                    self.peek().type == "NEWLINE" and self.peek(2).type == "LATAR"):
                body, bg_tok = self._parse_background_block()
                return ast.BackgroundStmt(body, bg_tok.line, bg_tok.col)
            self.advance()
            fn_tok = self.expect("IDENT", "Diharapkan 'latar' atau nama tugas setelah 'jalankan'")
            if self.check("LPAREN"):
                self.pos -= 1
                expr = self.parse_expression()
                return ast.ExprStmt(expr, tok.line, tok.col)
            args = self._parse_inline_args()
            call = ast.Call(ast.Var(fn_tok.value, fn_tok.line, fn_tok.col),
                            args, tok.line, tok.col)
            return ast.ExprStmt(call, tok.line, tok.col)
        if t == "LBRACE":
            return self.parse_block()
        expr = self.parse_expression()
        return ast.ExprStmt(expr, expr.line, expr.col)

    def parse_block(self):
        open_tok = self.expect("LBRACE", "Diharapkan '{' untuk memulai blok")
        statements = []
        prev_disallow = self._disallow_struct_literal
        prev_frames = self._spec_frames
        prev_gd = self._generic_depth
        prev_siv = self._in_struct_init_value
        self._disallow_struct_literal = False
        self._spec_frames = ()
        self._generic_depth = 0
        self._in_struct_init_value = False
        try:
            self.skip_separators()
            while not self.check("RBRACE") and not self.at_end():
                statements.append(self.parse_statement())
                self.skip_separators()
        finally:
            self._disallow_struct_literal = prev_disallow
            self._spec_frames = prev_frames
            self._generic_depth = prev_gd
            self._in_struct_init_value = prev_siv
        self.expect("RBRACE",
                    "Diharapkan '}' untuk menutup blok yang dibuka di "
                    f"baris {open_tok.line}")
        return ast.Block(statements, open_tok.line, open_tok.col)

    def parse_let_decl(self, attrs=None):
        first = self.current()
        is_const = False
        reactive = False
        persistent = False
        while self.check("LET", "CONST", "REAKTIF", "KEKAL"):
            kind = self.advance().type
            if kind == "CONST":
                is_const = True
            elif kind == "REAKTIF":
                reactive = True
            elif kind == "KEKAL":
                persistent = True
        name_tok = self.expect("IDENT", "Diharapkan nama variabel")
        type_expr = self._parse_optional_type_expr()
        type_name = ast.type_expr_to_str(type_expr) if type_expr is not None else None
        value = None
        if self.match("ASSIGN"):
            self.skip_newlines()
            value = self.parse_expression()
        elif self._is_ident("adalah", "itu"):
            self.advance()
            self.skip_newlines()
            value = self.parse_expression()
        return ast.LetDecl(name=name_tok.value, value=value,
                           is_const=is_const, type_name=type_name,
                           reactive=reactive, persistent=persistent,
                           line=first.line, col=first.col,
                           type_expr=type_expr, attrs=list(attrs) if attrs else [])

    def parse_paper_simpan(self):
        first = self.advance()  # simpan
        name_tok = self.expect("IDENT", "Diharapkan nama variabel setelah 'simpan'")
        type_expr = self._parse_optional_type_expr()
        type_name = ast.type_expr_to_str(type_expr) if type_expr is not None else None
        if self.match("ASSIGN") or self._is_ident("adalah", "itu"):
            if self.previous().type != "ASSIGN":
                self.advance()
            self.skip_newlines()
            value = self.parse_expression()
        else:
            value = None
        return ast.LetDecl(name=name_tok.value, value=value,
                           is_const=False, type_name=type_name,
                           line=first.line, col=first.col,
                           type_expr=type_expr)

    def parse_paper_adalah(self):
        name_tok = self.advance()
        self.advance()  # adalah / itu
        self.skip_newlines()
        value = self.parse_expression()
        return ast.LetDecl(name=name_tok.value, value=value,
                           is_const=False, type_name=None,
                           line=name_tok.line, col=name_tok.col)

    def parse_paper_tanya(self):
        first = self.advance()  # tanya
        var_tok = self.expect("IDENT", "Diharapkan nama variabel setelah 'tanya'")
        args = []
        if not self.check("NEWLINE", "SEMI", "RBRACE", "EOF", "ELSE", "CATCH"):
            args.append(self.parse_expression())
        call = ast.Call(ast.Var("masukan", first.line, first.col),
                        args, first.line, first.col)
        return ast.LetDecl(name=var_tok.value, value=call,
                           is_const=False, type_name=None,
                           line=first.line, col=first.col)

    def parse_paper_ubah(self):
        first = self.advance()  # ubah / ganti
        var_tok = self.expect("IDENT", "Diharapkan nama variabel yang ingin diubah")
        if self.match("ASSIGN"):
            pass
        elif self._is_ident("jadi", "menjadi"):
            self.advance()
        self.skip_newlines()
        val = self.parse_expression()
        return ast.ExprStmt(
            ast.AssignExpr(ast.Var(var_tok.value, var_tok.line, var_tok.col),
                           "=", val, first.line, first.col),
            first.line, first.col)

    def parse_paper_jadi(self):
        var_tok = self.advance()
        self.advance()  # jadi / menjadi
        self.skip_newlines()
        val = self.parse_expression()
        return ast.ExprStmt(
            ast.AssignExpr(ast.Var(var_tok.value, var_tok.line, var_tok.col),
                           "=", val, var_tok.line, var_tok.col),
            var_tok.line, var_tok.col)

    def parse_paper_compound(self):
        op_tok = self.advance()  # tambah / kurangi
        op = "+=" if op_tok.value == "tambah" else "-="
        var_tok = self.expect("IDENT", "Diharapkan nama variabel")
        self.advance()  # dengan
        self.skip_newlines()
        val = self.parse_expression()
        return ast.ExprStmt(
            ast.AssignExpr(ast.Var(var_tok.value, var_tok.line, var_tok.col),
                           op, val, op_tok.line, op_tok.col),
            op_tok.line, op_tok.col)

    def _parse_range_loop_tail(self, tok, var_name):
        """Parse `dari <awal> sampai <akhir> [langkah <step>] ({ ... } | ... selesai)`."""
        self.expect("IN", "Diharapkan 'dari' pada perulangan rentang "
                          "(contoh: hitung i dari 1 sampai 5)")
        self.skip_newlines()
        start = self.parse_expression()
        if self.match("DOTDOT"):
            self.skip_newlines()
            end = self._parse_expr_no_struct_literal()
        elif self._is_ident("sampai", "hingga"):
            self.advance()
            self.skip_newlines()
            end = self._parse_expr_no_struct_literal()
        else:
            raise self._error(
                "Diharapkan kata 'sampai' atau '..' pada perulangan rentang "
                "(contoh: hitung i dari 1 sampai 5)", self.current())
        step = None
        if self._is_ident("langkah", "loncat"):
            self.advance()
            self.skip_newlines()
            step = self._parse_expr_no_struct_literal()
        has_maka = False
        if self._is_ident("maka", "lakukan"):
            self.advance()
            has_maka = True
        if self.check("LBRACE") or (self.check("NEWLINE") and self.peek().type == "LBRACE"):
            self.skip_newlines()
            body = self.parse_block()
        elif has_maka and not self.check("NEWLINE", "SEMI", "EOF"):
            stmt = self.parse_statement()
            body = ast.Block([stmt], stmt.line, stmt.col)
        else:
            body = self._parse_paper_block(tok, "hitung")
        return ast.ForRangeStmt(var_name=var_name, start=start, end=end,
                                step=step, body=body,
                                line=tok.line, col=tok.col)

    def parse_hitung(self):
        tok = self.advance()  # hitung
        if self.check("IN"):
            var_name = "angka"
        else:
            var_tok = self.expect("IDENT", "Diharapkan nama variabel hitungan (contoh: hitung i dari 1 sampai 5)")
            var_name = var_tok.value
        return self._parse_range_loop_tail(tok, var_name)

    def _parse_contracts(self):
        """[syarat ekspresi] [jamin ekspresi] sebelum badan fungsi."""
        syarat = None
        jamin = None
        self.skip_newlines()
        if self.match("SYARAT"):
            self.skip_newlines()
            syarat = self._parse_expr_no_struct_literal()
        self.skip_newlines()
        if self.match("JAMIN"):
            self.skip_newlines()
            jamin = self._parse_expr_no_struct_literal()
        self.skip_newlines()
        return syarat, jamin

    def _parse_izin_caps(self):
        tok = self.advance()  # IZIN
        self.expect("LPAREN", "Diharapkan '(' setelah 'izin'")
        caps = []
        self.skip_newlines()
        if not self.check("RPAREN"):
            while True:
                self.skip_newlines()
                cap_tok = self.expect(
                    "IDENT", "Diharapkan nama kapabilitas izin "
                             "(murni, berkas, jaringan, basisdata, "
                             "layanan, antarmuka, masukan)")
                cap = cap_tok.value
                if cap not in _KAPABILITAS_IZIN:
                    raise self._error(
                        f"Kapabilitas izin tidak dikenal: '{cap}' "
                        f"(pilihan: {', '.join(sorted(_KAPABILITAS_IZIN))})",
                        cap_tok)
                caps.append(cap)
                self.skip_newlines()
                if not self.match("COMMA"):
                    break
        self.skip_newlines()
        self.expect("RPAREN", "Diharapkan ')' setelah daftar izin")
        self.skip_newlines()
        return caps, tok

    def parse_izin_statement(self):
        caps, tok = self._parse_izin_caps()
        is_async = False
        if self.match("ASYNC"):
            is_async = True
            if not self.check("FN"):
                raise self._error(
                    "Diharapkan 'tugas' setelah 'asinkron'", self.current())
        if self.check("FN"):
            return self.parse_fn_decl(izin=caps, is_async=is_async)
        if self.check("LBRACE"):
            body = self.parse_block()
            return ast.IzinBlockStmt(caps, body, tok.line, tok.col)
        raise self._error(
            "Diharapkan 'tugas' atau blok '{' setelah izin(...)", tok)

    def parse_use(self):
        tok = self.advance()  # GUNAKAN
        self.match("PAKET")
        self.skip_newlines()
        if self.check("STRING"):
            path_tok = self.advance()
            raw = path_tok.value
            if "${" in raw:
                raise self._error(
                    "Nama paket tidak boleh memakai interpolasi ${...}",
                    path_tok)
            path = unescape_string(raw)
        elif self.check("IDENT"):
            path = self.advance().value
        else:
            raise self._error(
                "Diharapkan nama paket atau path string setelah "
                "'gunakan', contoh: gunakan paket atau "
                "gunakan \"libku\" sebagai Lib")
        alias = None
        self.skip_newlines()
        if self.match("AS"):
            alias_tok = self.expect(
                "IDENT", "Diharapkan alias setelah 'sebagai'")
            alias = alias_tok.value
        return ast.ImportStmt(path, alias, tok.line, tok.col)

    def _parse_background_block(self):
        tok = self.advance()  # JALANKAN
        self.skip_newlines()
        self.expect("LATAR", "Diharapkan 'latar' setelah 'jalankan' "
                             "(konkurensi terstruktur)")
        self.skip_newlines()
        body = self.parse_block()
        return body, tok

    # ------------------------------------------------------------ v3.0.0 tipe
    def _consume_type_gt(self):
        if self._pending_gt > 0:
            self._pending_gt -= 1
            return
        tok = self.current()
        if tok.type == "GT":
            self.advance()
            return
        if tok.type == "SHR" and self._generic_depth >= 2:
            self.advance()
            self._pending_gt += 1
            return
        raise self._error(
            f"Diharapkan '>' untuk menutup argumen tipe generik; "
            f"ditemukan {tok.describe()}", tok)

    def _parse_optional_type_params_with_bounds(self):
        """Parse parameter tipe generik opsional dengan batas sifat: `<T: Sifat1 + Sifat2, U>`."""
        if not self.check("LT"):
            return [], {}
        self.advance()  # <
        params = []
        bounds = {}
        self.skip_newlines()
        if not self.check("GT"):
            while True:
                self.skip_newlines()
                p_tok = self.expect("IDENT", "Diharapkan nama parameter tipe generik")
                params.append(p_tok.value)
                self.skip_newlines()
                if self.match("COLON"):
                    b_list = []
                    while True:
                        self.skip_newlines()
                        b_tok = self.expect("IDENT", "Diharapkan nama sifat/batasan setelah ':'")
                        b_list.append(b_tok.value)
                        self.skip_newlines()
                        if not self.match("PLUS"):
                            break
                    bounds[p_tok.value] = b_list
                if not self.match("COMMA"):
                    break
                self.skip_newlines()
                if self.check("GT"):
                    break
        self.skip_newlines()
        self.expect("GT", "Diharapkan '>' untuk menutup parameter tipe generik")
        return params, bounds

    def _parse_optional_type_params(self):
        """Parse parameter tipe generik opsional: `<T, U>`."""
        params, _bounds = self._parse_optional_type_params_with_bounds()
        return params

    def _parse_generic_type_args(self):
        self.expect("LT", "Diharapkan '<' untuk argumen tipe generik")
        self._generic_depth += 1
        try:
            args = []
            self.skip_newlines()
            if self._pending_gt == 0 and not self.check("GT", "SHR"):
                while True:
                    self.skip_newlines()
                    args.append(self._parse_type_expr())
                    if self._pending_gt > 0:
                        break
                    self.skip_newlines()
                    if not self.match("COMMA"):
                        break
                    self.skip_newlines()
                    if self.check("GT", "SHR"):
                        break
            if self._pending_gt == 0:
                self.skip_newlines()
            self._consume_type_gt()
            return args
        finally:
            self._generic_depth -= 1

    def _parse_base_type(self, in_expr=False):
        tok = self.current()

        # Pointer mentah: *T, **T, *tetap T, *volatil T, *tetap volatil T
        if tok.type == "STAR":
            self.advance()
            is_const = False
            is_volatile = False
            while True:
                if self.match("CONST"):
                    is_const = True
                elif self._is_ident("volatil"):
                    self.advance()
                    is_volatile = True
                else:
                    break
            inner = self._parse_base_type(in_expr=in_expr)
            return ast.TypePointer(inner=inner, is_const=is_const,
                                   is_volatile=is_volatile,
                                   line=tok.line, col=tok.col)

        if tok.type == "POWER":
            self.advance()
            is_const = False
            is_volatile = False
            while True:
                if self.match("CONST"):
                    is_const = True
                elif self._is_ident("volatil"):
                    self.advance()
                    is_volatile = True
                else:
                    break
            inner = self._parse_base_type(in_expr=in_expr)
            inner_ptr = ast.TypePointer(inner=inner, is_const=is_const,
                                        is_volatile=is_volatile,
                                        line=tok.line, col=tok.col + 1)
            return ast.TypePointer(inner=inner_ptr, is_const=False,
                                   is_volatile=False,
                                   line=tok.line, col=tok.col)

        # Irisan non-owning: &[T] atau &tetap [T]
        if tok.type == "AMP":
            self.advance()
            is_const = bool(self.match("CONST"))
            self.expect("LBRACK", "Diharapkan '[' pada tipe irisan &[T] atau &tetap [T]")
            prev_gd = self._generic_depth
            prev_gt = self._pending_gt
            self._generic_depth = 0
            self._pending_gt = 0
            try:
                self.skip_newlines()
                elem = self._parse_type_expr()
                if self._pending_gt != 0:
                    raise self._error(
                        "Token '>' berlebih di dalam tipe irisan &[T]",
                        self.current())
                self.skip_newlines()
                self.expect("RBRACK", "Diharapkan ']' untuk menutup tipe irisan &[T]")
            finally:
                self._generic_depth = prev_gd
                self._pending_gt = prev_gt
            return ast.TypeSlice(elem=elem, is_const=is_const,
                                 line=tok.line, col=tok.col)

        # Array berukuran tetap: [T; N]
        if tok.type == "LBRACK":
            self.advance()
            prev_gd = self._generic_depth
            prev_gt = self._pending_gt
            self._generic_depth = 0
            self._pending_gt = 0
            try:
                self.skip_newlines()
                elem = self._parse_type_expr()
                if self._pending_gt != 0:
                    raise self._error(
                        "Token '>' berlebih di dalam tipe array [T; N]",
                        self.current())
                self.skip_newlines()
                self.expect("SEMI", "Diharapkan ';' pada tipe array tetap [T; N]")
                self.skip_newlines()
                length = self._parse_expr_allow_struct_literal()
                self.skip_newlines()
                self.expect("RBRACK", "Diharapkan ']' untuk menutup tipe array [T; N]")
            finally:
                self._generic_depth = prev_gd
                self._pending_gt = prev_gt
            return ast.TypeArray(elem=elem, length=length,
                                 line=tok.line, col=tok.col)

        # Tipe berkurung: (T)
        if tok.type == "LPAREN":
            self.advance()
            prev_gd = self._generic_depth
            prev_gt = self._pending_gt
            self._generic_depth = 0
            self._pending_gt = 0
            try:
                self.skip_newlines()
                inner = self._parse_type_expr()
                if self._pending_gt != 0:
                    raise self._error(
                        "Token '>' berlebih di dalam tipe berkurung (T)",
                        self.current())
                self.skip_newlines()
                self.expect("RPAREN", "Diharapkan ')' untuk menutup tipe")
            finally:
                self._generic_depth = prev_gd
                self._pending_gt = prev_gt
            return inner

        # Pointer fungsi: tugas(u64, u64): u64 atau tugas(u64, u64) -> u64
        if tok.type == "FN" and self.peek().type == "LPAREN":
            self.advance()  # tugas / fn
            self.advance()  # (
            param_types = []
            prev_gd = self._generic_depth
            prev_gt = self._pending_gt
            self._generic_depth = 0
            self._pending_gt = 0
            try:
                self.skip_newlines()
                if not self.check("RPAREN"):
                    while True:
                        self.skip_newlines()
                        # Izinkan opsional label `nama: Tipe` selain `Tipe` polos
                        if self.check("IDENT") and self.peek().type == "COLON":
                            self.advance()
                            self.advance()
                            self.skip_newlines()
                        param_types.append(self._parse_type_expr())
                        if self._pending_gt != 0:
                            raise self._error(
                                "Token '>' berlebih di dalam daftar parameter tipe fungsi",
                                self.current())
                        self.skip_newlines()
                        if not self.match("COMMA"):
                            break
                        self.skip_newlines()
                        if self.check("RPAREN"):
                            break
                self.skip_newlines()
                self.expect("RPAREN", "Diharapkan ')' pada tipe fungsi")
            finally:
                self._generic_depth = prev_gd
                self._pending_gt = prev_gt
            ret_type = None
            if self._pending_gt == 0:
                if self.match("THIN_ARROW"):
                    self.skip_newlines()
                    ret_type = self._parse_type_expr(in_expr=in_expr)
                elif self.check("COLON"):
                    take_colon = True
                    if in_expr and any(f == "ternary" for f in self._spec_frames):
                        take_colon = self._colon_starts_fn_return_type()
                    if take_colon:
                        self.advance()
                        self.skip_newlines()
                        ret_type = self._parse_type_expr(in_expr=in_expr)
            return ast.TypeFn(param_types=param_types, return_type=ret_type,
                              line=tok.line, col=tok.col)

        # Primitif atau nama tipe (termasuk `kosong`/`tugas` dan `Mod.Kelas`)
        if tok.type in ("IDENT", "NULL", "FN"):
            self.advance()
            parts = [str(tok.value)]
        else:
            type_tok = self.expect("IDENT", "Diharapkan nama tipe")
            parts = [type_tok.value]
        while self._pending_gt == 0 and self.match("DOT"):
            seg = self.expect("IDENT", "Diharapkan nama tipe setelah '.'")
            parts.append(seg.value)
        full_name = ".".join(parts)

        type_args = []
        is_plain_prim = (
            len(parts) == 1
            and full_name in _PRIMITIVE_TYPE_NAMES
            and full_name not in _GENERIC_CAPABLE_PRIMITIVES
        )
        if not is_plain_prim and self._pending_gt == 0 and self.check("LT"):
            if in_expr:
                save_pos = self.pos
                save_gt = self._pending_gt
                save_depth = self._generic_depth
                try:
                    type_args = self._parse_generic_type_args()
                    if self._pending_gt != 0 or not self._can_follow_cast_expr():
                        self.pos = save_pos
                        self._pending_gt = save_gt
                        self._generic_depth = save_depth
                        type_args = []
                except MohedeError:
                    self.pos = save_pos
                    self._pending_gt = save_gt
                    self._generic_depth = save_depth
                    type_args = []
            else:
                type_args = self._parse_generic_type_args()

        # Kompatibilitas mundur anotasi lama `T[]`
        while self._pending_gt == 0 and self.check("LBRACK") and self.peek().type == "RBRACK":
            self.advance()
            self.advance()

        if type_args or "." in full_name or full_name not in _PRIMITIVE_TYPE_NAMES:
            return ast.TypeNamed(name=full_name, type_args=type_args,
                                 line=tok.line, col=tok.col)
        return ast.TypePrimitive(name=full_name, line=tok.line, col=tok.col)

    def _can_follow_cast_expr(self):
        tok = self.current()
        if tok.type in _POST_CAST_FOLLOW_TOKS:
            return True
        if tok.type == "LBRACE" and self._disallow_struct_literal:
            return True
        if tok.type == "IDENT" and tok.value in _CONTEXTUAL_STOP_WORDS:
            return True
        return False

    def _save_spec_state(self):
        return (
            self.pos,
            self._disallow_struct_literal,
            self._in_match_guard,
            self._paper_depth,
            self._stop_on_maka,
            self._pending_gt,
            self._generic_depth,
            self._spec_frames,
            self._in_struct_init_value,
        )

    def _restore_spec_state(self, state):
        (
            self.pos,
            self._disallow_struct_literal,
            self._in_match_guard,
            self._paper_depth,
            self._stop_on_maka,
            self._pending_gt,
            self._generic_depth,
            self._spec_frames,
            self._in_struct_init_value,
        ) = state

    def _has_enough_ternary_colons(self, start_pos, needed, in_match=False):
        """Pra-pindai linier cepat: cek apakah cukup token ':' tersedia pada kedalaman 0."""
        if needed <= 0:
            return True
        n = len(self.tokens)
        depth = 0
        colons = 0
        seen_match = in_match
        prev_tt = None
        prev_val = None
        i = start_pos
        while i < n:
            tok = self.tokens[i]
            tt = tok.type
            if tt in ("LPAREN", "LBRACK", "LBRACE"):
                depth += 1
            elif tt in ("RPAREN", "RBRACK", "RBRACE"):
                if depth == 0:
                    break
                depth -= 1
            elif depth == 0:
                if tt == "COLON":
                    colons += 1
                    if colons >= needed:
                        return True
                elif tt == "MATCH" and prev_tt not in ("DOT", "COLONCOLON"):
                    seen_match = True
                elif tt == "EOF":
                    break
                elif tt == "SEMI" and not seen_match:
                    break
                elif tt == "CONST":
                    if not (
                        prev_tt in ("STAR", "POWER", "AMP", "DOT", "COLONCOLON")
                        or (prev_tt == "IDENT" and prev_val == "volatil")
                    ):
                        break
                elif tt == "NEWLINE" and not seen_match:
                    j = i + 1
                    while j < n and self.tokens[j].type == "NEWLINE":
                        j += 1
                    nxt = self.tokens[j].type if j < n else "EOF"
                    if (
                        prev_tt is not None
                        and prev_tt not in _TERNARY_LINE_CONT_TOKS
                        and nxt not in ("COLON", "QUESTION")
                    ):
                        break
                    i = j - 1
                elif prev_tt not in ("DOT", "COLONCOLON") and (
                    tt in _TERNARY_PRESCAN_STOP_TOKS
                    or (tt == "IF" and not seen_match)
                ):
                    break
            if tt != "NEWLINE":
                prev_tt = tt
                prev_val = tok.value
            i += 1
        return colons >= needed

    def _unwind_spec_frames(self, frames):
        """Lepas seluruh bingkai pengapit (ternary/cocokkan luar) dari dalam ke luar."""
        for idx in range(len(frames) - 1, -1, -1):
            frame = frames[idx]
            outer = frames[:idx]
            if frame == "ternary":
                self.skip_newlines()
                if not self.check("COLON"):
                    return False
                self.advance()
                self.skip_newlines()
                self._spec_frames = outer
                self.parse_ternary()
            elif isinstance(frame, tuple) and frame[0] == "match":
                self._spec_frames = ()
                self._parse_match_body(self.current())
                self._disallow_struct_literal = frame[1]
                if outer:
                    self._consume_expr_tail_after_primary(outer)
        return True

    def _colon_starts_fn_return_type(self):
        """Di dalam cabang `then` ternary, cek apakah ':' setelah `tugas(...)` adalah tipe kembali."""
        saved_frames = self._spec_frames
        if not saved_frames or saved_frames[-1] != "ternary":
            return True
        saved = self._save_spec_state()
        try:
            outer = saved_frames[:-1]
            self.advance()  # ':' sebagai pemisah ternary
            self.skip_newlines()
            self._spec_frames = outer
            self._generic_depth = 0
            self._pending_gt = 0
            spec_else = self.parse_ternary()
            if outer and not self._unwind_spec_frames(outer):
                return True
            tok = self.current()
            if tok.type == "COLON":
                return True
            if (
                tok.type not in _TERNARY_EXPR_END_TOKS
                and not (tok.type == "IDENT" and tok.value in _CONTEXTUAL_STOP_WORDS)
                and not (tok.type == "IDENT" and tok.value in ("pola", "lainnya"))
            ):
                return True
            if (
                not outer
                and tok.type == "COMMA"
                and isinstance(spec_else, ast.Binary)
                and spec_else.op == "<"
            ):
                self._restore_spec_state(saved)
                try:
                    self.advance()  # ':' sebagai tipe kembali
                    self.skip_newlines()
                    self._generic_depth = 0
                    self._pending_gt = 0
                    ret_t = self._parse_type_expr(in_expr=True)
                    inner_t = ret_t
                    while isinstance(inner_t, (ast.TypeOptional, ast.TypePointer)):
                        inner_t = inner_t.inner
                    if (
                        isinstance(inner_t, ast.TypeNamed)
                        and inner_t.type_args
                        and self._pending_gt == 0
                    ):
                        self._consume_expr_tail_after_primary(saved_frames)
                        return self._unwind_spec_frames(saved_frames)
                except MohedeError:
                    return False
                return False
            self.skip_newlines()
            if self.check("COLON"):
                return True
            return False
        except MohedeError:
            return True
        finally:
            self._restore_spec_state(saved)

    def _consume_expr_tail_after_primary(self, outer_frames):
        """Konsumsi lanjutan postfix/cast/biner/ternary setelah ekspresi primer (mis. cocokkan)."""
        self._spec_frames = outer_frames
        self._parse_postfix_tail(ast.Literal(None, 0, 0))
        while self.match("AS"):
            self.skip_newlines()
            self._parse_type_expr(in_expr=True)
        binary_toks = (
            "POWER", "STAR", "SLASH", "PERCENT", "WRAP_STAR",
            "PLUS", "MINUS", "WRAP_PLUS", "WRAP_MINUS",
            "SHL", "SHR", "AMP", "CARET", "PIPE",
            "LT", "LE", "GT", "GE", "IN", "EQ", "NE",
            "AND", "OR", "COALESCE",
        )
        tok = self.current()
        if tok.type in binary_toks or self._is_ident("jikaKosong"):
            self.advance()
            self.skip_newlines()
            self.parse_ternary()
            return
        if self._is_ident("sama") and self._is_ident("dengan", offset=1):
            self.advance()
            self.advance()
            self.skip_newlines()
            self.parse_ternary()
            return
        if (self._is_ident("tidak") or tok.type == "NOT") \
                and self._is_ident("sama", offset=1) \
                and self._is_ident("dengan", offset=2):
            self.advance()
            self.advance()
            self.advance()
            self.skip_newlines()
            self.parse_ternary()
            return
        wop, _wtok = self._match_word_comparison()
        if wop is not None:
            self.skip_newlines()
            self.parse_ternary()
            return
        if self.match("QUESTION"):
            self.skip_newlines()
            self._spec_frames = outer_frames + ("ternary",)
            self.parse_ternary()
            self._spec_frames = outer_frames
            self.skip_newlines()
            self.expect("COLON", "Diharapkan ':' pada ekspresi ternary")
            self.skip_newlines()
            self.parse_ternary()

    def _question_starts_ternary(self):
        """Periksa secara eksak apakah '?' saat ini memulai ekspresi ternary `? then : else`."""
        if not self.check("QUESTION"):
            return False
        cache_key = (
            self.pos,
            self._disallow_struct_literal,
            self._in_match_guard,
            self._stop_on_maka,
            self._spec_frames,
            self._in_struct_init_value,
            self._paper_depth > 0,
        )
        cached = self._ternary_q_cache.get(cache_key)
        if cached is not None:
            return cached
        saved = self._save_spec_state()
        saved_frames = self._spec_frames
        result = False
        try:
            self.advance()  # lewati '?'
            in_match = any(isinstance(f, tuple) and f[0] == "match" for f in saved_frames)
            if self.check("NEWLINE"):
                # Di dalam nilai bidang struktur/varian dipisah baris baru,
                # baris baru tepat setelah `sebagai T?` mengakhiri tipe opsional.
                if self._in_struct_init_value:
                    return False
                self.skip_newlines()
                if in_match and self._is_ident("pola", "lainnya", "selesai", "akhir"):
                    return False
            # Jika '?' lain langsung menyusul (mis. `x sebagai u64? ? 1 : 2`),
            # maka '?' saat ini adalah TypeOptional dan '?' berikutnya adalah ternary.
            if self.check("QUESTION"):
                return False
            required_colons = 1 + sum(1 for f in saved_frames if f == "ternary")
            if not self._has_enough_ternary_colons(self.pos, required_colons, in_match=in_match):
                return False
            self._spec_frames = saved_frames + ("ternary",)
            self.parse_ternary()
            self._spec_frames = saved_frames
            self.skip_newlines()
            if not self.check("COLON"):
                return False
            self.advance()  # lewati ':'
            self.skip_newlines()
            self.parse_ternary()
            if not self._unwind_spec_frames(saved_frames):
                return False
            result = True
            return True
        except MohedeError:
            return False
        finally:
            self._restore_spec_state(saved)
            self._ternary_q_cache[cache_key] = result

    def _parse_type_expr(self, in_expr=False):
        t = self._parse_base_type(in_expr=in_expr)
        while self._pending_gt == 0 and self.check("QUESTION"):
            if in_expr and self._question_starts_ternary():
                break
            q_tok = self.advance()
            t = ast.TypeOptional(inner=t, line=q_tok.line, col=q_tok.col)
        return t

    def _parse_optional_type_expr(self, allow_thin_arrow=False):
        if self.match("COLON") or (allow_thin_arrow and self.match("THIN_ARROW")):
            self.skip_newlines()
            return self._parse_type_expr()
        return None

    def _parse_optional_type(self):
        te = self._parse_optional_type_expr()
        return ast.type_expr_to_str(te) if te is not None else None

    # ------------------------------------------------- v3.0.0 atribut & sistem
    def _parse_attribute(self):
        at_tok = self.expect("AT", "Diharapkan '@'")
        cur = self.current()
        if cur.type == "IDENT" or cur.type in _KEYWORD_TOKEN_TYPES:
            name_tok = self.advance()
        else:
            raise self._error(
                f"Diharapkan nama atribut setelah '@'; ditemukan {cur.describe()}", cur)
        args = []
        if self.match("LPAREN"):
            self.skip_newlines()
            if not self.check("RPAREN"):
                while True:
                    self.skip_newlines()
                    args.append(self._parse_expr_allow_struct_literal())
                    self.skip_newlines()
                    if not self.match("COMMA"):
                        break
                    self.skip_newlines()
                    if self.check("RPAREN"):
                        break
            self.skip_newlines()
            self.expect("RPAREN", f"Diharapkan ')' untuk menutup argumen '@{name_tok.value}'")
        return ast.Attribute(name=str(name_tok.value), args=args,
                             line=at_tok.line, col=at_tok.col)

    def parse_annotated_decl(self):
        attrs = []
        while self.check("AT"):
            attrs.append(self._parse_attribute())
            self.skip_newlines()
        cur = self.current()
        t = cur.type
        if t == "IDENT" and cur.value == "struktur":
            return self.parse_struct_decl(attrs=attrs)
        if t == "IDENT" and cur.value == "gabungan":
            return self.parse_union_decl(attrs=attrs)
        if t == "IDENT" and cur.value == "enum":
            return self.parse_enum_decl(attrs=attrs)
        if t == "IDENT" and cur.value == "statis":
            return self.parse_static_decl(attrs=attrs)
        if t == "IDENT" and cur.value == "eksternal":
            return self.parse_extern_decl(attrs=attrs)
        if t == "IDENT" and cur.value == "ekspor":
            self.advance()
            is_async = bool(self.match("ASYNC"))
            if not self.check("FN"):
                raise self._error(
                    "Diharapkan 'tugas' setelah 'ekspor'", self.current())
            return self.parse_fn_decl(is_async=is_async, attrs=attrs, is_export=True)
        if t == "FN":
            return self.parse_fn_decl(attrs=attrs)
        if t == "ASYNC" and self.peek().type == "FN":
            self.advance()
            return self.parse_fn_decl(is_async=True, attrs=attrs)
        if t == "IZIN":
            caps, izin_tok = self._parse_izin_caps()
            is_async = bool(self.match("ASYNC"))
            if not self.check("FN"):
                raise self._error(
                    "Diharapkan 'tugas' setelah izin(...) dengan atribut", izin_tok)
            return self.parse_fn_decl(izin=caps, is_async=is_async, attrs=attrs)
        if t in ("LET", "CONST", "REAKTIF", "KEKAL"):
            return self.parse_let_decl(attrs=attrs)
        raise self._error(
            f"Atribut '@{attrs[-1].name}' hanya berlaku pada struktur, gabungan, "
            f"enum, statis, eksternal, tugas, atau buat/tetap; ditemukan {cur.describe()}",
            cur)

    def _parse_struct_fields(self, label="struktur"):
        open_tok = self.expect("LBRACE", f"Diharapkan '{{' untuk memulai isi {label}")
        fields = []
        while self.match("NEWLINE", "SEMI", "COMMA"):
            pass
        while not self.check("RBRACE") and not self.at_end():
            ftok = self.current()
            if ftok.type == "IDENT" or ftok.type in _KEYWORD_TOKEN_TYPES:
                self.advance()
            else:
                raise self._error(
                    f"Diharapkan nama bidang di dalam {label}; ditemukan {ftok.describe()}",
                    ftok)
            self.expect("COLON", f"Diharapkan ':' setelah nama bidang '{ftok.value}'")
            self.skip_newlines()
            type_expr = self._parse_type_expr()
            bit_width = None
            if self.match("COLON"):
                self.skip_newlines()
                if self.check("NUMBER") and type(self.current().value) is int \
                        and self.peek().type in ("COMMA", "SEMI", "NEWLINE", "RBRACE", "ASSIGN", "EOF"):
                    nt = self.advance()
                    self._validate_non_negated_int_token(nt)
                    bit_width = nt.value
                else:
                    bit_width = self._parse_expr_allow_struct_literal(in_struct_init_value=True)
            default_value = None
            if self.match("ASSIGN"):
                self.skip_newlines()
                default_value = self._parse_expr_allow_struct_literal(in_struct_init_value=True)
            fields.append(ast.StructField(
                name=str(ftok.value), type_expr=type_expr,
                bit_width=bit_width, default_value=default_value,
                line=ftok.line, col=ftok.col))
            if self.check("RBRACE"):
                break
            if not self.match("NEWLINE", "SEMI", "COMMA"):
                raise self._error(
                    f"Diharapkan ',', ';', baris baru, atau '}}' setelah bidang '{ftok.value}'; "
                    f"ditemukan {self.current().describe()}", self.current())
            while self.match("NEWLINE", "SEMI", "COMMA"):
                pass
        self.expect(
            "RBRACE",
            f"Diharapkan '}}' untuk menutup {label} yang dibuka di baris {open_tok.line}")
        return fields

    def parse_struct_decl(self, attrs=None):
        tok = self.advance()  # struktur
        name_tok = self.expect("IDENT", "Diharapkan nama struktur setelah 'struktur'")
        type_params = self._parse_optional_type_params()
        self.skip_newlines()
        fields = self._parse_struct_fields(f"struktur {name_tok.value}")
        return ast.StructDecl(
            name=name_tok.value, type_params=type_params, fields=fields,
            attrs=list(attrs) if attrs else [], line=tok.line, col=tok.col)

    def parse_union_decl(self, attrs=None):
        tok = self.advance()  # gabungan
        name_tok = self.expect("IDENT", "Diharapkan nama gabungan setelah 'gabungan'")
        self.skip_newlines()
        fields = self._parse_struct_fields(f"gabungan {name_tok.value}")
        return ast.UnionDecl(
            name=name_tok.value, fields=fields,
            attrs=list(attrs) if attrs else [], line=tok.line, col=tok.col)

    def parse_enum_decl(self, attrs=None):
        tok = self.advance()  # enum
        name_tok = self.expect("IDENT", "Diharapkan nama enum setelah 'enum'")
        type_params = self._parse_optional_type_params()
        self.skip_newlines()
        open_tok = self.expect("LBRACE", f"Diharapkan '{{' untuk memulai enum {name_tok.value}")
        variants = []
        while self.match("NEWLINE", "SEMI", "COMMA"):
            pass
        while not self.check("RBRACE") and not self.at_end():
            vtok = self.current()
            if vtok.type == "IDENT" or vtok.type in _KEYWORD_TOKEN_TYPES:
                self.advance()
            else:
                raise self._error(
                    f"Diharapkan nama varian enum; ditemukan {vtok.describe()}", vtok)
            discriminant = None
            tuple_types = []
            struct_fields = []
            if self.match("LPAREN"):
                self.skip_newlines()
                if not self.check("RPAREN"):
                    while True:
                        self.skip_newlines()
                        tuple_types.append(self._parse_type_expr())
                        self.skip_newlines()
                        if not self.match("COMMA"):
                            break
                        self.skip_newlines()
                        if self.check("RPAREN"):
                            break
                self.skip_newlines()
                self.expect("RPAREN", f"Diharapkan ')' pada varian '{vtok.value}'")
            elif self.check("LBRACE"):
                struct_fields = self._parse_struct_fields(f"varian {vtok.value}")
            elif self.match("ASSIGN"):
                self.skip_newlines()
                discriminant = self._parse_expr_allow_struct_literal()
            variants.append(ast.EnumVariant(
                name=str(vtok.value), discriminant=discriminant,
                tuple_types=tuple_types, struct_fields=struct_fields,
                line=vtok.line, col=vtok.col))
            if self.check("RBRACE"):
                break
            if not self.match("NEWLINE", "SEMI", "COMMA"):
                raise self._error(
                    f"Diharapkan ',', ';', baris baru, atau '}}' setelah varian '{vtok.value}'; "
                    f"ditemukan {self.current().describe()}", self.current())
            while self.match("NEWLINE", "SEMI", "COMMA"):
                pass
        self.expect(
            "RBRACE",
            f"Diharapkan '}}' untuk menutup enum yang dibuka di baris {open_tok.line}")
        return ast.EnumDecl(
            name=name_tok.value, type_params=type_params, variants=variants,
            attrs=list(attrs) if attrs else [], line=tok.line, col=tok.col)

    def parse_extern_decl(self, attrs=None):
        tok = self.advance()  # eksternal
        abi = "C"
        if self.check("STRING", "RAW_STRING"):
            abi_tok = self.advance()
            abi = abi_tok.value if abi_tok.type == "RAW_STRING" else unescape_string(abi_tok.value)
        self.skip_newlines()
        open_tok = self.expect("LBRACE", "Diharapkan '{' untuk memulai blok 'eksternal'")
        decls = []
        self.skip_separators()
        while not self.check("RBRACE") and not self.at_end():
            fn_attrs = []
            while self.check("AT"):
                fn_attrs.append(self._parse_attribute())
                self.skip_newlines()
            fn_tok = self.expect("FN", "Diharapkan deklarasi 'tugas' di dalam blok 'eksternal'")
            name_tok = self.expect("IDENT", "Diharapkan nama fungsi eksternal")
            self.expect("LPAREN", "Diharapkan '(' setelah nama fungsi eksternal")
            params = []
            param_types = {}
            is_variadic = False
            self.skip_newlines()
            if not self.check("RPAREN"):
                while True:
                    self.skip_newlines()
                    if self.match("SPREAD"):
                        is_variadic = True
                        self.skip_newlines()
                        break
                    p_tok = self.expect("IDENT", "Diharapkan nama parameter fungsi eksternal")
                    self.expect("COLON", f"Diharapkan ':' dan tipe untuk parameter '{p_tok.value}'")
                    self.skip_newlines()
                    ptype = self._parse_type_expr()
                    params.append((p_tok.value, None))
                    param_types[p_tok.value] = ptype
                    self.skip_newlines()
                    if not self.match("COMMA"):
                        break
                    self.skip_newlines()
                    if self.check("RPAREN"):
                        break
            self.skip_newlines()
            self.expect("RPAREN", "Diharapkan ')' setelah parameter fungsi eksternal")
            ret_type = self._parse_optional_type_expr(allow_thin_arrow=True)
            decls.append(ast.ExternFnSig(
                name=name_tok.value, params=params, param_types=param_types,
                return_type=ret_type, is_variadic=is_variadic,
                attrs=fn_attrs, line=fn_tok.line, col=fn_tok.col))
            while self.match("SEMI", "NEWLINE", "COMMA"):
                pass
        self.expect(
            "RBRACE",
            f"Diharapkan '}}' untuk menutup blok eksternal di baris {open_tok.line}")
        return ast.ExternDecl(
            abi=abi, decls=decls,
            attrs=list(attrs) if attrs else [], line=tok.line, col=tok.col)

    def parse_static_decl(self, attrs=None):
        tok = self.advance()  # statis
        is_const = bool(self.match("CONST"))
        name_tok = self.expect("IDENT", "Diharapkan nama variabel statis")
        type_expr = self._parse_optional_type_expr()
        value = None
        if self.match("ASSIGN"):
            self.skip_newlines()
            value = self.parse_expression()
        return ast.StaticDecl(
            name=name_tok.value, type_expr=type_expr, value=value,
            is_const=is_const, attrs=list(attrs) if attrs else [],
            line=tok.line, col=tok.col)

    def parse_unsafe_block(self):
        tok = self.advance()  # bahaya
        self.skip_newlines()
        body = self.parse_block()
        return ast.UnsafeBlock(body=body, line=tok.line, col=tok.col)

    def parse_defer_stmt(self):
        tok = self.advance()  # tunda
        if self.check("LBRACE") or (self.check("NEWLINE") and self.peek().type == "LBRACE"):
            self.skip_newlines()
            body = self.parse_block()
            return ast.DeferStmt(body=body, is_block=True, line=tok.line, col=tok.col)
        stmt = self.parse_statement()
        return ast.DeferStmt(body=stmt, is_block=False, line=tok.line, col=tok.col)

    def _parse_asm_operands(self, clause_name):
        self.expect("LPAREN", f"Diharapkan '(' setelah '{clause_name}' pada rakitan")
        ops = []
        self.skip_newlines()
        if not self.check("RPAREN"):
            while True:
                self.skip_newlines()
                ctok = self.current()
                if ctok.type not in ("STRING", "RAW_STRING"):
                    raise self._error(
                        f"Diharapkan string kendala register pada '{clause_name}'; "
                        f"ditemukan {ctok.describe()}", ctok)
                self.advance()
                constraint = ctok.value if ctok.type == "RAW_STRING" else unescape_string(ctok.value)
                self.expect("LPAREN", f"Diharapkan '(' untuk ekspresi operan '{clause_name}'")
                self.skip_newlines()
                expr = self._parse_expr_allow_struct_literal()
                self.skip_newlines()
                self.expect("RPAREN", f"Diharapkan ')' untuk menutup operan '{clause_name}'")
                ops.append(ast.AsmOperand(constraint=constraint, expr=expr,
                                          line=ctok.line, col=ctok.col))
                self.skip_newlines()
                if not self.match("COMMA"):
                    break
                self.skip_newlines()
                if self.check("RPAREN"):
                    break
        self.skip_newlines()
        self.expect("RPAREN", f"Diharapkan ')' untuk menutup '{clause_name}'")
        return ops

    def parse_inline_asm(self):
        tok = self.advance()  # rakitan
        self.skip_newlines()
        open_tok = self.expect("LBRACE", "Diharapkan '{' setelah 'rakitan'")
        self.skip_separators()
        tpl_parts = []
        while self.check("STRING", "RAW_STRING"):
            st = self.advance()
            tpl_parts.append(st.value if st.type == "RAW_STRING" else unescape_string(st.value))
            if self.check("NEWLINE"):
                self.skip_newlines()
            else:
                break
        if not tpl_parts:
            raise self._error(
                "Diharapkan string instruksi assembly di dalam blok 'rakitan'",
                self.current())
        template = "\n".join(tpl_parts)
        outputs = []
        inputs = []
        clobbers = []
        is_volatile = True
        self.skip_separators()
        while not self.check("RBRACE") and not self.at_end():
            cur = self.current()
            if cur.type == "IDENT" and cur.value == "keluaran":
                self.advance()
                outputs.extend(self._parse_asm_operands("keluaran"))
            elif cur.type == "IDENT" and cur.value == "masukan":
                self.advance()
                inputs.extend(self._parse_asm_operands("masukan"))
            elif cur.type == "IDENT" and cur.value == "rusak":
                self.advance()
                self.expect("LPAREN", "Diharapkan '(' setelah 'rusak' pada rakitan")
                self.skip_newlines()
                if not self.check("RPAREN"):
                    while True:
                        self.skip_newlines()
                        ctok = self.current()
                        if ctok.type not in ("STRING", "RAW_STRING"):
                            raise self._error(
                                f"Diharapkan string clobber pada 'rusak'; "
                                f"ditemukan {ctok.describe()}", ctok)
                        self.advance()
                        clobbers.append(
                            ctok.value if ctok.type == "RAW_STRING"
                            else unescape_string(ctok.value))
                        self.skip_newlines()
                        if not self.match("COMMA"):
                            break
                        self.skip_newlines()
                        if self.check("RPAREN"):
                            break
                self.skip_newlines()
                self.expect("RPAREN", "Diharapkan ')' setelah daftar 'rusak'")
            elif cur.type == "IDENT" and cur.value == "volatil":
                self.advance()
                is_volatile = True
            elif cur.type == "IDENT" and cur.value in ("tanpa_volatil", "murni"):
                self.advance()
                is_volatile = False
            else:
                raise self._error(
                    f"Klausa rakitan tidak dikenal: {cur.describe()} "
                    "(gunakan 'keluaran', 'masukan', atau 'rusak')", cur)
            self.skip_separators()
        self.expect(
            "RBRACE",
            f"Diharapkan '}}' untuk menutup blok 'rakitan' di baris {open_tok.line}")
        return ast.InlineAsmStmt(
            template=template, outputs=outputs, inputs=inputs,
            clobbers=clobbers, is_volatile=is_volatile,
            line=tok.line, col=tok.col)

    def parse_compile_assert(self):
        tok = self.advance()  # pastikan_kompilasi
        self.expect("LPAREN", "Diharapkan '(' setelah 'pastikan_kompilasi'")
        self.skip_newlines()
        condition = self._parse_expr_allow_struct_literal()
        self.skip_newlines()
        message = None
        if self.match("COMMA"):
            self.skip_newlines()
            if not self.check("RPAREN"):
                mtok = self.current()
                if mtok.type not in ("STRING", "RAW_STRING"):
                    raise self._error(
                        f"Pesan 'pastikan_kompilasi' harus berupa string; "
                        f"ditemukan {mtok.describe()}", mtok)
                self.advance()
                message = mtok.value if mtok.type == "RAW_STRING" else unescape_string(mtok.value)
        self.skip_newlines()
        self.expect("RPAREN", "Diharapkan ')' untuk menutup 'pastikan_kompilasi'")
        return ast.CompileAssertStmt(
            condition=condition, message=message, line=tok.line, col=tok.col)

    def _parse_params_typed_rich(self):
        self.expect("LPAREN", "Diharapkan '(' sebelum daftar parameter")
        params = []
        param_types = {}
        param_type_exprs = {}
        self.skip_newlines()
        if not self.check("RPAREN"):
            while True:
                self.skip_newlines()
                name_tok = self.expect(
                    "IDENT", "Diharapkan nama parameter")
                ptype_expr = self._parse_optional_type_expr()
                if ptype_expr is not None:
                    param_type_exprs[name_tok.value] = ptype_expr
                    param_types[name_tok.value] = ast.type_expr_to_str(ptype_expr)
                default = None
                if self.match("ASSIGN"):
                    self.skip_newlines()
                    default = self._parse_expr_allow_struct_literal()
                params.append((name_tok.value, default))
                self.skip_newlines()
                if not self.match("COMMA"):
                    break
                self.skip_newlines()
                if self.check("RPAREN"):
                    break
        self.skip_newlines()
        self.expect("RPAREN", "Diharapkan ')' setelah daftar parameter")
        return params, param_types, param_type_exprs

    def parse_params_typed(self):
        params, param_types, _exprs = self._parse_params_typed_rich()
        return params, param_types

    def parse_params(self):
        params, _param_types = self.parse_params_typed()
        return params

    def parse_fn_decl(self, izin=None, is_async=False, attrs=None, is_export=False):
        tok = self.advance()  # FN
        name_tok = self.expect("IDENT", "Diharapkan nama tugas setelah 'tugas'")
        type_params, type_bounds = self._parse_optional_type_params_with_bounds()
        if self.check("LPAREN"):
            params, param_types, param_type_exprs = self._parse_params_typed_rich()
        else:
            params, param_types, param_type_exprs = [], {}, {}
        save_after_head = self.pos
        self.skip_newlines()
        return_type_expr = self._parse_optional_type_expr(allow_thin_arrow=True)
        return_type = (
            ast.type_expr_to_str(return_type_expr)
            if return_type_expr is not None else None
        )
        syarat, jamin = self._parse_contracts()
        if self.match("ARROW"):
            body, is_block = self.parse_lambda_body(tok)
            if not is_block:
                body = ast.Block(
                    [ast.ReturnStmt(body, body.line, body.col)],
                    body.line, body.col)
        elif self.check("LBRACE"):
            body = self.parse_block()
        else:
            if return_type_expr is None and syarat is None and jamin is None:
                self.pos = save_after_head
            body = self._parse_paper_block(tok, f"tugas {name_tok.value}")
        attrs_list = list(attrs) if attrs else []
        effective_export = is_export or any(a.name == "ekspor" for a in attrs_list)
        return ast.FnDecl(name=name_tok.value, params=params, body=body,
                          syarat=syarat, jamin=jamin, izin=izin,
                          is_async=is_async, param_types=param_types,
                          return_type=return_type,
                          line=tok.line, col=tok.col,
                          attrs=attrs_list, type_params=type_params,
                          type_bounds=type_bounds,
                          is_export=effective_export,
                          param_type_exprs=param_type_exprs,
                          return_type_expr=return_type_expr)

    def parse_view_decl(self):
        tok = self.advance()  # VIEW (tampilan)
        name_tok = self.expect("IDENT", "Diharapkan nama komponen setelah 'tampilan'")
        params = self.parse_params()
        self.skip_newlines()
        body = self.parse_block()
        return ast.ViewDecl(name_tok.value, params, body, tok.line, tok.col)

    def parse_component_or_module(self):
        tok = self.advance()
        kind = "komponen" if tok.type == "COMPONENT" else "modul"
        name_tok = self.expect(
            "IDENT", f"Diharapkan nama {kind} setelah '{tok.value}'")
        self.skip_newlines()
        body = self.parse_block()
        cls = ast.ComponentDecl if tok.type == "COMPONENT" else ast.ModuleDecl
        return cls(name_tok.value, body, tok.line, tok.col)

    def parse_class(self):
        tok = self.advance()  # kontekstual 'kelas' / 'class'
        name_tok = self.expect("IDENT", "Diharapkan nama kelas setelah 'kelas'")
        type_params, type_bounds = self._parse_optional_type_params_with_bounds()
        parent = None
        if self.check("IDENT") and self.current().value in ("warisi", "extends"):
            self.advance()
            parent_tok = self.expect("IDENT", "Diharapkan nama kelas induk setelah 'warisi'")
            parts = [parent_tok.value]
            while self.match("DOT"):
                seg = self.expect("IDENT", "Diharapkan nama kelas induk setelah '.'")
                parts.append(seg.value)
            parent = ".".join(parts)
        save_cls = self.pos
        self.skip_newlines()
        is_paper_cls = not self.check("LBRACE")
        if is_paper_cls:
            self.pos = save_cls
            open_tok = tok
        else:
            open_tok = self.expect("LBRACE", "Diharapkan '{' untuk memulai isi kelas")
        fields = []
        methods = []
        self.skip_separators()
        while not self.at_end():
            if not is_paper_cls and self.check("RBRACE"):
                break
            if is_paper_cls and self._is_paper_closer(("selesai", "akhir")):
                break
            cur = self.current()
            if cur.type == "FN" and self.peek().type == "IDENT":
                methods.append(self.parse_fn_decl())
            elif cur.type == "ASYNC" and self.peek().type == "FN" \
                    and self.peek(2).type == "IDENT":
                self.advance()
                methods.append(self.parse_fn_decl(is_async=True))
            elif cur.type == "IZIN":
                caps, izin_tok = self._parse_izin_caps()
                is_async = bool(self.match("ASYNC"))
                if not (self.check("FN") and self.peek().type == "IDENT"):
                    raise self._error(
                        "Diharapkan metode 'tugas <nama>' setelah izin(...) di dalam kelas",
                        izin_tok)
                methods.append(self.parse_fn_decl(izin=caps, is_async=is_async))
            elif cur.type in ("LET", "CONST", "REAKTIF", "KEKAL"):
                fields.append(self.parse_let_decl())
            elif cur.type == "IDENT" and self._is_ident("adalah", "itu", offset=1):
                fields.append(self.parse_paper_adalah())
            else:
                raise self._error(
                    f"Di dalam kelas hanya boleh deklarasi 'buat'/'tetap' atau 'tugas'; ditemukan {cur.describe()}",
                    cur,
                )
            self.skip_separators()
        if is_paper_cls:
            if self._is_ident("selesai", "akhir"):
                self.advance()
            else:
                raise self._error(
                    f"Kelas '{name_tok.value}' di baris {tok.line} belum ditutup — tambahkan kata 'selesai'",
                    self.current())
        else:
            self.expect("RBRACE", f"Diharapkan '}}' untuk menutup kelas yang dibuka di baris {open_tok.line}")
        return ast.ClassDecl(name_tok.value, parent, fields, methods, tok.line, tok.col,
                             type_params=type_params, type_bounds=type_bounds)

    def parse_trait(self):
        tok = self.advance()  # kontekstual 'sifat' / 'antarmuka' / 'trait' / 'interface'
        name_tok = self.expect("IDENT", "Diharapkan nama sifat setelah 'sifat'")
        type_params, type_bounds = self._parse_optional_type_params_with_bounds()
        save_tr = self.pos
        self.skip_newlines()
        is_paper = not self.check("LBRACE")
        if is_paper:
            self.pos = save_tr
            open_tok = tok
        else:
            open_tok = self.expect("LBRACE", "Diharapkan '{' untuk memulai isi sifat")
        methods = []
        self.skip_separators()
        while not self.at_end():
            if not is_paper and self.check("RBRACE"):
                break
            if is_paper and self._is_paper_closer(("selesai", "akhir")):
                break
            is_async = bool(self.match("ASYNC"))
            if not (self.check("FN") and self.peek().type == "IDENT"):
                raise self._error(
                    f"Di dalam sifat hanya boleh deklarasi 'tugas <nama>(...)'; ditemukan {self.current().describe()}",
                    self.current())
            mtok = self.advance()
            mname = self.expect("IDENT", "Diharapkan nama metode sifat")
            if self.check("LPAREN"):
                params, param_types, _ = self._parse_params_typed_rich()
            else:
                params, param_types = [], {}
            ret_expr = self._parse_optional_type_expr(allow_thin_arrow=True)
            ret_type = ast.type_expr_to_str(ret_expr) if ret_expr is not None else None
            default_body = None
            if self.match("ARROW"):
                body, is_block = self.parse_lambda_body(mtok)
                if not is_block:
                    body = ast.Block([ast.ReturnStmt(body, body.line, body.col)], body.line, body.col)
                default_body = body
            elif self.check("LBRACE"):
                default_body = self.parse_block()
            methods.append(ast.TraitMethodSig(
                name=mname.value, params=params, param_types=param_types,
                return_type=ret_type, default_body=default_body,
                is_async=is_async, line=mtok.line, col=mtok.col))
            self.skip_separators()
        if is_paper:
            if self._is_ident("selesai", "akhir"):
                self.advance()
            else:
                raise self._error(
                    f"Sifat '{name_tok.value}' di baris {tok.line} belum ditutup — tambahkan kata 'selesai'",
                    self.current())
        else:
            self.expect("RBRACE", f"Diharapkan '}}' untuk menutup sifat yang dibuka di baris {open_tok.line}")
        return ast.TraitDecl(
            name=name_tok.value, type_params=type_params, type_bounds=type_bounds,
            methods=methods, line=tok.line, col=tok.col)

    def parse_impl(self):
        tok = self.advance()  # kontekstual 'terapkan' / 'implementasi' / 'impl'
        type_params, type_bounds = self._parse_optional_type_params_with_bounds()
        first_tok = self.expect("IDENT", "Diharapkan nama sifat atau kelas setelah 'terapkan'")
        # Lewati argumen tipe opsional pada nama pertama, mis. `Sifat<T>`
        if self.check("LT"):
            self._parse_generic_type_args()
        trait_name = None
        target_name = first_tok.value
        if self.check("FOR") or (self.check("IDENT") and self.current().value in ("untuk", "for")):
            self.advance()
            trait_name = first_tok.value
            target_tok = self.expect("IDENT", "Diharapkan nama kelas/struktur target setelah 'untuk'")
            target_name = target_tok.value
            if self.check("LT"):
                self._parse_generic_type_args()
        save_im = self.pos
        self.skip_newlines()
        is_paper = not self.check("LBRACE")
        if is_paper:
            self.pos = save_im
            open_tok = tok
        else:
            open_tok = self.expect("LBRACE", "Diharapkan '{' untuk memulai isi 'terapkan'")
        methods = []
        self.skip_separators()
        while not self.at_end():
            if not is_paper and self.check("RBRACE"):
                break
            if is_paper and self._is_paper_closer(("selesai", "akhir")):
                break
            cur = self.current()
            if cur.type == "FN" and self.peek().type == "IDENT":
                methods.append(self.parse_fn_decl())
            elif cur.type == "ASYNC" and self.peek().type == "FN" and self.peek(2).type == "IDENT":
                self.advance()
                methods.append(self.parse_fn_decl(is_async=True))
            else:
                raise self._error(
                    f"Di dalam 'terapkan' hanya boleh deklarasi 'tugas <nama>'; ditemukan {cur.describe()}",
                    cur)
            self.skip_separators()
        if is_paper:
            if self._is_ident("selesai", "akhir"):
                self.advance()
            else:
                raise self._error(
                    f"Blok 'terapkan' di baris {tok.line} belum ditutup — tambahkan kata 'selesai'",
                    self.current())
        else:
            self.expect("RBRACE", f"Diharapkan '}}' untuk menutup 'terapkan' yang dibuka di baris {open_tok.line}")
        return ast.ImplDecl(
            trait_name=trait_name, target_name=target_name,
            type_params=type_params, type_bounds=type_bounds,
            methods=methods, line=tok.line, col=tok.col)

    def parse_import(self):
        tok = self.advance()  # IMPORT
        path_tok = self.expect("STRING",
                               "Diharapkan path string, contoh: "
                               "impor \"lib.mhd\" sebagai Lib")
        raw = path_tok.value
        if "${" in raw:
            raise self._error(
                "Path import tidak boleh memakai interpolasi ${...}",
                path_tok)
        alias = None
        if self.match("AS"):
            alias_tok = self.expect("IDENT", "Diharapkan alias setelah 'as'")
            alias = alias_tok.value
        return ast.ImportStmt(unescape_string(raw), alias,
                              tok.line, tok.col)

    def parse_if(self, paper_chained=False):
        tok = self.advance()  # IF
        self.skip_newlines()
        prev_stop = self._stop_on_maka
        self._stop_on_maka = True
        try:
            condition = self._parse_expr_no_struct_literal()
        finally:
            self._stop_on_maka = prev_stop
        has_maka = False
        if self._is_ident("maka"):
            self.advance()
            has_maka = True

        # Mode klasik `{ ... }`
        save_b = self.pos
        self.skip_newlines()
        if self.check("LBRACE"):
            then_block = self.parse_block()
            else_branch = None
            save = self.pos
            self.skip_newlines()
            if self.match("ELSE"):
                self.skip_newlines()
                if self.check("IF"):
                    else_branch = self.parse_if()
                else:
                    else_branch = self.parse_block()
            else:
                self.pos = save
            return ast.IfStmt(condition, then_block, else_branch,
                              tok.line, tok.col)
        self.pos = save_b

        # Mode 1-baris ramah kertas: `jika hujan maka tulis "Bawa payung" [selainnya tulis "Cerah"]`
        if not paper_chained and has_maka and not self.check("NEWLINE", "SEMI", "EOF"):
            inline_stmt = self.parse_statement()
            then_block = ast.Block([inline_stmt], inline_stmt.line, inline_stmt.col)
            else_branch = None
            if self.match("ELSE"):
                if self.check("IF"):
                    else_branch = self.parse_if(paper_chained=False)
                else:
                    if self._is_ident("maka"):
                        self.advance()
                    els_stmt = self.parse_statement()
                    else_branch = ast.Block([els_stmt], els_stmt.line, els_stmt.col)
            return ast.IfStmt(condition, then_block, else_branch,
                              tok.line, tok.col)

        # Mode multi-baris ramah kertas: `jika ... [maka] ... [selain jika ... | selainnya ...] selesai`
        then_block = self._parse_paper_block(
            tok, "jika", stop_words=("selesai", "akhir", "else"),
            consume_end=False)
        else_branch = None
        if self.match("ELSE"):
            if self.check("IF"):
                else_branch = self.parse_if(paper_chained=True)
            else:
                if self._is_ident("maka"):
                    self.advance()
                else_branch = self._parse_paper_block(
                    tok, "selainnya", stop_words=("selesai", "akhir"),
                    consume_end=True)
        else:
            if self._is_ident("selesai", "akhir") and \
                    self.peek().type in ("NEWLINE", "SEMI", "EOF", "RBRACE"):
                self.advance()
            else:
                lbl = "selain jika" if paper_chained else "jika"
                raise self._error(
                    f"Blok '{lbl}' yang dimulai di baris {tok.line} belum ditutup "
                    f"— tambahkan kata 'selesai' di akhirnya",
                    self.current())
        return ast.IfStmt(condition, then_block, else_branch,
                          tok.line, tok.col)

    def parse_while(self):
        tok = self.advance()
        self.skip_newlines()
        prev_stop = self._stop_on_maka
        self._stop_on_maka = True
        try:
            condition = self._parse_expr_no_struct_literal()
        finally:
            self._stop_on_maka = prev_stop
        has_maka = False
        if self._is_ident("maka", "lakukan"):
            self.advance()
            has_maka = True
        save_b = self.pos
        self.skip_newlines()
        if self.check("LBRACE"):
            body = self.parse_block()
        else:
            self.pos = save_b
            if has_maka and not self.check("NEWLINE", "SEMI", "EOF"):
                stmt = self.parse_statement()
                body = ast.Block([stmt], stmt.line, stmt.col)
            else:
                body = self._parse_paper_block(tok, "selama")
        return ast.WhileStmt(condition, body, tok.line, tok.col)

    def parse_repeat(self):
        tok = self.advance()  # ulangi
        self.skip_newlines()
        count = self.parse_expression()
        self.skip_newlines()
        self.expect("KALI", "Diharapkan 'kali' setelah jumlah ulangan "
                            "(contoh: ulangi 10 kali)")
        save_b = self.pos
        self.skip_newlines()
        if self.check("LBRACE"):
            body = self.parse_block()
        else:
            self.pos = save_b
            if not self.check("NEWLINE", "SEMI", "EOF"):
                stmt = self.parse_statement()
                body = ast.Block([stmt], stmt.line, stmt.col)
            else:
                body = self._parse_paper_block(tok, "ulangi")
        return ast.RepeatStmt(count, body, tok.line, tok.col)

    def parse_try(self):
        tok = self.advance()  # coba
        save_b = self.pos
        self.skip_newlines()
        if self.check("LBRACE"):
            body = self.parse_block()
            self.skip_newlines()
            self.expect("CATCH", "Diharapkan 'tangkap' setelah blok coba")
            self.skip_newlines()
            catch_var = None
            if self.check("IDENT"):
                catch_var = self.advance().value
            self.skip_newlines()
            catch_body = self.parse_block()
            return ast.TryStmt(body, catch_var, catch_body,
                               tok.line, tok.col)
        self.pos = save_b
        body = self._parse_paper_block(
            tok, "coba", stop_words=("catch",), consume_end=False)
        self.expect("CATCH", "Diharapkan 'tangkap' setelah blok 'coba'")
        catch_var = None
        if self.check("IDENT") and not self._is_ident("maka", "selesai", "akhir"):
            catch_var = self.advance().value
        if self._is_ident("maka"):
            self.advance()
        catch_body = self._parse_paper_block(tok, "tangkap")
        return ast.TryStmt(body, catch_var, catch_body, tok.line, tok.col)

    def parse_for(self):
        tok = self.advance()  # FOR
        self.skip_newlines()
        if self.match("SETIAP"):
            self.skip_newlines()
            var_tok = self.expect(
                "IDENT", "Diharapkan nama variabel setelah 'setiap'")
            self.expect("IN", "Diharapkan 'dari' pada untuk-setiap "
                              "(contoh: untuk setiap item dari keranjang)")
            self.skip_newlines()
            iterable = self._parse_expr_no_struct_literal()
            has_maka = False
            if self._is_ident("maka", "lakukan"):
                self.advance()
                has_maka = True
            save_b = self.pos
            self.skip_newlines()
            if self.check("LBRACE"):
                body = self.parse_block()
            else:
                self.pos = save_b
                if has_maka and not self.check("NEWLINE", "SEMI", "EOF"):
                    stmt = self.parse_statement()
                    body = ast.Block([stmt], stmt.line, stmt.col)
                else:
                    body = self._parse_paper_block(tok, "untuk setiap")
            return ast.ForInStmt(var_tok.value, iterable, body,
                                 tok.line, tok.col)
        if self.check("LPAREN"):
            # Coba gaya for-in berkurung: for (x in koleksi) { ... }
            save = self.pos
            self.advance()
            self.skip_newlines()
            if self.check("IDENT") and self.peek().type == "IN":
                var_tok = self.advance()
                self.advance()  # IN
                self.skip_newlines()
                iterable = self.parse_expression()
                self.skip_newlines()
                self.expect("RPAREN", "Diharapkan ')' setelah for-in")
                self.skip_newlines()
                body = self.parse_block()
                return ast.ForInStmt(var_tok.value, iterable, body,
                                     tok.line, tok.col)
            self.pos = save
            # Gaya C: for (init; kondisi; langkah) { ... }
            self.advance()  # (
            self.skip_newlines()
            init = None
            if self.check("SEMI"):
                self.advance()
            elif self.check("LET", "CONST"):
                init = self.parse_let_decl()
                self.expect("SEMI", "Diharapkan ';' setelah init for")
            else:
                init_expr = self.parse_expression()
                init = ast.ExprStmt(init_expr, init_expr.line, init_expr.col)
                self.expect("SEMI", "Diharapkan ';' setelah init for")
            self.skip_newlines()
            condition = None
            if not self.check("SEMI"):
                condition = self.parse_expression()
            self.expect("SEMI", "Diharapkan ';' setelah kondisi for")
            self.skip_newlines()
            step = None
            if not self.check("RPAREN"):
                step = self.parse_expression()
            self.skip_newlines()
            self.expect("RPAREN", "Diharapkan ')' setelah for gaya C")
            self.skip_newlines()
            body = self.parse_block()
            return ast.ForStmt(init, condition, step, body,
                               tok.line, tok.col)
        var_tok = self.expect(
            "IDENT", "Diharapkan nama variabel perulangan (contoh: untuk i dari 1 sampai 5)")
        self.expect("IN", "Diharapkan 'dari' atau 'in' pada perulangan 'untuk' "
                          "(contoh: untuk x dari koleksi)")
        self.skip_newlines()
        first_expr = self._parse_expr_no_struct_literal()
        # Cek apakah ini rentang `untuk i dari 1 sampai 5` atau `untuk i dari 1..5`
        if self.match("DOTDOT") or self._is_ident("sampai", "hingga"):
            if self.previous().type != "DOTDOT":
                self.advance()
            self.skip_newlines()
            end_expr = self._parse_expr_no_struct_literal()
            step_expr = None
            if self._is_ident("langkah", "loncat"):
                self.advance()
                self.skip_newlines()
                step_expr = self._parse_expr_no_struct_literal()
            has_maka = False
            if self._is_ident("maka", "lakukan"):
                self.advance()
                has_maka = True
            save_b = self.pos
            self.skip_newlines()
            if self.check("LBRACE"):
                body = self.parse_block()
            else:
                self.pos = save_b
                if has_maka and not self.check("NEWLINE", "SEMI", "EOF"):
                    stmt = self.parse_statement()
                    body = ast.Block([stmt], stmt.line, stmt.col)
                else:
                    body = self._parse_paper_block(tok, "untuk")
            return ast.ForRangeStmt(var_name=var_tok.value, start=first_expr,
                                    end=end_expr, step=step_expr, body=body,
                                    line=tok.line, col=tok.col)
        has_maka = False
        if self._is_ident("maka", "lakukan"):
            self.advance()
            has_maka = True
        save_b = self.pos
        self.skip_newlines()
        if self.check("LBRACE"):
            body = self.parse_block()
        else:
            self.pos = save_b
            if has_maka and not self.check("NEWLINE", "SEMI", "EOF"):
                stmt = self.parse_statement()
                body = ast.Block([stmt], stmt.line, stmt.col)
            else:
                body = self._parse_paper_block(tok, "untuk")
        return ast.ForInStmt(var_tok.value, first_expr, body,
                             tok.line, tok.col)

    # ------------------------------------------------------------ ekspresi
    def parse_expression(self):
        return self.parse_assignment()

    def parse_assignment(self):
        expr = self.parse_ternary()
        if self.current().type in _ASSIGN_OPS:
            op_tok = self.advance()
            if not isinstance(expr, (ast.Var, ast.Index, ast.Dot, ast.DerefExpr)):
                raise self._error(
                    "Target penugasan tidak valid (hanya variabel, "
                    "indeks, anggota objek, atau dereferensi pointer)", op_tok)
            self.skip_newlines()
            value = self.parse_assignment()
            return ast.AssignExpr(expr, _ASSIGN_OPS[op_tok.type], value,
                                  expr.line, expr.col)
        return expr

    def parse_ternary(self):
        expr = self.parse_coalesce()
        if self.match("QUESTION"):
            q_tok = self.previous()
            self.skip_newlines()
            prev_frames = self._spec_frames
            self._spec_frames = prev_frames + ("ternary",)
            try:
                then_expr = self.parse_ternary()
            finally:
                self._spec_frames = prev_frames
            self.skip_newlines()
            self.expect("COLON", "Diharapkan ':' pada ekspresi ternary "
                                 "(kondisi ? benar : salah)")
            self.skip_newlines()
            else_expr = self.parse_ternary()
            return ast.Ternary(expr, then_expr, else_expr, q_tok.line, q_tok.col)
        return expr

    def _binary_level(self, sub, mapping):
        left = sub()
        while self.current().type in mapping:
            op_tok = self.advance()
            self.skip_newlines()
            right = sub()
            left = ast.Binary(mapping[op_tok.type], left, right,
                              op_tok.line, op_tok.col)
        return left

    def parse_coalesce(self):
        left = self.parse_or()
        while self.check("COALESCE") or self._is_ident("jikaKosong"):
            tok = self.advance()
            self.skip_newlines()
            left = ast.Binary("??", left, self.parse_or(), tok.line, tok.col)
        return left

    def parse_or(self):
        return self._binary_level(
            self.parse_and, {"OR": "||"})

    def parse_and(self):
        return self._binary_level(
            self.parse_equality, {"AND": "&&"})

    def parse_equality(self):
        left = self.parse_comparison()
        while True:
            tok = self.current()
            if tok.type in ("EQ", "NE"):
                self.advance()
                self.skip_newlines()
                right = self.parse_comparison()
                left = ast.Binary("==" if tok.type == "EQ" else "!=",
                                  left, right, tok.line, tok.col)
                continue
            # Frasa alami Bahasa Indonesia: `sama dengan` / `tidak sama dengan`
            if self._is_ident("sama") and self._is_ident("dengan", offset=1):
                self.advance()
                self.advance()
                self.skip_newlines()
                right = self.parse_comparison()
                left = ast.Binary("==", left, right, tok.line, tok.col)
                continue
            if (self._is_ident("tidak") or tok.type == "NOT") \
                    and self._is_ident("sama", offset=1) \
                    and self._is_ident("dengan", offset=2):
                self.advance()
                self.advance()
                self.advance()
                self.skip_newlines()
                right = self.parse_comparison()
                left = ast.Binary("!=", left, right, tok.line, tok.col)
                continue
            break
        return left

    def _match_word_comparison(self):
        """Deteksi frasa perbandingan alami Indonesia: lebih besar dari, kurang dari, dll."""
        tok = self.current()
        if self._is_ident("lebih"):
            if self._is_ident("besar", offset=1):
                if self.peek(2).type == "OR" and self._is_ident("sama", offset=3) \
                        and self._is_ident("dengan", offset=4):
                    for _ in range(5):
                        self.advance()
                    return ">=", tok
                if self._is_ident("sama", offset=2) and self._is_ident("dengan", offset=3):
                    for _ in range(4):
                        self.advance()
                    return ">=", tok
                if self.peek(2).type == "IN":  # lebih besar dari
                    for _ in range(3):
                        self.advance()
                    return ">", tok
            if self._is_ident("kecil", offset=1):
                if self.peek(2).type == "OR" and self._is_ident("sama", offset=3) \
                        and self._is_ident("dengan", offset=4):
                    for _ in range(5):
                        self.advance()
                    return "<=", tok
                if self._is_ident("sama", offset=2) and self._is_ident("dengan", offset=3):
                    for _ in range(4):
                        self.advance()
                    return "<=", tok
                if self.peek(2).type == "IN":  # lebih kecil dari
                    for _ in range(3):
                        self.advance()
                    return "<", tok
            if self.peek(1).type == "IN":  # lebih dari
                self.advance()
                self.advance()
                return ">", tok
        if self._is_ident("kurang") and self.peek(1).type == "IN":  # kurang dari
            self.advance()
            self.advance()
            return "<", tok
        return None, None

    def parse_comparison(self):
        mapping = {"LT": "<", "LE": "<=", "GT": ">", "GE": ">=", "IN": "in"}
        left = self.parse_bitor()
        while True:
            if self.current().type in mapping:
                op_tok = self.advance()
                self.skip_newlines()
                right = self.parse_bitor()
                left = ast.Binary(mapping[op_tok.type], left, right,
                                  op_tok.line, op_tok.col)
                continue
            wop, wtok = self._match_word_comparison()
            if wop is not None:
                self.skip_newlines()
                right = self.parse_bitor()
                left = ast.Binary(wop, left, right, wtok.line, wtok.col)
                continue
            break
        return left

    def parse_bitor(self):
        return self._binary_level(self.parse_bitxor, {"PIPE": "|"})

    def parse_bitxor(self):
        return self._binary_level(self.parse_bitand, {"CARET": "^"})

    def parse_bitand(self):
        return self._binary_level(self.parse_shift, {"AMP": "&"})

    def parse_shift(self):
        return self._binary_level(self.parse_term, {"SHL": "<<", "SHR": ">>"})

    def parse_term(self):
        return self._binary_level(
            self.parse_factor,
            {"PLUS": "+", "MINUS": "-", "WRAP_PLUS": "+%", "WRAP_MINUS": "-%"})

    def parse_factor(self):
        return self._binary_level(
            self.parse_power,
            {"STAR": "*", "SLASH": "/", "PERCENT": "%", "WRAP_STAR": "*%"})

    def parse_power(self):
        left = self.parse_cast()
        if self.match("POWER"):
            op_tok = self.previous()
            self.skip_newlines()
            right = self.parse_power()
            return ast.Binary("**", left, right, op_tok.line, op_tok.col)
        return left

    def parse_cast(self):
        expr = self.parse_unary()
        while self.match("AS"):
            as_tok = self.previous()
            self.skip_newlines()
            target_type = self._parse_type_expr(in_expr=True)
            expr = ast.CastExpr(expr, target_type, as_tok.line, as_tok.col)
        return expr

    def _validate_non_negated_int_token(self, tok):
        if type(tok.value) is not int:
            return
        suf = getattr(tok, "suffix", None)
        base = getattr(tok, "base", 10)
        if suf in _SIGNED_INT_SUFFIX_MAX:
            if tok.value > _SIGNED_INT_SUFFIX_MAX[suf]:
                raise MohedeError(
                    f"Literal bilangan bulat di luar jangkauan tipe '{suf}'",
                    tok.line, tok.col, self.filename, self.source,
                    kind="Error Leksikal")
        elif suf is None and base == 10 and tok.value > 0x7FFFFFFFFFFFFFFF:
            raise MohedeError(
                "Literal bilangan bulat melebihi batas bertanda 64-bit (INT64_MAX); "
                "tambahkan akhiran u64 untuk nilai tak bertanda",
                tok.line, tok.col, self.filename, self.source,
                kind="Error Leksikal")

    def parse_unary(self):
        if self.check("AWAIT"):
            tok = self.advance()
            self.skip_newlines()
            return ast.AwaitExpr(self.parse_unary(), tok.line, tok.col)
        if self.check("BANG", "NOT"):
            tok = self.advance()
            self.skip_newlines()
            return ast.Unary("!", self.parse_unary(), tok.line, tok.col)
        if self.check("TILDE"):
            tok = self.advance()
            self.skip_newlines()
            return ast.Unary("~", self.parse_unary(), tok.line, tok.col)
        if self.check("AMP"):
            tok = self.advance()
            self.skip_newlines()
            return ast.AddrOfExpr(self.parse_unary(), tok.line, tok.col)
        if self.check("STAR"):
            tok = self.advance()
            self.skip_newlines()
            return ast.DerefExpr(self.parse_unary(), tok.line, tok.col)
        if self.check("POWER"):
            tok = self.advance()
            self.skip_newlines()
            return ast.DerefExpr(
                ast.DerefExpr(self.parse_unary(), tok.line, tok.col + 1),
                tok.line, tok.col)
        if self._is_ident("pindah") and self.peek().type == "IDENT" \
                and self.peek().value not in _CONTEXTUAL_STOP_WORDS:
            tok = self.advance()
            return ast.MoveExpr(self.parse_unary(), tok.line, tok.col)
        if self.check("MINUS", "PLUS"):
            tok = self.advance()
            self.skip_newlines()
            op = "-" if tok.type == "MINUS" else "+"
            if op == "-" and self.check("NUMBER") \
                    and type(self.current().value) is int \
                    and self.peek().type not in _POSTFIX_START_TYPES:
                nt = self.current()
                suf = getattr(nt, "suffix", None)
                if nt.value == 9223372036854775808 \
                        and suf in (None, "i64", "isize"):
                    self.advance()
                    return ast.Literal(-9223372036854775808, tok.line, tok.col, suffix=suf)
                if suf in ("i8", "i16", "i32") \
                        and nt.value == _SIGNED_INT_MIN_MAG[suf]:
                    self.advance()
                    return ast.Literal(-nt.value, tok.line, tok.col, suffix=suf)
            return ast.Unary(op, self.parse_unary(), tok.line, tok.col)
        if self.check("PLUSPLUS", "MINUSMINUS"):
            tok = self.advance()
            op = "++" if tok.type == "PLUSPLUS" else "--"
            operand = self.parse_unary()
            return ast.UpdateExpr(operand, op, True, tok.line, tok.col)
        return self.parse_postfix()

    def parse_postfix(self):
        return self._parse_postfix_tail(self.parse_primary())

    def _parse_postfix_tail(self, expr):
        while True:
            tok = self.current()
            if tok.type == "LPAREN":
                self.advance()
                args = []
                self.skip_newlines()
                if not self.check("RPAREN"):
                    while True:
                        self.skip_newlines()
                        args.append(self._parse_expr_allow_struct_literal())
                        self.skip_newlines()
                        if not self.match("COMMA"):
                            break
                        self.skip_newlines()
                        if self.check("RPAREN"):
                            break
                self.skip_newlines()
                self.expect("RPAREN", "Diharapkan ')' setelah argumen")
                expr = ast.Call(expr, args, tok.line, tok.col)
            elif tok.type == "LBRACK":
                self.advance()
                self.skip_newlines()
                if self.match("DOTDOT"):
                    self.skip_newlines()
                    end = None
                    if not self.check("RBRACK"):
                        end = self._parse_expr_allow_struct_literal()
                    self.skip_newlines()
                    self.expect("RBRACK", "Diharapkan ']' setelah irisan")
                    expr = ast.SliceExpr(expr, None, end, tok.line, tok.col)
                else:
                    index = self._parse_expr_allow_struct_literal()
                    self.skip_newlines()
                    if self.match("DOTDOT"):
                        self.skip_newlines()
                        end = None
                        if not self.check("RBRACK"):
                            end = self._parse_expr_allow_struct_literal()
                        self.skip_newlines()
                        self.expect("RBRACK", "Diharapkan ']' setelah irisan")
                        expr = ast.SliceExpr(expr, index, end, tok.line, tok.col)
                    else:
                        self.expect("RBRACK", "Diharapkan ']' setelah indeks")
                        expr = ast.Index(expr, index, tok.line, tok.col)
            elif tok.type == "DOT":
                self.advance()
                # Nama anggota boleh berupa kata kunci (mis. Layanan.buat)
                if self.current().type in _KEYWORD_TOKEN_TYPES:
                    name_tok = self.advance()
                else:
                    name_tok = self.expect(
                        "IDENT", "Diharapkan nama anggota setelah '.'")
                expr = ast.Dot(expr, name_tok.value, tok.line, tok.col)
            elif tok.type in ("PLUSPLUS", "MINUSMINUS"):
                self.advance()
                op = "++" if tok.type == "PLUSPLUS" else "--"
                expr = ast.UpdateExpr(expr, op, False, tok.line, tok.col)
            else:
                break
        return expr

    def _looks_like_map_literal(self):
        """Deteksi cepat apakah `{ ... }` setelah `=>` adalah objek/map literal (bukan blok)."""
        if not self.check("LBRACE"):
            return False
        j = self.pos + 1
        n = len(self.tokens)
        while j < n and self.tokens[j].type == "NEWLINE":
            j += 1
        if j >= n or self.tokens[j].type == "RBRACE":
            return False
        first = self.tokens[j]
        if first.type == "SPREAD":
            return True
        if first.type in ("STRING", "NUMBER", "IDENT") or first.type in _KEYWORD_TOKEN_TYPES:
            k = j + 1
            while k < n and self.tokens[k].type == "NEWLINE":
                k += 1
            if k < n and self.tokens[k].type == "COLON":
                return True
        return False

    def parse_lambda_body(self, tok):
        """Badan lambda/arm setelah '=>': objek literal, blok { ... }, atau ekspresi."""
        self.skip_newlines()
        if self.check("LBRACE"):
            if self._looks_like_map_literal():
                return self._map_literal(), False
            return self.parse_block(), True
        return self.parse_expression(), False

    def _parse_lambda(self, tok, izin=None, is_async=False):
        self.expect("FN", "Diharapkan 'tugas'/'fn' untuk fungsi anonim")
        name = None
        if self.check("IDENT"):
            name = self.advance().value
        params, param_types, param_type_exprs = self._parse_params_typed_rich()
        self.skip_newlines()
        return_type_expr = self._parse_optional_type_expr(allow_thin_arrow=True)
        return_type = (
            ast.type_expr_to_str(return_type_expr)
            if return_type_expr is not None else None
        )
        syarat, jamin = self._parse_contracts()
        if self.match("ARROW"):
            body, is_block = self.parse_lambda_body(tok)
        else:
            body, is_block = self.parse_block(), True
        return ast.Lambda(params=params, body=body,
                          body_is_block=is_block, name=name,
                          syarat=syarat, jamin=jamin, izin=izin,
                          is_async=is_async, param_types=param_types,
                          return_type=return_type,
                          line=tok.line, col=tok.col,
                          param_type_exprs=param_type_exprs,
                          return_type_expr=return_type_expr)

    def _parse_match_literal_atom(self):
        tok = self.current()
        if tok.type == "MINUS" and self.peek().type == "NUMBER":
            self.advance()
            num_tok = self.advance()
            return ast.Literal(-num_tok.value, tok.line, tok.col,
                               suffix=getattr(num_tok, "suffix", None))
        if tok.type == "PLUS" and self.peek().type == "NUMBER":
            self.advance()
            num_tok = self.advance()
            self._validate_non_negated_int_token(num_tok)
            return ast.Literal(+num_tok.value, tok.line, tok.col,
                               suffix=getattr(num_tok, "suffix", None))
        if tok.type == "NUMBER":
            self._validate_non_negated_int_token(tok)
            self.advance()
            return ast.Literal(tok.value, tok.line, tok.col,
                               suffix=getattr(tok, "suffix", None))
        if tok.type == "STRING":
            self.advance()
            return self._string_node(tok)
        if tok.type == "RAW_STRING":
            self.advance()
            return ast.Literal(tok.value, tok.line, tok.col)
        if tok.type == "TRUE":
            self.advance()
            return ast.Literal(True, tok.line, tok.col)
        if tok.type == "FALSE":
            self.advance()
            return ast.Literal(False, tok.line, tok.col)
        if tok.type == "NULL":
            self.advance()
            return ast.Literal(None, tok.line, tok.col)
        return None

    def _parse_match_pattern(self):
        tok = self.current()
        if tok.type == "IDENT" and tok.value == "_":
            self.advance()
            return ast.MatchPattern("wildcard", None, tok.line, tok.col)
        lit = self._parse_match_literal_atom()
        if lit is not None:
            if self.match("DOTDOT"):
                end_lit = self._parse_match_literal_atom()
                if end_lit is None:
                    raise self._error(
                        "Diharapkan batas akhir rentang setelah '..'",
                        self.current())
                return ast.MatchPattern("range", (lit, end_lit),
                                        tok.line, tok.col)
            return ast.MatchPattern("literal", lit, tok.line, tok.col)
        if tok.type == "IDENT":
            if self.peek().type == "COLONCOLON":
                enum_name = self.advance().value
                self.advance()  # ::
                vtok = self.current()
                if vtok.type == "IDENT" or vtok.type in _KEYWORD_TOKEN_TYPES:
                    self.advance()
                else:
                    raise self._error(
                        f"Diharapkan nama varian enum setelah '::'; ditemukan {vtok.describe()}",
                        vtok)
                while self.match("COLONCOLON"):
                    enum_name = f"{enum_name}::{vtok.value}"
                    vtok = self.current()
                    if vtok.type == "IDENT" or vtok.type in _KEYWORD_TOKEN_TYPES:
                        self.advance()
                    else:
                        raise self._error(
                            f"Diharapkan nama varian enum setelah '::'; ditemukan {vtok.describe()}",
                            vtok)
                bindings = []
                shape = None
                if self.match("LPAREN"):
                    shape = "tuple"
                    self.skip_newlines()
                    if not self.check("RPAREN"):
                        while True:
                            self.skip_newlines()
                            btok = self.expect("IDENT", "Diharapkan nama pengikatan pola enum")
                            bindings.append(btok.value)
                            self.skip_newlines()
                            if not self.match("COMMA"):
                                break
                            self.skip_newlines()
                            if self.check("RPAREN"):
                                break
                    self.skip_newlines()
                    self.expect("RPAREN", "Diharapkan ')' pada pola destrukturisasi enum")
                elif self.match("LBRACE"):
                    field_map = {}
                    self.skip_newlines()
                    if not self.check("RBRACE"):
                        while True:
                            self.skip_newlines()
                            ftok = self.current()
                            is_kw_field = ftok.type in _KEYWORD_TOKEN_TYPES
                            if ftok.type == "IDENT" or is_kw_field:
                                self.advance()
                            else:
                                raise self._error(
                                    f"Diharapkan nama bidang pola enum; ditemukan {ftok.describe()}",
                                    ftok)
                            if self.match("COLON"):
                                self.skip_newlines()
                                btok = self.expect("IDENT", "Diharapkan nama pengikatan setelah ':'")
                                bname = btok.value
                            elif is_kw_field:
                                raise self._error(
                                    f"Diharapkan ':' dan nama pengikatan setelah bidang kata kunci "
                                    f"'{ftok.value}' pada pola enum",
                                    self.current())
                            else:
                                bname = ftok.value
                            field_map[str(ftok.value)] = bname
                            bindings.append(bname)
                            self.skip_newlines()
                            if not self.match("COMMA"):
                                break
                            self.skip_newlines()
                            if self.check("RBRACE"):
                                break
                    self.skip_newlines()
                    self.expect("RBRACE", "Diharapkan '}' pada pola destrukturisasi enum")
                    shape = field_map
                return ast.MatchPattern(
                    "enum", shape, tok.line, tok.col,
                    enum_name=enum_name, variant_name=str(vtok.value),
                    bindings=bindings)
            self.advance()
            return ast.MatchPattern("bind", tok.value, tok.line, tok.col)
        raise self._error(
            f"Pola tidak valid pada 'cocokkan'; ditemukan {tok.describe()}",
            tok)

    def parse_match(self):
        tok = self.advance()  # MATCH (`cocokkan`)
        self.skip_newlines()
        subject = self._parse_expr_no_struct_literal(push_match=True)
        arms = self._parse_match_body(tok)
        return ast.MatchExpr(subject=subject, arms=arms,
                             line=tok.line, col=tok.col)

    def _parse_match_body(self, tok):
        save_m = self.pos
        self.skip_newlines()
        is_paper_match = not self.check("LBRACE")
        if is_paper_match:
            self.pos = save_m
            open_tok = tok
        else:
            open_tok = self.expect("LBRACE", "Diharapkan '{' setelah ekspresi 'cocokkan'")
        arms = []
        prev_disallow = self._disallow_struct_literal
        prev_frames = self._spec_frames
        prev_gd = self._generic_depth
        prev_siv = self._in_struct_init_value
        self._disallow_struct_literal = False
        self._spec_frames = ()
        self._generic_depth = 0
        self._in_struct_init_value = False
        try:
            self.skip_separators()
            while not self.at_end():
                if not is_paper_match and self.check("RBRACE"):
                    break
                if is_paper_match and self._is_paper_closer(("selesai", "akhir")):
                    break
                arm_tok = self.current()
                is_default = False
                patterns = []
                if arm_tok.type == "IDENT" and arm_tok.value == "lainnya":
                    self.advance()
                    is_default = True
                    patterns.append(ast.MatchPattern(
                        "wildcard", None, arm_tok.line, arm_tok.col))
                elif arm_tok.type == "IDENT" and arm_tok.value == "pola":
                    self.advance()
                    self.skip_newlines()
                    pat = self._parse_match_pattern()
                    patterns.append(pat)
                    while self.match("PIPE"):
                        self.skip_newlines()
                        patterns.append(self._parse_match_pattern())
                    if len(patterns) == 1 and patterns[0].kind == "wildcard":
                        is_default = True
                else:
                    raise self._error(
                        f"Di dalam 'cocokkan' diharapkan 'pola' atau 'lainnya'; "
                        f"ditemukan {arm_tok.describe()}", arm_tok)
                guard = None
                if self.match("IF"):
                    self.skip_newlines()
                    prev_guard = self._in_match_guard
                    self._in_match_guard = True
                    try:
                        guard = self.parse_expression()
                    finally:
                        self._in_match_guard = prev_guard
                    if is_default:
                        is_default = False
                self.skip_newlines()
                if self.match("ARROW") or self._is_ident("maka"):
                    if self.previous().type != "ARROW":
                        self.advance()
                else:
                    self.expect("ARROW", "Diharapkan '=>' atau 'maka' setelah pola pada 'cocokkan'")
                body, is_block = self.parse_lambda_body(arm_tok)
                arms.append(ast.MatchArm(
                    patterns=patterns, guard=guard, body=body,
                    body_is_block=is_block, is_default=is_default,
                    line=arm_tok.line, col=arm_tok.col))
                while self.match("COMMA", "SEMI", "NEWLINE"):
                    pass
        finally:
            self._disallow_struct_literal = prev_disallow
            self._spec_frames = prev_frames
            self._generic_depth = prev_gd
            self._in_struct_init_value = prev_siv
        if is_paper_match:
            if self._is_ident("selesai", "akhir"):
                self.advance()
            else:
                raise self._error(
                    f"Blok 'cocokkan' di baris {tok.line} belum ditutup — tambahkan kata 'selesai'",
                    self.current())
        else:
            self.expect(
                "RBRACE",
                f"Diharapkan '}}' untuk menutup 'cocokkan' yang dibuka di baris {open_tok.line}")
        return arms

    def _looks_like_struct_init_brace(self, brace_pos=None):
        """True jika token di brace_pos adalah `{` diikuti `}`, `IDENT/KW :`, atau shorthand `IDENT ,/}`."""
        idx = (self.pos + 1) if brace_pos is None else brace_pos
        n = len(self.tokens)
        if idx >= n or self.tokens[idx].type != "LBRACE":
            return False
        j = idx + 1
        while j < n and self.tokens[j].type == "NEWLINE":
            j += 1
        if j >= n:
            return False
        ft = self.tokens[j]
        if ft.type == "RBRACE":
            return True
        if ft.type == "IDENT" or ft.type in _KEYWORD_TOKEN_TYPES:
            k = j + 1
            while k < n and self.tokens[k].type == "NEWLINE":
                k += 1
            if k < n:
                kt = self.tokens[k].type
                if kt == "COLON":
                    return True
                if ft.type == "IDENT" and ft.value not in ("pola", "lainnya") \
                        and kt in ("COMMA", "RBRACE"):
                    return True
        return False

    def _parse_struct_init_fields(self, label="struktur"):
        open_tok = self.expect("LBRACE", f"Diharapkan '{{' untuk literal {label}")
        fields = []
        self.skip_newlines()
        if not self.check("RBRACE"):
            while True:
                self.skip_newlines()
                if self.check("RBRACE"):
                    break
                ftok = self.current()
                is_kw_field = ftok.type in _KEYWORD_TOKEN_TYPES
                if ftok.type == "IDENT" or is_kw_field:
                    self.advance()
                else:
                    raise self._error(
                        f"Diharapkan nama bidang pada literal {label}; ditemukan {ftok.describe()}",
                        ftok)
                self.skip_newlines()
                if self.match("COLON"):
                    self.skip_newlines()
                    val = self._parse_expr_allow_struct_literal(in_struct_init_value=True)
                elif is_kw_field:
                    raise self._error(
                        f"Diharapkan ':' setelah nama bidang kata kunci '{ftok.value}' "
                        f"pada literal {label}",
                        self.current())
                else:
                    val = ast.Var(str(ftok.value), ftok.line, ftok.col)
                fields.append((str(ftok.value), val))
                had_nl = self.check("NEWLINE")
                self.skip_newlines()
                if self.match("COMMA"):
                    self.skip_newlines()
                    if self.check("RBRACE"):
                        break
                    continue
                if self.check("RBRACE"):
                    break
                if had_nl:
                    continue
                raise self._error(
                    f"Diharapkan ',' atau '}}' setelah bidang '{ftok.value}' pada literal {label}; "
                    f"ditemukan {self.current().describe()}", self.current())
        self.skip_newlines()
        self.expect("RBRACE", f"Diharapkan '}}' untuk menutup literal {label} di baris {open_tok.line}")
        return fields

    def parse_primary(self):
        tok = self.current()

        if tok.type == "NUMBER":
            self._validate_non_negated_int_token(tok)
            self.advance()
            return ast.Literal(tok.value, tok.line, tok.col,
                               suffix=getattr(tok, "suffix", None))
        if tok.type == "STRING":
            self.advance()
            return self._string_node(tok)
        if tok.type == "RAW_STRING":
            self.advance()
            return ast.Literal(tok.value, tok.line, tok.col)
        if tok.type == "CLIENT":
            self.advance()
            self.skip_newlines()
            body = self.parse_block()
            return ast.ClientBlock(body, tok.line, tok.col)
        if tok.type == "TRUE":
            self.advance()
            return ast.Literal(True, tok.line, tok.col)
        if tok.type == "FALSE":
            self.advance()
            return ast.Literal(False, tok.line, tok.col)
        if tok.type == "NULL":
            self.advance()
            return ast.Literal(None, tok.line, tok.col)

        if tok.type == "IZIN":
            caps, _izin_tok = self._parse_izin_caps()
            is_async = bool(self.match("ASYNC"))
            fn_tok = self.current()
            return self._parse_lambda(fn_tok, izin=caps,
                                      is_async=is_async)

        if tok.type == "ASYNC":
            self.advance()
            fn_tok = self.current()
            return self._parse_lambda(fn_tok, is_async=True)

        if tok.type == "FN":
            return self._parse_lambda(tok)

        if tok.type == "JALANKAN":
            body, bg_tok = self._parse_background_block()
            return ast.BackgroundExpr(body, bg_tok.line, bg_tok.col)

        if tok.type == "MATCH":
            return self.parse_match()

        if tok.type == "IDENT":
            # lambda satu parameter: x => ekspresi (dinonaktifkan di dalam guard cocokkan)
            if not self._in_match_guard and self.peek().type == "ARROW":
                self.advance()  # nama
                self.advance()  # =>
                body, is_block = self.parse_lambda_body(tok)
                return ast.Lambda(params=[(tok.value, None)], body=body,
                                  body_is_block=is_block, name=None,
                                  line=tok.line, col=tok.col)
            # Varian enum: Enum::Varian, Enum::Varian(a, b), Enum::Varian { x: 1 }
            if self.peek().type == "COLONCOLON":
                enum_name = self.advance().value
                self.advance()  # ::
                vtok = self.current()
                if vtok.type == "IDENT" or vtok.type in _KEYWORD_TOKEN_TYPES:
                    self.advance()
                else:
                    raise self._error(
                        f"Diharapkan nama varian setelah '::'; ditemukan {vtok.describe()}",
                        vtok)
                while self.match("COLONCOLON"):
                    enum_name = f"{enum_name}::{vtok.value}"
                    vtok = self.current()
                    if vtok.type == "IDENT" or vtok.type in _KEYWORD_TOKEN_TYPES:
                        self.advance()
                    else:
                        raise self._error(
                            f"Diharapkan nama varian setelah '::'; ditemukan {vtok.describe()}",
                            vtok)
                args = []
                named_args = []
                if self.match("LPAREN"):
                    self.skip_newlines()
                    if not self.check("RPAREN"):
                        while True:
                            self.skip_newlines()
                            args.append(self._parse_expr_allow_struct_literal())
                            self.skip_newlines()
                            if not self.match("COMMA"):
                                break
                            self.skip_newlines()
                            if self.check("RPAREN"):
                                break
                    self.skip_newlines()
                    self.expect("RPAREN", "Diharapkan ')' setelah argumen varian enum")
                elif not self._disallow_struct_literal \
                        and self._looks_like_struct_init_brace(brace_pos=self.pos):
                    named_args = self._parse_struct_init_fields(f"{enum_name}::{vtok.value}")
                return ast.EnumVariantExpr(
                    enum_name=enum_name, variant=str(vtok.value),
                    args=args, named_args=named_args,
                    line=tok.line, col=tok.col)
            # Blok bahaya dalam posisi ekspresi (bukan di header if/while/cocokkan)
            if tok.value == "bahaya" and not self._disallow_struct_literal \
                    and self.peek().type == "LBRACE":
                return self.parse_unsafe_block()
            # Literal struktur: NamaStruktur { x: 1, y: 2 } atau Kosong {}
            if not self._disallow_struct_literal and self._looks_like_struct_init_brace():
                type_name = self.advance().value
                fields = self._parse_struct_init_fields(type_name)
                return ast.StructInitExpr(
                    type_name=type_name, fields=fields,
                    line=tok.line, col=tok.col)
            self.advance()
            return ast.Var(tok.value, tok.line, tok.col)

        if tok.type == "LPAREN":
            # coba lambda berkurung: (a, b) => ekspresi
            if not self._in_match_guard:
                save = self.pos
                lam = self._try_parenthesized_lambda(tok)
                if lam is not None:
                    return lam
                self.pos = save
            self.advance()
            self.skip_newlines()
            expr = self._parse_expr_allow_struct_literal()
            self.skip_newlines()
            self.expect("RPAREN", "Diharapkan ')' untuk menutup ekspresi")
            return expr

        if tok.type == "LBRACK":
            return self._list_literal()
        if tok.type == "LBRACE":
            return self._map_literal()

        raise self._error(
            f"Ekspresi tidak diharapkan: {tok.describe()}", tok)

    def _try_parenthesized_lambda(self, tok):
        save = self.pos
        try:
            self.advance()  # (
            params = []
            self.skip_newlines()
            if not self.check("RPAREN"):
                while True:
                    self.skip_newlines()
                    if not self.check("IDENT"):
                        self.pos = save
                        return None
                    name_tok = self.advance()
                    default = None
                    if self.match("ASSIGN"):
                        self.skip_newlines()
                        default = self._parse_expr_allow_struct_literal()
                    params.append((name_tok.value, default))
                    self.skip_newlines()
                    if not self.match("COMMA"):
                        break
            self.skip_newlines()
            if not self.check("RPAREN"):
                self.pos = save
                return None
            self.advance()
            if not self.match("ARROW"):
                self.pos = save
                return None
            body, is_block = self.parse_lambda_body(tok)
            return ast.Lambda(params=params, body=body,
                              body_is_block=is_block, name=None,
                              line=tok.line, col=tok.col)
        except MohedeError:
            self.pos = save
            return None

    def _list_literal(self):
        open_tok = self.advance()  # [
        elements = []
        self.skip_newlines()
        if not self.check("RBRACK"):
            if self.match("SPREAD"):
                sp = self.previous()
                self.skip_newlines()
                elements.append(ast.Spread(
                    self._parse_expr_allow_struct_literal(), sp.line, sp.col))
            else:
                first_expr = self._parse_expr_allow_struct_literal()
                self.skip_newlines()
                if self.match("SEMI"):
                    self.skip_newlines()
                    count_expr = self._parse_expr_allow_struct_literal()
                    self.skip_newlines()
                    self.expect(
                        "RBRACK",
                        "Diharapkan ']' untuk menutup array pengulangan [nilai; jumlah]")
                    return ast.ArrayRepeatExpr(
                        first_expr, count_expr, open_tok.line, open_tok.col)
                elements.append(first_expr)
            self.skip_newlines()
            while self.match("COMMA"):
                self.skip_newlines()
                if self.check("RBRACK"):  # trailing comma
                    break
                if self.match("SPREAD"):
                    sp = self.previous()
                    self.skip_newlines()
                    elements.append(ast.Spread(
                        self._parse_expr_allow_struct_literal(), sp.line, sp.col))
                else:
                    elements.append(self._parse_expr_allow_struct_literal())
                self.skip_newlines()
        self.skip_newlines()
        self.expect("RBRACK", "Diharapkan ']' untuk menutup list")
        return ast.ListLiteral(elements, open_tok.line, open_tok.col)

    def _map_literal(self):
        open_tok = self.advance()  # {
        pairs = []
        prev_disallow = self._disallow_struct_literal
        prev_frames = self._spec_frames
        prev_gd = self._generic_depth
        prev_siv = self._in_struct_init_value
        self._disallow_struct_literal = False
        self._spec_frames = ()
        self._generic_depth = 0
        self._in_struct_init_value = False
        try:
            self.skip_newlines()
            if not self.check("RBRACE"):
                while True:
                    self.skip_newlines()
                    key_tok = self.current()
                    if key_tok.type == "SPREAD":
                        self.advance()
                        self.skip_newlines()
                        spread_expr = self.parse_expression()
                        pairs.append((None, ast.Spread(spread_expr, key_tok.line, key_tok.col)))
                        self.skip_newlines()
                        if not self.match("COMMA"):
                            break
                        self.skip_newlines()
                        if self.check("RBRACE"):
                            break
                        continue
                    if key_tok.type == "STRING":
                        if "${" in key_tok.value:
                            raise self._error(
                                "Kunci map tidak boleh memakai interpolasi",
                                key_tok)
                        key = unescape_string(self.advance().value)
                        self.skip_newlines()
                        self.expect("COLON", "Diharapkan ':' setelah kunci map")
                        self.skip_newlines()
                        value = self.parse_expression()
                    elif key_tok.type == "IDENT":
                        self.advance()
                        key = key_tok.value
                        self.skip_newlines()
                        if self.check("COMMA", "RBRACE"):
                            # shorthand: { nama } == { nama: nama }
                            value = ast.Var(key, key_tok.line, key_tok.col)
                        else:
                            self.expect("COLON",
                                        "Diharapkan ':' setelah kunci map")
                            self.skip_newlines()
                            value = self.parse_expression()
                    elif key_tok.type == "NUMBER":
                        self._validate_non_negated_int_token(key_tok)
                        self.advance()
                        key = key_tok.value
                        self.expect("COLON", "Diharapkan ':' setelah kunci map")
                        self.skip_newlines()
                        value = self.parse_expression()
                    elif key_tok.type in _KEYWORD_TOKEN_TYPES:
                        self.advance()
                        key = key_tok.value
                        self.expect("COLON", "Diharapkan ':' setelah kunci map")
                        self.skip_newlines()
                        value = self.parse_expression()
                    else:
                        raise self._error(
                            f"Kunci map tidak valid: {key_tok.describe()}",
                            key_tok)
                    pairs.append((ast.Literal(key, key_tok.line, key_tok.col),
                                  value))
                    self.skip_newlines()
                    if not self.match("COMMA"):
                        break
                    self.skip_newlines()
                    if self.check("RBRACE"):
                        break
            self.skip_newlines()
            self.expect("RBRACE", "Diharapkan '}' untuk menutup map")
        finally:
            self._disallow_struct_literal = prev_disallow
            self._spec_frames = prev_frames
            self._generic_depth = prev_gd
            self._in_struct_init_value = prev_siv
        return ast.MapLiteral(pairs, open_tok.line, open_tok.col)

    # ------------------------------------------------------------ string
    def _string_node(self, tok):
        raw = tok.value
        parts = []  # node ekspresi; literal dibungkus ast.Literal(str)
        i = 0
        lit_start = 0
        n = len(raw)
        found_interp = False

        def flush_literal(end):
            if end > lit_start:
                text = unescape_string(raw[lit_start:end])
                parts.append(ast.Literal(text, tok.line, tok.col))

        while i < n:
            ch = raw[i]
            if ch == "\\":
                i += 2
                continue
            if ch == "$" and i + 1 < n and raw[i + 1] == "{":
                found_interp = True
                flush_literal(i)
                close = self._find_interp_close(raw, i + 2, tok)
                inner = raw[i + 2:close]
                parts.append(self._parse_interp(inner, tok, i))
                i = close + 1
                lit_start = i
                continue
            i += 1
        flush_literal(n)

        if not found_interp:
            return ast.Literal(unescape_string(raw), tok.line, tok.col)
        # Gabung dengan '+' ; awali "" agar "${x}" selalu menjadi string.
        result = ast.Literal("", tok.line, tok.col)
        for part in parts:
            result = ast.Binary("+", result, part, tok.line, tok.col)
        return result

    def _find_interp_close(self, raw, start, tok):
        depth = 1
        inner_quote = None
        j = start
        while j < len(raw):
            ch = raw[j]
            if inner_quote:
                if ch == "\\":
                    j += 2
                    continue
                if ch == inner_quote:
                    inner_quote = None
                j += 1
                continue
            if ch in "\"'":
                inner_quote = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return j
            j += 1
        raise self._error("Interpolasi ${ ... } tidak ditutup", tok)

    def _parse_interp(self, inner, tok, offset):
        raw = tok.value
        prefix = raw[:offset]
        nl_count = prefix.count("\n")
        start_line = tok.line + nl_count
        if nl_count > 0:
            last_nl = prefix.rfind("\n")
            start_col = (len(prefix) - last_nl - 1) + 3
        else:
            q_len = 1
            if self.source:
                src_lines = self.source.splitlines()
                if 1 <= tok.line <= len(src_lines):
                    seg = src_lines[tok.line - 1][max(tok.col - 1, 0):tok.col + 2]
                    if seg in ('"""', "'''"):
                        q_len = 3
            start_col = tok.col + q_len + offset + 2
        lexer = Lexer(inner, self.filename,
                      start_line=start_line, start_col=start_col)
        try:
            tokens = lexer.tokenize()
        except MohedeError as err:
            err.source = self.source
            raise
        sub = Parser(tokens, self.filename, self.source)
        return sub.parse_expression_only()
