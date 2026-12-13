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


class Parser:
    def __init__(self, tokens, filename="<input>", source=""):
        self.tokens = tokens
        self.filename = filename
        self.source = source
        self.pos = 0
        self._in_match_guard = False
        self._paper_depth = 0
        self._stop_on_maka = False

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
        if t == "FN" and self.peek().type == "IDENT":
            return self.parse_fn_decl()
        if t == "ASYNC" and self.peek().type == "FN" and self.peek(2).type == "IDENT":
            self.advance()
            return self.parse_fn_decl(is_async=True)
        if t == "VIEW" and self.peek().type == "IDENT":
            return self.parse_view_decl()
        if t in ("COMPONENT", "MODULE"):
            return self.parse_component_or_module()
        if t == "IDENT" and tok.value in ("kelas", "class") \
                and self.peek().type == "IDENT":
            return self.parse_class()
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
        self.skip_separators()
        while not self.check("RBRACE") and not self.at_end():
            statements.append(self.parse_statement())
            self.skip_separators()
        self.expect("RBRACE",
                    "Diharapkan '}' untuk menutup blok yang dibuka di "
                    f"baris {open_tok.line}")
        return ast.Block(statements, open_tok.line, open_tok.col)

    def parse_let_decl(self):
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
        type_name = self._parse_optional_type()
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
                           line=first.line, col=first.col)

    def parse_paper_simpan(self):
        first = self.advance()  # simpan
        name_tok = self.expect("IDENT", "Diharapkan nama variabel setelah 'simpan'")
        type_name = self._parse_optional_type()
        if self.match("ASSIGN") or self._is_ident("adalah", "itu"):
            if self.previous().type != "ASSIGN":
                self.advance()
            self.skip_newlines()
            value = self.parse_expression()
        else:
            value = None
        return ast.LetDecl(name=name_tok.value, value=value,
                           is_const=False, type_name=type_name,
                           line=first.line, col=first.col)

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
            end = self.parse_expression()
        elif self._is_ident("sampai", "hingga"):
            self.advance()
            self.skip_newlines()
            end = self.parse_expression()
        else:
            raise self._error(
                "Diharapkan kata 'sampai' atau '..' pada perulangan rentang "
                "(contoh: hitung i dari 1 sampai 5)", self.current())
        step = None
        if self._is_ident("langkah", "loncat"):
            self.advance()
            self.skip_newlines()
            step = self.parse_expression()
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
            syarat = self.parse_expression()
        self.skip_newlines()
        if self.match("JAMIN"):
            self.skip_newlines()
            jamin = self.parse_expression()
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

    def _parse_optional_type(self):
        if not self.match("COLON"):
            return None
        self.skip_newlines()
        # Terima nama tipe standar (termasuk keyword `kosong`/`tugas`) serta `Mod.Kelas`.
        tok = self.current()
        if tok.type in ("IDENT", "NULL", "FN"):
            self.advance()
            parts = [str(tok.value)]
        else:
            type_tok = self.expect("IDENT", "Diharapkan nama tipe setelah ':'")
            parts = [type_tok.value]
        while self.match("DOT"):
            seg = self.expect("IDENT", "Diharapkan nama tipe setelah '.'")
            parts.append(seg.value)
        while self.match("LBRACK"):
            self.expect("RBRACK", "Diharapkan ']' pada anotasi tipe")
        return ".".join(parts)

    def parse_params_typed(self):
        self.expect("LPAREN", "Diharapkan '(' sebelum daftar parameter")
        params = []
        param_types = {}
        self.skip_newlines()
        if not self.check("RPAREN"):
            while True:
                self.skip_newlines()
                name_tok = self.expect(
                    "IDENT", "Diharapkan nama parameter")
                ptype = self._parse_optional_type()
                if ptype is not None:
                    param_types[name_tok.value] = ptype
                default = None
                if self.match("ASSIGN"):
                    self.skip_newlines()
                    default = self.parse_expression()
                params.append((name_tok.value, default))
                self.skip_newlines()
                if not self.match("COMMA"):
                    break
        self.skip_newlines()
        self.expect("RPAREN", "Diharapkan ')' setelah daftar parameter")
        return params, param_types

    def parse_params(self):
        params, _param_types = self.parse_params_typed()
        return params

    def parse_fn_decl(self, izin=None, is_async=False):
        tok = self.advance()  # FN
        name_tok = self.expect("IDENT", "Diharapkan nama tugas setelah 'tugas'")
        if self.check("LPAREN"):
            params, param_types = self.parse_params_typed()
        else:
            params, param_types = [], {}
        save_after_head = self.pos
        self.skip_newlines()
        return_type = self._parse_optional_type()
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
            if return_type is None and syarat is None and jamin is None:
                self.pos = save_after_head
            body = self._parse_paper_block(tok, f"tugas {name_tok.value}")
        return ast.FnDecl(name=name_tok.value, params=params, body=body,
                          syarat=syarat, jamin=jamin, izin=izin,
                          is_async=is_async, param_types=param_types,
                          return_type=return_type,
                          line=tok.line, col=tok.col)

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
        return ast.ClassDecl(name_tok.value, parent, fields, methods, tok.line, tok.col)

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
            condition = self.parse_expression()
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
            condition = self.parse_expression()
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
            iterable = self.parse_expression()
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
        first_expr = self.parse_expression()
        # Cek apakah ini rentang `untuk i dari 1 sampai 5` atau `untuk i dari 1..5`
        if self.match("DOTDOT") or self._is_ident("sampai", "hingga"):
            if self.previous().type != "DOTDOT":
                self.advance()
            self.skip_newlines()
            end_expr = self.parse_expression()
            step_expr = None
            if self._is_ident("langkah", "loncat"):
                self.advance()
                self.skip_newlines()
                step_expr = self.parse_expression()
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
            if not isinstance(expr, (ast.Var, ast.Index, ast.Dot)):
                raise self._error(
                    "Target penugasan tidak valid (hanya variabel, "
                    "indeks, atau anggota objek)", op_tok)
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
            then_expr = self.parse_ternary()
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
        left = self.parse_unary()
        if self.match("POWER"):
            op_tok = self.previous()
            self.skip_newlines()
            right = self.parse_power()
            return ast.Binary("**", left, right, op_tok.line, op_tok.col)
        return left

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
                    return ast.Literal(-9223372036854775808, tok.line, tok.col)
                if suf in ("i8", "i16", "i32") \
                        and nt.value == _SIGNED_INT_MIN_MAG[suf]:
                    self.advance()
                    return ast.Literal(-nt.value, tok.line, tok.col)
            return ast.Unary(op, self.parse_unary(), tok.line, tok.col)
        if self.check("PLUSPLUS", "MINUSMINUS"):
            tok = self.advance()
            op = "++" if tok.type == "PLUSPLUS" else "--"
            operand = self.parse_unary()
            return ast.UpdateExpr(operand, op, True, tok.line, tok.col)
        return self.parse_postfix()

    def parse_postfix(self):
        expr = self.parse_primary()
        while True:
            tok = self.current()
            if tok.type == "LPAREN":
                self.advance()
                args = []
                self.skip_newlines()
                if not self.check("RPAREN"):
                    while True:
                        self.skip_newlines()
                        args.append(self.parse_expression())
                        self.skip_newlines()
                        if not self.match("COMMA"):
                            break
                self.skip_newlines()
                self.expect("RPAREN", "Diharapkan ')' setelah argumen")
                expr = ast.Call(expr, args, tok.line, tok.col)
            elif tok.type == "LBRACK":
                self.advance()
                self.skip_newlines()
                index = self.parse_expression()
                self.skip_newlines()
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
        params, param_types = self.parse_params_typed()
        self.skip_newlines()
        return_type = self._parse_optional_type()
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
                          line=tok.line, col=tok.col)

    def _parse_match_literal_atom(self):
        tok = self.current()
        if tok.type == "MINUS" and self.peek().type == "NUMBER":
            self.advance()
            num_tok = self.advance()
            return ast.Literal(-num_tok.value, tok.line, tok.col)
        if tok.type == "PLUS" and self.peek().type == "NUMBER":
            self.advance()
            num_tok = self.advance()
            self._validate_non_negated_int_token(num_tok)
            return ast.Literal(+num_tok.value, tok.line, tok.col)
        if tok.type == "NUMBER":
            self._validate_non_negated_int_token(tok)
            self.advance()
            return ast.Literal(tok.value, tok.line, tok.col)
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
            self.advance()
            return ast.MatchPattern("bind", tok.value, tok.line, tok.col)
        raise self._error(
            f"Pola tidak valid pada 'cocokkan'; ditemukan {tok.describe()}",
            tok)

    def parse_match(self):
        tok = self.advance()  # MATCH (`cocokkan`)
        self.skip_newlines()
        subject = self.parse_expression()
        save_m = self.pos
        self.skip_newlines()
        is_paper_match = not self.check("LBRACE")
        if is_paper_match:
            self.pos = save_m
            open_tok = tok
        else:
            open_tok = self.expect("LBRACE", "Diharapkan '{' setelah ekspresi 'cocokkan'")
        arms = []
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
        return ast.MatchExpr(subject=subject, arms=arms,
                             line=tok.line, col=tok.col)

    def parse_primary(self):
        tok = self.current()

        if tok.type == "NUMBER":
            self._validate_non_negated_int_token(tok)
            self.advance()
            return ast.Literal(tok.value, tok.line, tok.col)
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
            expr = self.parse_expression()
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
                        default = self.parse_expression()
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
            while True:
                self.skip_newlines()
                if self.match("SPREAD"):
                    sp = self.previous()
                    self.skip_newlines()
                    elements.append(ast.Spread(self.parse_expression(), sp.line, sp.col))
                else:
                    elements.append(self.parse_expression())
                self.skip_newlines()
                if not self.match("COMMA"):
                    break
                self.skip_newlines()
                if self.check("RBRACK"):  # trailing comma
                    break
        self.skip_newlines()
        self.expect("RBRACK", "Diharapkan ']' untuk menutup list")
        return ast.ListLiteral(elements, open_tok.line, open_tok.col)

    def _map_literal(self):
        open_tok = self.advance()  # {
        pairs = []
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
