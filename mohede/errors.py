"""Error handling untuk Mohede.

Setiap error membawa nomor baris, kolom, nama file, dan cuplikan baris
sumber lengkap dengan penunjuk '^' sehingga kesalahan mudah ditemukan
di terminal, misalnya:

    Error Sintaks pada contoh.mhd baris 3, kolom 9: Diharapkan '}' ...
      |   buat x = (1 +
      |             ^^^
"""


class MohedeError(Exception):
    """Error umum bahasa (leksikal, sintaks, maupun runtime)."""

    def __init__(self, message, line=1, col=1, filename="<input>",
                 source="", kind="Error"):
        super().__init__(message)
        self.message = message
        self.line = max(int(line or 1), 1)
        self.col = max(int(col or 1), 1)
        self.filename = filename
        self.source = source or ""
        self.kind = kind

    def source_line(self):
        lines = self.source.splitlines()
        index = self.line - 1
        if 0 <= index < len(lines):
            return lines[index].expandtabs(4)
        return ""

    def format(self):
        header = (f"{self.kind} pada {self.filename} "
                  f"baris {self.line}, kolom {self.col}: {self.message}")
        text = self.source_line()
        if not text:
            return header
        # Batasi lebar cuplikan agar tetap terbaca di terminal sempit.
        start = 0
        if len(text) > 100 and self.col > 60:
            start = self.col - 40
            text = "…" + text[start:]
            caret_col = self.col - start + 1
        else:
            caret_col = self.col
        caret = " " * max(caret_col - 1, 0) + "^"
        return f"{header}\n  | {text}\n  | {caret}"

    def __str__(self):
        return self.format()


# Alias kompatibilitas untuk skrip lama
NusaError = MohedeError


class ReturnSignal(Exception):
    """Kontrol alur internal: keluar dari fungsi dengan nilai."""

    def __init__(self, value, node=None):
        super().__init__("return")
        self.value = value
        self.node = node


class BreakSignal(Exception):
    """Kontrol alur internal: keluar dari perulangan."""

    def __init__(self, node=None):
        super().__init__("break")
        self.node = node


class ContinueSignal(Exception):
    """Kontrol alur internal: lanjut ke iterasi berikutnya."""

    def __init__(self, node=None):
        super().__init__("continue")
        self.node = node
