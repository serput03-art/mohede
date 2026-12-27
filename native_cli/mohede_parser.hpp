#pragma once
#include <unordered_set>
// =====================================================================
// mohede_parser.hpp — Recursive-Descent Parser Mohede v2.6.0 + Gaya Kertas
// Paritas penuh dengan mohede/parser.py:
//   - Semua kata Gaya Kertas bersifat kontekstual (0 bentrokan keyword)
//   - Blok klasik { ... } maupun Gaya Kertas `maka ... selesai` / 1-baris
//   - cocokkan/pola/lainnya, OOP kelas/warisi, impor/gunakan, syarat/jamin,
//     for-C, ternary ? :, ++/--, spread ..., default params, interpolasi ${}
// =====================================================================

#include <algorithm>
#include <initializer_list>
#include <memory>
#include <string>
#include <vector>

#include "mohede_ast.hpp"
#include "mohede_lexer.hpp"

namespace mohede {

class Parser {
public:
    Parser(std::vector<Token> toks, std::string filename = "<input>",
           std::string source = "")
        : toks_(std::move(toks)),
          filename_(std::move(filename)),
          source_(std::move(source)) {
        if (toks_.empty() || toks_.back().type != TT::Eof) {
            toks_.push_back(Token{});
        }
    }

    ProgramP parse() {
        auto prog = std::make_shared<Program>();
        prog->filename = filename_;
        prog->source = source_;
        skipSeparators();
        while (!atEnd()) {
            if (match(TT::Kompilasi)) {
                skipSeparators();
                for (const auto& st : parseBlock()) {
                    if ((st->kind != StmtKind::Let && st->kind != StmtKind::Const) ||
                        !st->value || !ekspresiKonstan(*st->value))
                        throw NeedsPythonFallback("blok kompilasi di luar deklarasi konstan mandiri");
                    st->compileTime = true;
                    prog->body.push_back(st);
                }
            } else {
                prog->body.push_back(parseStatement());
            }
            skipSeparators();
        }
        return prog;
    }

    ExprP parseExpressionOnly() {
        skipSeparators();
        auto expr = parseExpression();
        skipSeparators();
        if (!atEnd()) {
            fail("Isi interpolasi tidak valid; ditemukan " + cur().describe());
        }
        return expr;
    }

private:
    // Hanya deklarasi literal tanpa panggilan, I/O, maupun resolusi nama
    // dinamis. Jangan pernah menjalankan kode pengguna selama pemeriksaan.
    static bool ekspresiKonstan(const Expr& e, bool skalar = false) {
        switch (e.kind) {
            case ExprKind::BoolLit: case ExprKind::NullLit:
            case ExprKind::NumInt: case ExprKind::NumFloat: return true;
            case ExprKind::StrLit:
                if (skalar) return false;
                for (const auto& p : e.parts) if (p.isExpr) return false;
                return true;
            case ExprKind::ListLit:
                if (skalar) return false;
                for (const auto& item : e.args) if (!ekspresiKonstan(*item)) return false;
                return true;
            case ExprKind::Unary: return ekspresiKonstan(*e.left, true);
            case ExprKind::Binary:
            case ExprKind::Logical:
                return ekspresiKonstan(*e.left, true) && ekspresiKonstan(*e.right, true);
            default: return false;
        }
    }

    std::vector<Token> toks_;
    std::string filename_;
    std::string source_;
    size_t pos_ = 0;
    int paperDepth_ = 0;
    bool inMatchGuard_ = false;
    bool stopOnMaka_ = false;

    const Token& cur() const {
        return toks_[std::min(pos_, toks_.size() - 1)];
    }
    const Token& peek(size_t off = 1) const {
        return toks_[std::min(pos_ + off, toks_.size() - 1)];
    }
    const Token& prev() const {
        return toks_[pos_ > 0 ? pos_ - 1 : 0];
    }
    bool atEnd() const { return cur().type == TT::Eof; }
    Token advance() {
        Token t = cur();
        if (!atEnd()) ++pos_;
        return t;
    }
    bool check(TT t) const { return cur().type == t; }
    bool checkAny(std::initializer_list<TT> ts) const {
        TT c = cur().type;
        for (TT t : ts) if (c == t) return true;
        return false;
    }
    bool match(TT t) {
        if (check(t)) { advance(); return true; }
        return false;
    }
    Token expect(TT t, const std::string& msg) {
        if (check(t)) return advance();
        fail(msg + "; ditemukan " + cur().describe());
    }
    [[noreturn]] void fail(const std::string& msg, const Token* tok = nullptr) const {
        const Token& t = tok ? *tok : cur();
        throw CompileError(msg, t.line, t.col, "Error Sintaks", line_at(source_, t.line));
    }

    void skipNewlines() {
        while (check(TT::Newline)) advance();
    }
    void skipSeparators() {
        while (check(TT::Newline) || check(TT::Semi)) advance();
    }

    bool isIdent(const char* a, size_t off = 0) const {
        const Token& t = peek(off);
        return t.type == TT::Ident && t.text == a;
    }
    bool isIdent2(const char* a, const char* b, size_t off = 0) const {
        const Token& t = peek(off);
        return t.type == TT::Ident && (t.text == a || t.text == b);
    }
    bool isIdentAny(std::initializer_list<const char*> names, size_t off = 0) const {
        const Token& t = peek(off);
        if (t.type != TT::Ident) return false;
        for (const char* s : names) if (t.text == s) return true;
        return false;
    }

    static bool isKeywordToken(TT t) {
        switch (t) {
            case TT::Let: case TT::Const: case TT::Fn: case TT::If: case TT::Else:
            case TT::While: case TT::For: case TT::Repeat: case TT::Kali:
            case TT::Setiap: case TT::In: case TT::Return: case TT::Break:
            case TT::Continue: case TT::Try: case TT::Catch: case TT::True:
            case TT::False: case TT::Null: case TT::And: case TT::Or: case TT::Not:
            case TT::Component: case TT::Module: case TT::Import: case TT::As:
            case TT::Client: case TT::View: case TT::Jalankan: case TT::Latar:
            case TT::Izin: case TT::Syarat: case TT::Jamin: case TT::Reaktif:
            case TT::Kekal: case TT::Kompilasi: case TT::Gunakan: case TT::Paket:
            case TT::Async: case TT::Await: case TT::Match:
                return true;
            default:
                return false;
        }
    }

    bool isPaperCloser(bool stopElse, bool stopCatch, bool stopEnd = true) const {
        if (atEnd()) return true;
        if (stopElse && check(TT::Else)) return true;
        if (stopCatch && check(TT::Catch)) return true;
        if (stopEnd && isIdent2("selesai", "akhir")) {
            TT nxt = peek(1).type;
            if (nxt == TT::Newline || nxt == TT::Semi || nxt == TT::Eof || nxt == TT::Rbrace) {
                return true;
            }
        }
        return false;
    }

    std::vector<StmtP> parseBlock() {
        Token openTok = expect(TT::Lbrace, "Diharapkan '{' untuk memulai blok");
        std::vector<StmtP> stmts;
        skipSeparators();
        while (!check(TT::Rbrace) && !atEnd()) {
            stmts.push_back(parseStatement());
            skipSeparators();
        }
        expect(TT::Rbrace, "Diharapkan '}' untuk menutup blok yang dibuka di baris " +
                           std::to_string(openTok.line));
        return stmts;
    }

    std::vector<StmtP> parsePaperBlock(const Token& openTok, const std::string& label,
                                       bool stopElse = false, bool stopCatch = false,
                                       bool consumeEnd = true) {
        std::vector<StmtP> stmts;
        ++paperDepth_;
        try {
            skipSeparators();
            while (!isPaperCloser(stopElse, stopCatch, true)) {
                stmts.push_back(parseStatement());
                skipSeparators();
            }
        } catch (...) {
            --paperDepth_;
            throw;
        }
        --paperDepth_;
        if (consumeEnd) {
            if (isIdent2("selesai", "akhir") &&
                (peek(1).type == TT::Newline || peek(1).type == TT::Semi ||
                 peek(1).type == TT::Eof || peek(1).type == TT::Rbrace)) {
                advance();
            } else {
                fail("Blok '" + label + "' yang dimulai di baris " +
                     std::to_string(openTok.line) +
                     " belum ditutup — tambahkan kata 'selesai' di akhirnya (atau gunakan kurung '{ ... }')");
            }
        }
        return stmts;
    }

    std::vector<ExprP> parseInlineArgs() {
        std::vector<ExprP> args;
        if (checkAny({TT::Newline, TT::Semi, TT::Rbrace, TT::Eof, TT::Else, TT::Catch})) {
            return args;
        }
        if (paperDepth_ > 0 && isIdent2("selesai", "akhir") &&
            (peek(1).type == TT::Newline || peek(1).type == TT::Semi ||
             peek(1).type == TT::Eof || peek(1).type == TT::Rbrace)) {
            return args;
        }
        args.push_back(parseExpression());
        while (match(TT::Comma)) {
            skipNewlines();
            args.push_back(parseExpression());
        }
        return args;
    }

    std::string parseOptionalType() {
        if (!match(TT::Colon)) return "";
        Token first = cur();
        std::string tname;
        if (check(TT::Ident) || isKeywordToken(cur().type)) {
            tname = advance().text;
        } else {
            fail("Diharapkan nama tipe setelah ':'", &first);
        }
        if (match(TT::Dot)) {
            Token sub = expect(TT::Ident, "Diharapkan nama kelas setelah '.' pada anotasi tipe");
            tname += "." + sub.text;
        }
        return tname;
    }

    // -----------------------------------------------------------------
    // Statements
    // -----------------------------------------------------------------
    StmtP parseStatement() {
        Token tok = cur();
        TT t = tok.type;

        // Python-only top-level/statement constructs -> deterministic fallback
        if (t == TT::View) throw NeedsPythonFallback("deklarasi 'tampilan' (UI deklaratif)");
        if (t == TT::Component || t == TT::Module) {
            advance();
            auto st = std::make_shared<Stmt>();
            st->kind = StmtKind::Namespace;
            st->line = tok.line; st->col = tok.col;
            st->name = expect(TT::Ident, "Diharapkan nama komponen atau modul").text;
            skipNewlines();
            st->body = parseBlock();
            return st;
        }
        if (t == TT::Izin) throw NeedsPythonFallback("kapabilitas 'izin(...)'");
        if (t == TT::Kompilasi) throw NeedsPythonFallback("blok 'kompilasi { ... }'");
        if (t == TT::Async) {
            advance();
            if (!check(TT::Fn)) throw NeedsPythonFallback("lambda asinkron");
            auto fn = parseFnDecl();
            cekAsinkron(*fn);
            fn->asinkron = true;
            return fn;
        }
        if (t == TT::Reaktif) throw NeedsPythonFallback("variabel 'reaktif'");
        if (t == TT::Kekal) throw NeedsPythonFallback("variabel 'kekal'");

        if (t == TT::Fn && peek(1).type == TT::Ident) {
            return parseFnDecl();
        }
        if (t == TT::Ident && (tok.text == "kelas" || tok.text == "class") &&
            peek(1).type == TT::Ident) {
            return parseClassDecl();
        }
        // v3.3.0: sifat/terapkan (trait/impl) belum didukung VM native -> fallback deterministik
        if (t == TT::Ident &&
            (tok.text == "sifat" || tok.text == "antarmuka" ||
             tok.text == "trait" || tok.text == "interface") &&
            peek(1).type == TT::Ident) {
            throw NeedsPythonFallback("deklarasi 'sifat' (trait/antarmuka)");
        }
        if (t == TT::Ident &&
            (tok.text == "terapkan" || tok.text == "implementasi" || tok.text == "impl") &&
            (peek(1).type == TT::Ident || peek(1).type == TT::Lt)) {
            throw NeedsPythonFallback("blok 'terapkan' (implementasi sifat)");
        }
        if (t == TT::Ident && tok.text == "hitung" &&
            (peek(1).type == TT::In ||
             (peek(1).type == TT::Ident && peek(2).type == TT::In))) {
            return parseHitung();
        }
        if (t == TT::If) return parseIf(false);
        if (t == TT::While) return parseWhile();
        if (t == TT::For) return parseFor();
        if (t == TT::Repeat) return parseRepeat();
        if (t == TT::Try) return parseTry();
        if (t == TT::Return) {
            advance();
            auto st = std::make_shared<Stmt>();
            st->kind = StmtKind::Return;
            st->line = tok.line; st->col = tok.col;
            if (!checkAny({TT::Newline, TT::Semi, TT::Rbrace, TT::Eof, TT::Else, TT::Catch}) &&
                !(paperDepth_ > 0 && isIdent2("selesai", "akhir"))) {
                st->value = parseExpression();
            }
            return st;
        }
        if (t == TT::Break) {
            advance();
            auto st = std::make_shared<Stmt>();
            st->kind = StmtKind::Break;
            st->line = tok.line; st->col = tok.col;
            return st;
        }
        if (t == TT::Continue) {
            advance();
            auto st = std::make_shared<Stmt>();
            st->kind = StmtKind::Continue;
            st->line = tok.line; st->col = tok.col;
            return st;
        }
        if (t == TT::Let || t == TT::Const) {
            return parseLetDecl();
        }
        if (t == TT::Ident && tok.text == "simpan" && peek(1).type == TT::Ident) {
            return parsePaperSimpan();
        }
        if (t == TT::Ident && tok.text == "tanya" && peek(1).type == TT::Ident) {
            TT t2 = peek(2).type;
            if (t2 != TT::Lparen && t2 != TT::Dot && t2 != TT::Lbrack &&
                t2 != TT::Assign && t2 != TT::PlusAssign && t2 != TT::MinusAssign &&
                t2 != TT::StarAssign && t2 != TT::SlashAssign && t2 != TT::PercentAssign &&
                t2 != TT::AmpAssign && t2 != TT::PipeAssign && t2 != TT::CaretAssign &&
                t2 != TT::ShlAssign && t2 != TT::ShrAssign) {
                return parsePaperTanya();
            }
        }
        if (t == TT::Ident && (tok.text == "ubah" || tok.text == "ganti") &&
            peek(1).type == TT::Ident &&
            (peek(2).type == TT::Assign || isIdent2("jadi", "menjadi", 2))) {
            return parsePaperUbah();
        }
        if (t == TT::Ident && (tok.text == "tambah" || tok.text == "kurangi") &&
            peek(1).type == TT::Ident && isIdent("dengan", 2)) {
            return parsePaperCompound();
        }
        // Output tanpa kurung dicek SEBELUM `adalah`/`jadi` (agar `tulis adalah(h, Hewan)` aman!)
        if (t == TT::Ident &&
            (tok.text == "tulis" || tok.text == "ucapkan" || tok.text == "bilang" ||
             tok.text == "cetak" || tok.text == "tampilkan")) {
            TT nxt = peek(1).type;
            // 'tulis [1]' mencetak daftar, 'tulis[1]' mengambil indeks.
            bool indexed = nxt == TT::Lbrack && peek(1).col == tok.col + static_cast<int>(tok.text.size());
            if (nxt != TT::Lparen && nxt != TT::Dot && !indexed &&
                nxt != TT::Assign && nxt != TT::PlusAssign && nxt != TT::MinusAssign &&
                nxt != TT::StarAssign && nxt != TT::SlashAssign && nxt != TT::PercentAssign &&
                nxt != TT::AmpAssign && nxt != TT::PipeAssign && nxt != TT::CaretAssign &&
                nxt != TT::ShlAssign && nxt != TT::ShrAssign &&
                nxt != TT::PlusPlus && nxt != TT::MinusMinus && nxt != TT::Arrow &&
                nxt != TT::Newline && nxt != TT::Semi && nxt != TT::Rbrace &&
                nxt != TT::Eof && nxt != TT::Else && nxt != TT::Catch) {
                advance();
                auto args = parseInlineArgs();
                auto callee = std::make_shared<Expr>();
                callee->kind = ExprKind::Var;
                callee->name = tok.text;
                callee->line = tok.line; callee->col = tok.col;
                auto call = std::make_shared<Expr>();
                call->kind = ExprKind::Call;
                call->left = callee;
                call->args = std::move(args);
                call->line = tok.line; call->col = tok.col;
                auto st = std::make_shared<Stmt>();
                st->kind = StmtKind::ExprStmt;
                st->value = call;
                st->line = tok.line; st->col = tok.col;
                return st;
            }
        }
        if (t == TT::Ident && isIdent2("adalah", "itu", 1) &&
            !(peek(1).text == "adalah" && peek(2).type == TT::Lparen)) {
            return parsePaperAdalah();
        }
        if (t == TT::Ident && isIdent2("jadi", "menjadi", 1)) {
            return parsePaperJadi();
        }
        if (t == TT::Import) return parseImport();
        if (t == TT::Gunakan) return parseUse();
        if (t == TT::Jalankan) {
            if (peek(1).type == TT::Latar ||
                (peek(1).type == TT::Newline && peek(2).type == TT::Latar)) {
                throw NeedsPythonFallback("konkurensi 'jalankan latar'");
            }
            advance();
            Token fnTok = expect(TT::Ident, "Diharapkan 'latar' atau nama tugas setelah 'jalankan'");
            if (check(TT::Lparen)) {
                --pos_;
                auto expr = parseExpression();
                auto st = std::make_shared<Stmt>();
                st->kind = StmtKind::ExprStmt;
                st->value = expr;
                st->line = tok.line; st->col = tok.col;
                return st;
            }
            auto args = parseInlineArgs();
            auto callee = std::make_shared<Expr>();
            callee->kind = ExprKind::Var;
            callee->name = fnTok.text;
            callee->line = fnTok.line; callee->col = fnTok.col;
            auto call = std::make_shared<Expr>();
            call->kind = ExprKind::Call;
            call->left = callee;
            call->args = std::move(args);
            call->line = tok.line; call->col = tok.col;
            auto st = std::make_shared<Stmt>();
            st->kind = StmtKind::ExprStmt;
            st->value = call;
            st->line = tok.line; st->col = tok.col;
            return st;
        }
        if (t == TT::Lbrace) {
            auto st = std::make_shared<Stmt>();
            st->kind = StmtKind::Block;
            st->line = tok.line; st->col = tok.col;
            st->body = parseBlock();
            return st;
        }
        auto expr = parseExpression();
        auto st = std::make_shared<Stmt>();
        st->kind = StmtKind::ExprStmt;
        st->value = expr;
        st->line = expr->line; st->col = expr->col;
        return st;
    }

    StmtP parseLetDecl() {
        Token first = cur();
        bool isConst = false;
        while (check(TT::Let) || check(TT::Const) || check(TT::Reaktif) || check(TT::Kekal)) {
            TT k = advance().type;
            if (k == TT::Const) isConst = true;
            else if (k == TT::Reaktif) throw NeedsPythonFallback("variabel 'reaktif'");
            else if (k == TT::Kekal) throw NeedsPythonFallback("variabel 'kekal'");
        }
        Token nameTok = expect(TT::Ident, "Diharapkan nama variabel");
        std::string typeName = parseOptionalType();
        ExprP val;
        if (match(TT::Assign)) {
            skipNewlines();
            val = parseExpression();
        } else if (isIdent2("adalah", "itu")) {
            advance();
            skipNewlines();
            val = parseExpression();
        }
        auto st = std::make_shared<Stmt>();
        st->kind = isConst ? StmtKind::Const : StmtKind::Let;
        st->isConst = isConst;
        st->name = nameTok.text;
        st->typeName = typeName;
        st->value = val;
        st->line = first.line; st->col = first.col;
        return st;
    }

    StmtP parsePaperSimpan() {
        Token first = advance(); // simpan
        Token nameTok = expect(TT::Ident, "Diharapkan nama variabel setelah 'simpan'");
        std::string typeName = parseOptionalType();
        ExprP val;
        if (match(TT::Assign)) {
            skipNewlines();
            val = parseExpression();
        } else if (isIdent2("adalah", "itu")) {
            advance();
            skipNewlines();
            val = parseExpression();
        }
        auto st = std::make_shared<Stmt>();
        st->kind = StmtKind::Let;
        st->name = nameTok.text;
        st->typeName = typeName;
        st->value = val;
        st->line = first.line; st->col = first.col;
        return st;
    }

    StmtP parsePaperAdalah() {
        Token nameTok = advance();
        advance(); // adalah / itu
        skipNewlines();
        ExprP val = parseExpression();
        auto st = std::make_shared<Stmt>();
        st->kind = StmtKind::Let;
        st->name = nameTok.text;
        st->value = val;
        st->line = nameTok.line; st->col = nameTok.col;
        return st;
    }

    StmtP parsePaperTanya() {
        Token first = advance(); // tanya
        Token varTok = expect(TT::Ident, "Diharapkan nama variabel setelah 'tanya'");
        std::vector<ExprP> args;
        if (!checkAny({TT::Newline, TT::Semi, TT::Rbrace, TT::Eof, TT::Else, TT::Catch})) {
            args.push_back(parseExpression());
        }
        auto callee = std::make_shared<Expr>();
        callee->kind = ExprKind::Var;
        callee->name = "masukan";
        callee->line = first.line; callee->col = first.col;
        auto call = std::make_shared<Expr>();
        call->kind = ExprKind::Call;
        call->left = callee;
        call->args = std::move(args);
        call->line = first.line; call->col = first.col;
        auto st = std::make_shared<Stmt>();
        st->kind = StmtKind::Let;
        st->name = varTok.text;
        st->value = call;
        st->line = first.line; st->col = first.col;
        return st;
    }

    StmtP parsePaperUbah() {
        Token first = advance(); // ubah / ganti
        Token varTok = expect(TT::Ident, "Diharapkan nama variabel yang ingin diubah");
        if (match(TT::Assign)) {
        } else if (isIdent2("jadi", "menjadi")) {
            advance();
        }
        skipNewlines();
        ExprP val = parseExpression();
        auto target = std::make_shared<Expr>();
        target->kind = ExprKind::Var;
        target->name = varTok.text;
        target->line = varTok.line; target->col = varTok.col;
        auto assign = std::make_shared<Expr>();
        assign->kind = ExprKind::Assign;
        assign->name = "=";
        assign->left = target;
        assign->right = val;
        assign->line = first.line; assign->col = first.col;
        auto st = std::make_shared<Stmt>();
        st->kind = StmtKind::ExprStmt;
        st->value = assign;
        st->line = first.line; st->col = first.col;
        return st;
    }

    StmtP parsePaperJadi() {
        Token varTok = advance();
        advance(); // jadi / menjadi
        skipNewlines();
        ExprP val = parseExpression();
        auto target = std::make_shared<Expr>();
        target->kind = ExprKind::Var;
        target->name = varTok.text;
        target->line = varTok.line; target->col = varTok.col;
        auto assign = std::make_shared<Expr>();
        assign->kind = ExprKind::Assign;
        assign->name = "=";
        assign->left = target;
        assign->right = val;
        assign->line = varTok.line; assign->col = varTok.col;
        auto st = std::make_shared<Stmt>();
        st->kind = StmtKind::ExprStmt;
        st->value = assign;
        st->line = varTok.line; st->col = varTok.col;
        return st;
    }

    StmtP parsePaperCompound() {
        Token opTok = advance(); // tambah / kurangi
        std::string op = (opTok.text == "tambah") ? "+=" : "-=";
        Token varTok = expect(TT::Ident, "Diharapkan nama variabel");
        advance(); // dengan
        skipNewlines();
        ExprP val = parseExpression();
        auto target = std::make_shared<Expr>();
        target->kind = ExprKind::Var;
        target->name = varTok.text;
        target->line = varTok.line; target->col = varTok.col;
        auto assign = std::make_shared<Expr>();
        assign->kind = ExprKind::Assign;
        assign->name = op;
        assign->left = target;
        assign->right = val;
        assign->line = opTok.line; assign->col = opTok.col;
        auto st = std::make_shared<Stmt>();
        st->kind = StmtKind::ExprStmt;
        st->value = assign;
        st->line = opTok.line; st->col = opTok.col;
        return st;
    }

    StmtP parseRangeLoopTail(const Token& tok, const std::string& varName) {
        expect(TT::In, "Diharapkan 'dari' pada perulangan rentang (contoh: hitung i dari 1 sampai 5)");
        skipNewlines();
        ExprP start = parseExpression();
        ExprP end;
        if (match(TT::DotDot)) {
            skipNewlines();
            end = parseExpression();
        } else if (isIdent2("sampai", "hingga")) {
            advance();
            skipNewlines();
            end = parseExpression();
        } else {
            fail("Diharapkan kata 'sampai' atau '..' pada perulangan rentang (contoh: hitung i dari 1 sampai 5)");
        }
        ExprP step;
        if (isIdent2("langkah", "loncat")) {
            advance();
            skipNewlines();
            step = parseExpression();
        }
        bool hasMaka = false;
        if (isIdent2("maka", "lakukan")) {
            advance();
            hasMaka = true;
        }
        std::vector<StmtP> body;
        size_t save = pos_;
        skipNewlines();
        if (check(TT::Lbrace)) {
            body = parseBlock();
        } else {
            pos_ = save;
            if (hasMaka && !checkAny({TT::Newline, TT::Semi, TT::Eof})) {
                body.push_back(parseStatement());
            } else {
                body = parsePaperBlock(tok, "hitung");
            }
        }
        auto st = std::make_shared<Stmt>();
        st->kind = StmtKind::ForRange;
        st->name = varName;
        st->value = start;
        st->rangeEnd = end;
        st->rangeStep = step;
        st->body = std::move(body);
        st->line = tok.line; st->col = tok.col;
        return st;
    }

    StmtP parseHitung() {
        Token tok = advance(); // hitung
        std::string varName = "angka";
        if (!check(TT::In)) {
            varName = expect(TT::Ident, "Diharapkan nama variabel hitungan (contoh: hitung i dari 1 sampai 5)").text;
        }
        return parseRangeLoopTail(tok, varName);
    }

    std::vector<ParamSpec> parseParamsList() {
        expect(TT::Lparen, "Diharapkan '(' untuk daftar parameter");
        std::vector<ParamSpec> params;
        skipNewlines();
        if (!check(TT::Rparen)) {
            bool sawDefault = false;
            do {
                skipNewlines();
                if (check(TT::Rparen)) break;
                Token pt = expect(TT::Ident, "Diharapkan nama parameter");
                std::string ptype = parseOptionalType();
                ExprP defExpr;
                if (match(TT::Assign)) {
                    sawDefault = true;
                    skipNewlines();
                    defExpr = parseExpression();
                } else if (sawDefault) {
                    fail("Parameter wajib '" + pt.text + "' tidak boleh muncul setelah parameter default", &pt);
                }
                params.push_back({pt.text, ptype, defExpr});
                skipNewlines();
            } while (match(TT::Comma));
        }
        skipNewlines();
        expect(TT::Rparen, "Diharapkan ')' setelah parameter");
        return params;
    }

    void parseContracts(ExprP& syarat, ExprP& jamin) {
        size_t save = pos_;
        skipNewlines();
        if (match(TT::Syarat)) {
            skipNewlines();
            syarat = parseExpression();
            save = pos_;
            skipNewlines();
        }
        if (match(TT::Jamin)) {
            skipNewlines();
            jamin = parseExpression();
        } else if (!syarat) {
            pos_ = save;
        }
    }

    // Pekerja asinkron mandiri hanya membaca parameter skalar, variabel
    // lokal dan modul statis. Tolak penangkapan sel global sebelum eksekusi.
    static void cekAsinkron(const Stmt& fn) {
        auto tolak = [] { throw NeedsPythonFallback("tugas asinkron dengan penangkapan atau efek bersama"); };
        if (fn.syarat || fn.jamin) tolak();
        std::unordered_set<std::string> lokal;
        for (const auto& p : fn.params) {
            if (p.defaultExpr) tolak();
            lokal.insert(p.name);
        }
        auto periksa = [&](auto&& self, const ExprP& e) -> void {
            if (!e) return;
            switch (e->kind) {
                case ExprKind::NumInt: case ExprKind::NumFloat:
                case ExprKind::BoolLit: case ExprKind::NullLit: return;
                case ExprKind::StrLit:
                    for (const auto& p : e->parts) if (p.isExpr) self(self,p.expr);
                    return;
                case ExprKind::ListLit:
                    for(const auto& x:e->args) self(self,x);
                    return;
                case ExprKind::Var:
                    if (!lokal.count(e->name)) tolak();
                    return;
                case ExprKind::Assign: case ExprKind::Update:
                    if (e->left->kind != ExprKind::Var || !lokal.count(e->left->name)) tolak();
                    self(self,e->right); return;
                case ExprKind::Unary: case ExprKind::Binary: case ExprKind::Logical:
                case ExprKind::Ternary:
                    self(self,e->left); self(self,e->right); self(self,e->third); return;
                case ExprKind::Call: {
                    auto m=e->left;
                    if (m->kind != ExprKind::Member || m->left->kind != ExprKind::Var) tolak();
                    auto nama = m->left->name + "." + m->name;
                    if (nama!="Tampilan.teksAman" && nama!="Tampilan.dokumen" && nama!="Tampilan.elemen" &&
                        nama!="Akal.klasifikasi" && nama!="Waktu.tidurAsinkron" && nama!="Waktu.tidur" &&
                        nama!="Berkas.bacaTeksAsinkron" && nama!="Waktu.ms") tolak();
                    for (const auto& arg : e->args) self(self,arg);
                    return;
                }
                default: tolak();
            }
        };
        auto blok = [&](auto&& self, const std::vector<StmtP>& isi) -> void {
            auto luar=lokal;
            for (const auto& s:isi) {
                periksa(periksa,s->value);
                switch (s->kind) {
                    case StmtKind::Let: case StmtKind::Const: lokal.insert(s->name); break;
                    case StmtKind::Return: case StmtKind::ExprStmt: break;
                    case StmtKind::If: case StmtKind::While:
                        self(self,s->body); self(self,s->elseBody); break;
                    default: tolak();
                }
            }
            lokal=std::move(luar);
        };
        blok(blok,fn.body);
    }

    StmtP parseFnDecl() {
        Token tok = advance(); // tugas / fn
        Token nameTok = expect(TT::Ident, "Diharapkan nama fungsi");
        if (check(TT::Lt)) {
            throw NeedsPythonFallback("parameter tipe generik '<T>' pada tugas '" + nameTok.text + "'");
        }
        std::vector<ParamSpec> params;
        if (check(TT::Lparen)) {
            params = parseParamsList();
        }
        std::string retType = parseOptionalType();
        ExprP syarat, jamin;
        parseContracts(syarat, jamin);

        auto st = std::make_shared<Stmt>();
        st->kind = StmtKind::FnDecl;
        st->name = nameTok.text;
        st->params = std::move(params);
        st->typeName = retType;
        st->syarat = syarat;
        st->jamin = jamin;
        st->line = tok.line; st->col = tok.col;

        size_t save = pos_;
        skipNewlines();
        if (match(TT::Arrow)) {
            skipNewlines();
            ExprP expr = parseExpression();
            auto ret = std::make_shared<Stmt>();
            ret->kind = StmtKind::Return;
            ret->value = expr;
            ret->line = expr->line; ret->col = expr->col;
            st->body.push_back(ret);
            return st;
        }
        if (check(TT::Lbrace)) {
            st->body = parseBlock();
            return st;
        }
        pos_ = save;
        if (isIdent2("maka", "lakukan")) advance();
        st->body = parsePaperBlock(tok, "tugas " + nameTok.text);
        return st;
    }

    StmtP parseClassDecl() {
        Token tok = advance(); // kelas / class
        Token nameTok = expect(TT::Ident, "Diharapkan nama kelas setelah 'kelas'");
        if (check(TT::Lt)) {
            throw NeedsPythonFallback("parameter tipe generik '<T>' pada kelas '" + nameTok.text + "'");
        }
        std::string parentName;
        if (isIdent2("warisi", "extends")) {
            advance();
            Token p1 = expect(TT::Ident, "Diharapkan nama kelas induk setelah 'warisi'");
            parentName = p1.text;
            if (match(TT::Dot)) {
                Token p2 = expect(TT::Ident, "Diharapkan nama kelas induk setelah '.'");
                parentName += "." + p2.text;
            }
        }
        auto st = std::make_shared<Stmt>();
        st->kind = StmtKind::ClassDecl;
        st->name = nameTok.text;
        st->parentName = parentName;
        st->line = tok.line; st->col = tok.col;

        size_t save = pos_;
        skipNewlines();
        bool useBraces = match(TT::Lbrace);
        if (!useBraces) {
            pos_ = save;
            ++paperDepth_;
        }
        try {
            skipSeparators();
            while (useBraces ? (!check(TT::Rbrace) && !atEnd())
                             : !isPaperCloser(false, false, true)) {
                if (check(TT::Izin)) throw NeedsPythonFallback("izin(...) pada method kelas");
                if (check(TT::Async)) throw NeedsPythonFallback("method 'asinkron' pada kelas");
                if (check(TT::Fn)) {
                    st->methods.push_back(parseFnDecl());
                } else if (check(TT::Let) || check(TT::Const)) {
                    st->fields.push_back(parseLetDecl());
                } else if (isIdent("simpan") && peek(1).type == TT::Ident) {
                    st->fields.push_back(parsePaperSimpan());
                } else if (check(TT::Ident) && isIdent2("adalah", "itu", 1)) {
                    st->fields.push_back(parsePaperAdalah());
                } else {
                    fail("Di dalam kelas hanya boleh deklarasi field ('buat'/'tetap') atau metode ('tugas')");
                }
                skipSeparators();
            }
        } catch (...) {
            if (!useBraces) --paperDepth_;
            throw;
        }
        if (useBraces) {
            expect(TT::Rbrace, "Diharapkan '}' untuk menutup kelas '" + nameTok.text + "'");
        } else {
            --paperDepth_;
            if (isIdent2("selesai", "akhir")) {
                advance();
            } else {
                fail("Kelas '" + nameTok.text + "' yang dimulai di baris " +
                     std::to_string(tok.line) + " belum ditutup — tambahkan kata 'selesai'");
            }
        }
        return st;
    }

    StmtP parseImport() {
        Token tok = advance(); // impor / import
        Token pathTok = expect(TT::Str, "Diharapkan path string setelah 'impor'");
        if (!pathTok.isRaw && pathTok.text.find("${") != std::string::npos) {
            fail("Path import tidak boleh memakai interpolasi ${...}", &pathTok);
        }
        std::string alias;
        if (match(TT::As)) {
            alias = expect(TT::Ident, "Diharapkan alias setelah 'sebagai'").text;
        }
        auto st = std::make_shared<Stmt>();
        st->kind = StmtKind::Import;
        st->isUsePkg = false;
        st->importPath = pathTok.isRaw ? pathTok.text : unescape(pathTok.text);
        st->name = alias;
        st->line = tok.line; st->col = tok.col;
        return st;
    }

    StmtP parseUse() {
        Token tok = advance(); // gunakan
        match(TT::Paket);
        std::string target;
        if (check(TT::Str)) {
            Token pt = advance();
            target = pt.isRaw ? pt.text : unescape(pt.text);
        } else if (check(TT::Ident)) {
            target = advance().text;
        } else {
            fail("Diharapkan nama paket atau path setelah 'gunakan'");
        }
        std::string alias;
        if (match(TT::As)) {
            alias = expect(TT::Ident, "Diharapkan alias setelah 'sebagai'").text;
        }
        auto st = std::make_shared<Stmt>();
        st->kind = StmtKind::Import;
        st->isUsePkg = true;
        st->importPath = target;
        st->name = alias;
        st->line = tok.line; st->col = tok.col;
        return st;
    }

    StmtP parseIf(bool paperChained) {
        Token tok = advance(); // jika / if
        skipNewlines();
        bool prevStop = stopOnMaka_;
        stopOnMaka_ = true;
        ExprP cond;
        try {
            cond = parseExpression();
        } catch (...) {
            stopOnMaka_ = prevStop;
            throw;
        }
        stopOnMaka_ = prevStop;

        bool hasMaka = false;
        if (isIdent("maka")) {
            advance();
            hasMaka = true;
        }

        // Mode klasik { ... }
        size_t saveB = pos_;
        skipNewlines();
        if (check(TT::Lbrace)) {
            auto st = std::make_shared<Stmt>();
            st->kind = StmtKind::If;
            st->line = tok.line; st->col = tok.col;
            st->value = cond;
            st->body = parseBlock();
            size_t save = pos_;
            skipNewlines();
            if (match(TT::Else)) {
                skipNewlines();
                if (check(TT::If)) {
                    st->elseBody.push_back(parseIf(false));
                } else {
                    st->elseBody = parseBlock();
                }
            } else {
                pos_ = save;
            }
            return st;
        }
        pos_ = saveB;

        // Mode 1-baris ramah kertas: `jika hujan maka tulis "ya" [selainnya tulis "tidak"]`
        if (!paperChained && hasMaka && !checkAny({TT::Newline, TT::Semi, TT::Eof})) {
            auto st = std::make_shared<Stmt>();
            st->kind = StmtKind::If;
            st->line = tok.line; st->col = tok.col;
            st->value = cond;
            st->body.push_back(parseStatement());
            if (match(TT::Else)) {
                if (check(TT::If)) {
                    st->elseBody.push_back(parseIf(false));
                } else {
                    if (isIdent("maka")) advance();
                    st->elseBody.push_back(parseStatement());
                }
            }
            return st;
        }

        // Mode multi-baris ramah kertas
        auto st = std::make_shared<Stmt>();
        st->kind = StmtKind::If;
        st->line = tok.line; st->col = tok.col;
        st->value = cond;
        st->body = parsePaperBlock(tok, "jika", true, false, false);
        if (match(TT::Else)) {
            if (check(TT::If)) {
                st->elseBody.push_back(parseIf(true));
            } else {
                if (isIdent("maka")) advance();
                st->elseBody = parsePaperBlock(tok, "selainnya", false, false, true);
            }
        } else {
            if (isIdent2("selesai", "akhir") &&
                (peek(1).type == TT::Newline || peek(1).type == TT::Semi ||
                 peek(1).type == TT::Eof || peek(1).type == TT::Rbrace)) {
                advance();
            } else {
                std::string lbl = paperChained ? "selain jika" : "jika";
                fail("Blok '" + lbl + "' yang dimulai di baris " +
                     std::to_string(tok.line) + " belum ditutup — tambahkan kata 'selesai' di akhirnya");
            }
        }
        return st;
    }

    StmtP parseWhile() {
        Token tok = advance();
        skipNewlines();
        bool prevStop = stopOnMaka_;
        stopOnMaka_ = true;
        ExprP cond;
        try {
            cond = parseExpression();
        } catch (...) {
            stopOnMaka_ = prevStop;
            throw;
        }
        stopOnMaka_ = prevStop;

        bool hasMaka = false;
        if (isIdent2("maka", "lakukan")) {
            advance();
            hasMaka = true;
        }
        std::vector<StmtP> body;
        size_t save = pos_;
        skipNewlines();
        if (check(TT::Lbrace)) {
            body = parseBlock();
        } else {
            pos_ = save;
            if (hasMaka && !checkAny({TT::Newline, TT::Semi, TT::Eof})) {
                body.push_back(parseStatement());
            } else {
                body = parsePaperBlock(tok, "selama");
            }
        }
        auto st = std::make_shared<Stmt>();
        st->kind = StmtKind::While;
        st->value = cond;
        st->body = std::move(body);
        st->line = tok.line; st->col = tok.col;
        return st;
    }

    StmtP parseRepeat() {
        Token tok = advance(); // ulangi
        skipNewlines();
        ExprP count = parseExpression();
        skipNewlines();
        expect(TT::Kali, "Diharapkan 'kali' setelah jumlah ulangan (contoh: ulangi 10 kali)");
        std::vector<StmtP> body;
        size_t save = pos_;
        skipNewlines();
        if (check(TT::Lbrace)) {
            body = parseBlock();
        } else {
            pos_ = save;
            if (!checkAny({TT::Newline, TT::Semi, TT::Eof})) {
                body.push_back(parseStatement());
            } else {
                body = parsePaperBlock(tok, "ulangi");
            }
        }
        auto st = std::make_shared<Stmt>();
        st->kind = StmtKind::Repeat;
        st->value = count;
        st->body = std::move(body);
        st->line = tok.line; st->col = tok.col;
        return st;
    }

    StmtP parseTry() {
        Token tok = advance(); // coba
        size_t save = pos_;
        skipNewlines();
        if (check(TT::Lbrace)) {
            auto body = parseBlock();
            skipNewlines();
            expect(TT::Catch, "Diharapkan 'tangkap' setelah blok coba");
            skipNewlines();
            std::string cvar;
            if (check(TT::Ident)) cvar = advance().text;
            skipNewlines();
            auto cbody = parseBlock();
            auto st = std::make_shared<Stmt>();
            st->kind = StmtKind::Try;
            st->name = cvar;
            st->body = std::move(body);
            st->elseBody = std::move(cbody);
            st->line = tok.line; st->col = tok.col;
            return st;
        }
        pos_ = save;
        auto body = parsePaperBlock(tok, "coba", false, true, false);
        expect(TT::Catch, "Diharapkan 'tangkap' setelah blok 'coba'");
        std::string cvar;
        if (check(TT::Ident) && !isIdentAny({"maka", "selesai", "akhir"})) {
            cvar = advance().text;
        }
        if (isIdent("maka")) advance();
        auto cbody = parsePaperBlock(tok, "tangkap");
        auto st = std::make_shared<Stmt>();
        st->kind = StmtKind::Try;
        st->name = cvar;
        st->body = std::move(body);
        st->elseBody = std::move(cbody);
        st->line = tok.line; st->col = tok.col;
        return st;
    }

    StmtP parseFor() {
        Token tok = advance(); // untuk / for
        skipNewlines();
        if (match(TT::Setiap)) {
            skipNewlines();
            Token varTok = expect(TT::Ident, "Diharapkan nama variabel setelah 'setiap'");
            expect(TT::In, "Diharapkan 'dari' pada untuk-setiap (contoh: untuk setiap item dari keranjang)");
            skipNewlines();
            ExprP iter = parseExpression();
            bool hasMaka = false;
            if (isIdent2("maka", "lakukan")) { advance(); hasMaka = true; }
            std::vector<StmtP> body;
            size_t save = pos_;
            skipNewlines();
            if (check(TT::Lbrace)) {
                body = parseBlock();
            } else {
                pos_ = save;
                if (hasMaka && !checkAny({TT::Newline, TT::Semi, TT::Eof})) {
                    body.push_back(parseStatement());
                } else {
                    body = parsePaperBlock(tok, "untuk setiap");
                }
            }
            auto st = std::make_shared<Stmt>();
            st->kind = StmtKind::ForIn;
            st->name = varTok.text;
            st->value = iter;
            st->body = std::move(body);
            st->line = tok.line; st->col = tok.col;
            return st;
        }
        if (check(TT::Lparen)) {
            size_t save = pos_;
            advance();
            skipNewlines();
            if (check(TT::Ident) && peek(1).type == TT::In) {
                Token varTok = advance();
                advance(); // IN
                skipNewlines();
                ExprP iter = parseExpression();
                skipNewlines();
                expect(TT::Rparen, "Diharapkan ')' setelah for-in");
                skipNewlines();
                auto body = parseBlock();
                auto st = std::make_shared<Stmt>();
                st->kind = StmtKind::ForIn;
                st->name = varTok.text;
                st->value = iter;
                st->body = std::move(body);
                st->line = tok.line; st->col = tok.col;
                return st;
            }
            // Gaya C: for (init; cond; step) { ... }
            pos_ = save;
            advance(); // (
            skipNewlines();
            StmtP init;
            if (!check(TT::Semi)) {
                if (check(TT::Let) || check(TT::Const)) {
                    init = parseLetDecl();
                } else {
                    auto ie = parseExpression();
                    init = std::make_shared<Stmt>();
                    init->kind = StmtKind::ExprStmt;
                    init->value = ie;
                    init->line = ie->line; init->col = ie->col;
                }
            }
            expect(TT::Semi, "Diharapkan ';' setelah inisialisasi for");
            skipNewlines();
            ExprP cond;
            if (!check(TT::Semi)) cond = parseExpression();
            expect(TT::Semi, "Diharapkan ';' setelah kondisi for");
            skipNewlines();
            ExprP step;
            if (!check(TT::Rparen)) step = parseExpression();
            skipNewlines();
            expect(TT::Rparen, "Diharapkan ')' setelah header for");
            skipNewlines();
            auto body = parseBlock();
            auto st = std::make_shared<Stmt>();
            st->kind = StmtKind::ForC;
            st->forInit = init;
            st->value = cond;
            st->forStep = step;
            st->body = std::move(body);
            st->line = tok.line; st->col = tok.col;
            return st;
        }
        // untuk x dari <expr> [sampai/.. <akhir>] | untuk x dari <koleksi>
        Token varTok = expect(TT::Ident, "Diharapkan nama variabel setelah 'untuk'");
        expect(TT::In, "Diharapkan 'dari' atau 'dalam' setelah nama variabel");
        skipNewlines();
        ExprP first = parseExpression();
        if (check(TT::DotDot) || isIdent2("sampai", "hingga")) {
            if (match(TT::DotDot)) {
            } else {
                advance();
            }
            skipNewlines();
            ExprP end = parseExpression();
            ExprP step;
            if (isIdent2("langkah", "loncat")) {
                advance();
                skipNewlines();
                step = parseExpression();
            }
            bool hasMaka = false;
            if (isIdent2("maka", "lakukan")) { advance(); hasMaka = true; }
            std::vector<StmtP> body;
            size_t save = pos_;
            skipNewlines();
            if (check(TT::Lbrace)) {
                body = parseBlock();
            } else {
                pos_ = save;
                if (hasMaka && !checkAny({TT::Newline, TT::Semi, TT::Eof})) {
                    body.push_back(parseStatement());
                } else {
                    body = parsePaperBlock(tok, "untuk");
                }
            }
            auto st = std::make_shared<Stmt>();
            st->kind = StmtKind::ForRange;
            st->name = varTok.text;
            st->value = first;
            st->rangeEnd = end;
            st->rangeStep = step;
            st->body = std::move(body);
            st->line = tok.line; st->col = tok.col;
            return st;
        }
        bool hasMaka = false;
        if (isIdent2("maka", "lakukan")) { advance(); hasMaka = true; }
        std::vector<StmtP> body;
        size_t save = pos_;
        skipNewlines();
        if (check(TT::Lbrace)) {
            body = parseBlock();
        } else {
            pos_ = save;
            if (hasMaka && !checkAny({TT::Newline, TT::Semi, TT::Eof})) {
                body.push_back(parseStatement());
            } else {
                body = parsePaperBlock(tok, "untuk");
            }
        }
        auto st = std::make_shared<Stmt>();
        st->kind = StmtKind::ForIn;
        st->name = varTok.text;
        st->value = first;
        st->body = std::move(body);
        st->line = tok.line; st->col = tok.col;
        return st;
    }

    // -----------------------------------------------------------------
    // Expressions
    // -----------------------------------------------------------------
    ExprP parseExpression() { return parseAssignment(); }

    ExprP parseAssignment() {
        auto left = parseTernary();
        TT t = cur().type;
        if (t == TT::Assign || t == TT::PlusAssign || t == TT::MinusAssign ||
            t == TT::StarAssign || t == TT::SlashAssign || t == TT::PercentAssign ||
            t == TT::AmpAssign || t == TT::PipeAssign || t == TT::CaretAssign ||
            t == TT::ShlAssign || t == TT::ShrAssign) {
            Token op = advance();
            if (left->kind != ExprKind::Var && left->kind != ExprKind::Index &&
                left->kind != ExprKind::Member) {
                fail("Target penugasan tidak valid", &op);
            }
            skipNewlines();
            auto right = parseAssignment();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::Assign;
            e->name = op.text;
            e->left = left;
            e->right = right;
            e->line = op.line; e->col = op.col;
            return e;
        }
        return left;
    }

    ExprP parseTernary() {
        auto cond = parseCoalesce();
        if (match(TT::Question)) {
            Token q = prev();
            skipNewlines();
            auto thenE = parseExpression();
            skipNewlines();
            expect(TT::Colon, "Diharapkan ':' pada operator ternary (? :)");
            skipNewlines();
            auto elseE = parseTernary();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::Ternary;
            e->left = cond;
            e->right = thenE;
            e->third = elseE;
            e->line = q.line; e->col = q.col;
            return e;
        }
        return cond;
    }

    ExprP parseCoalesce() {
        auto left = parseOr();
        while (check(TT::Coalesce) || isIdent("jikaKosong")) {
            Token op = advance();
            skipNewlines();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::Logical;
            e->name = "??";
            e->left = left;
            e->right = parseOr();
            e->line = op.line; e->col = op.col;
            left = e;
        }
        return left;
    }

    ExprP parseOr() {
        auto left = parseAnd();
        while (check(TT::Or)) {
            Token op = advance();
            skipNewlines();
            auto right = parseAnd();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::Logical;
            e->name = "||";
            e->left = left;
            e->right = right;
            e->line = op.line; e->col = op.col;
            left = e;
        }
        return left;
    }

    ExprP parseAnd() {
        auto left = parseEquality();
        while (check(TT::And)) {
            Token op = advance();
            skipNewlines();
            auto right = parseEquality();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::Logical;
            e->name = "&&";
            e->left = left;
            e->right = right;
            e->line = op.line; e->col = op.col;
            left = e;
        }
        return left;
    }

    ExprP parseEquality() {
        auto left = parseComparison();
        while (true) {
            if (check(TT::Eq) || check(TT::Ne)) {
                Token op = advance();
                skipNewlines();
                auto right = parseComparison();
                auto e = std::make_shared<Expr>();
                e->kind = ExprKind::Binary;
                e->name = (op.type == TT::Eq) ? "==" : "!=";
                e->left = left; e->right = right;
                e->line = op.line; e->col = op.col;
                left = e;
                continue;
            }
            // Gaya Kertas: `sama dengan` -> ==
            if (isIdent("sama") && isIdent("dengan", 1)) {
                Token op = advance();
                advance();
                skipNewlines();
                auto right = parseComparison();
                auto e = std::make_shared<Expr>();
                e->kind = ExprKind::Binary;
                e->name = "==";
                e->left = left; e->right = right;
                e->line = op.line; e->col = op.col;
                left = e;
                continue;
            }
            // Gaya Kertas: `tidak sama dengan` / `bukan sama dengan` -> !=
            if ((isIdent("tidak") || check(TT::Not)) &&
                isIdent("sama", 1) && isIdent("dengan", 2)) {
                Token op = advance();
                advance(); advance();
                skipNewlines();
                auto right = parseComparison();
                auto e = std::make_shared<Expr>();
                e->kind = ExprKind::Binary;
                e->name = "!=";
                e->left = left; e->right = right;
                e->line = op.line; e->col = op.col;
                left = e;
                continue;
            }
            break;
        }
        return left;
    }

    ExprP parseComparison() {
        auto left = parseBitOr();
        while (true) {
            if (checkAny({TT::Lt, TT::Le, TT::Gt, TT::Ge, TT::In})) {
                Token op = advance();
                skipNewlines();
                auto right = parseBitOr();
                auto e = std::make_shared<Expr>();
                e->kind = ExprKind::Binary;
                switch (op.type) {
                    case TT::Lt: e->name = "<"; break;
                    case TT::Le: e->name = "<="; break;
                    case TT::Gt: e->name = ">"; break;
                    case TT::Ge: e->name = ">="; break;
                    default: e->name = "in"; break;
                }
                e->left = left; e->right = right;
                e->line = op.line; e->col = op.col;
                left = e;
                continue;
            }
            // Gaya Kertas: lebih besar [atau] sama dengan (>=)
            if (isIdent("lebih") && isIdent("besar", 1)) {
                Token op = cur();
                if (peek(2).type == TT::Or && isIdent("sama", 3) && isIdent("dengan", 4)) {
                    advance(); advance(); advance(); advance(); advance();
                    skipNewlines();
                    auto e = std::make_shared<Expr>();
                    e->kind = ExprKind::Binary; e->name = ">=";
                    e->left = left; e->right = parseBitOr();
                    e->line = op.line; e->col = op.col;
                    left = e; continue;
                }
                if (isIdent("sama", 2) && isIdent("dengan", 3)) {
                    advance(); advance(); advance(); advance();
                    skipNewlines();
                    auto e = std::make_shared<Expr>();
                    e->kind = ExprKind::Binary; e->name = ">=";
                    e->left = left; e->right = parseBitOr();
                    e->line = op.line; e->col = op.col;
                    left = e; continue;
                }
                if (peek(2).type == TT::In) {
                    advance(); advance(); advance();
                    skipNewlines();
                    auto e = std::make_shared<Expr>();
                    e->kind = ExprKind::Binary; e->name = ">";
                    e->left = left; e->right = parseBitOr();
                    e->line = op.line; e->col = op.col;
                    left = e; continue;
                }
            }
            // Gaya Kertas: lebih kecil [atau] sama dengan (<=) / lebih kecil dari (<)
            if (isIdent("lebih") && isIdent("kecil", 1)) {
                Token op = cur();
                if (peek(2).type == TT::Or && isIdent("sama", 3) && isIdent("dengan", 4)) {
                    advance(); advance(); advance(); advance(); advance();
                    skipNewlines();
                    auto e = std::make_shared<Expr>();
                    e->kind = ExprKind::Binary; e->name = "<=";
                    e->left = left; e->right = parseBitOr();
                    e->line = op.line; e->col = op.col;
                    left = e; continue;
                }
                if (isIdent("sama", 2) && isIdent("dengan", 3)) {
                    advance(); advance(); advance(); advance();
                    skipNewlines();
                    auto e = std::make_shared<Expr>();
                    e->kind = ExprKind::Binary; e->name = "<=";
                    e->left = left; e->right = parseBitOr();
                    e->line = op.line; e->col = op.col;
                    left = e; continue;
                }
                if (peek(2).type == TT::In) {
                    advance(); advance(); advance();
                    skipNewlines();
                    auto e = std::make_shared<Expr>();
                    e->kind = ExprKind::Binary; e->name = "<";
                    e->left = left; e->right = parseBitOr();
                    e->line = op.line; e->col = op.col;
                    left = e; continue;
                }
            }
            // Gaya Kertas: lebih dari (>) / kurang dari (<)
            if (isIdent("lebih") && peek(1).type == TT::In) {
                Token op = advance(); advance();
                skipNewlines();
                auto e = std::make_shared<Expr>();
                e->kind = ExprKind::Binary; e->name = ">";
                e->left = left; e->right = parseBitOr();
                e->line = op.line; e->col = op.col;
                left = e; continue;
            }
            if (isIdent("kurang") && peek(1).type == TT::In) {
                Token op = advance(); advance();
                skipNewlines();
                auto e = std::make_shared<Expr>();
                e->kind = ExprKind::Binary; e->name = "<";
                e->left = left; e->right = parseBitOr();
                e->line = op.line; e->col = op.col;
                left = e; continue;
            }
            break;
        }
        return left;
    }

    ExprP parseBitOr() {
        auto left = parseBitXor();
        while (check(TT::Pipe)) {
            Token op = advance();
            skipNewlines();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::Binary;
            e->name = "|";
            e->left = left;
            e->right = parseBitXor();
            e->line = op.line; e->col = op.col;
            left = e;
        }
        return left;
    }

    ExprP parseBitXor() {
        auto left = parseBitAnd();
        while (check(TT::Caret)) {
            Token op = advance();
            skipNewlines();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::Binary;
            e->name = "^";
            e->left = left;
            e->right = parseBitAnd();
            e->line = op.line; e->col = op.col;
            left = e;
        }
        return left;
    }

    ExprP parseBitAnd() {
        auto left = parseShift();
        while (check(TT::Amp)) {
            Token op = advance();
            skipNewlines();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::Binary;
            e->name = "&";
            e->left = left;
            e->right = parseShift();
            e->line = op.line; e->col = op.col;
            left = e;
        }
        return left;
    }

    ExprP parseShift() {
        auto left = parseTerm();
        while (check(TT::Shl) || check(TT::Shr)) {
            Token op = advance();
            skipNewlines();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::Binary;
            e->name = op.text;
            e->left = left;
            e->right = parseTerm();
            e->line = op.line; e->col = op.col;
            left = e;
        }
        return left;
    }

    ExprP parseTerm() {
        auto left = parseFactor();
        while (check(TT::Plus) || check(TT::Minus) ||
               check(TT::WrapPlus) || check(TT::WrapMinus)) {
            Token op = advance();
            skipNewlines();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::Binary;
            e->name = op.text;
            e->left = left;
            e->right = parseFactor();
            e->line = op.line; e->col = op.col;
            left = e;
        }
        return left;
    }

    ExprP parseFactor() {
        auto left = parsePower();
        while (check(TT::Star) || check(TT::Slash) ||
               check(TT::Percent) || check(TT::WrapStar)) {
            Token op = advance();
            skipNewlines();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::Binary;
            e->name = op.text;
            e->left = left;
            e->right = parsePower();
            e->line = op.line; e->col = op.col;
            left = e;
        }
        return left;
    }

    ExprP parsePower() {
        auto left = parseUnary();
        if (check(TT::Power)) {
            Token op = advance();
            skipNewlines();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::Binary;
            e->name = "**";
            e->left = left;
            e->right = parsePower();
            e->line = op.line; e->col = op.col;
            return e;
        }
        return left;
    }

    void validateNonNegatedIntToken(const Token& tok) {
        if (tok.suffix == "i8" && tok.u > 0x7FULL) {
            throw CompileError("Literal bilangan bulat di luar jangkauan tipe 'i8'",
                               tok.line, tok.col, "Error Leksikal", line_at(source_, tok.line));
        }
        if (tok.suffix == "i16" && tok.u > 0x7FFFULL) {
            throw CompileError("Literal bilangan bulat di luar jangkauan tipe 'i16'",
                               tok.line, tok.col, "Error Leksikal", line_at(source_, tok.line));
        }
        if (tok.suffix == "i32" && tok.u > 0x7FFFFFFFULL) {
            throw CompileError("Literal bilangan bulat di luar jangkauan tipe 'i32'",
                               tok.line, tok.col, "Error Leksikal", line_at(source_, tok.line));
        }
        if ((tok.suffix == "i64" || tok.suffix == "isize") && tok.u > 9223372036854775807ULL) {
            throw CompileError("Literal bilangan bulat di luar jangkauan tipe '" + tok.suffix + "'",
                               tok.line, tok.col, "Error Leksikal", line_at(source_, tok.line));
        }
        if (tok.suffix.empty() && tok.base == 10 && tok.u > 9223372036854775807ULL) {
            throw CompileError(
                "Literal bilangan bulat melebihi batas bertanda 64-bit (INT64_MAX); "
                "tambahkan akhiran u64 untuk nilai tak bertanda",
                tok.line, tok.col, "Error Leksikal", line_at(source_, tok.line));
        }
    }

    ExprP parseUnary() {
        if (check(TT::Await)) {
            auto tok = advance();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::Unary;
            e->line = tok.line; e->col = tok.col; e->name = "tunggu";
            e->left = parseUnary();
            return e;
        }
        if (check(TT::PlusPlus) || check(TT::MinusMinus)) {
            Token op = advance();
            auto target = parseUnary();
            if (target->kind != ExprKind::Var && target->kind != ExprKind::Index &&
                target->kind != ExprKind::Member) {
                fail("Target operator '" + op.text + "' tidak valid", &op);
            }
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::Update;
            e->name = op.text;
            e->left = target;
            e->prefix = true;
            e->line = op.line; e->col = op.col;
            return e;
        }
        if (checkAny({TT::Minus, TT::Plus, TT::Bang, TT::Not, TT::Tilde})) {
            Token op = advance();
            if (op.type == TT::Minus && check(TT::Int)) {
                TT nxt = peek(1).type;
                bool hasPostfix = (nxt == TT::Lparen || nxt == TT::Lbrack || nxt == TT::Dot ||
                                   nxt == TT::PlusPlus || nxt == TT::MinusMinus);
                if (!hasPostfix) {
                    const Token& nt = cur();
                    if (nt.u == 9223372036854775808ULL &&
                        (nt.suffix.empty() || nt.suffix == "i64" || nt.suffix == "isize")) {
                        advance();
                        auto e = std::make_shared<Expr>();
                        e->kind = ExprKind::NumInt;
                        e->i = std::numeric_limits<long long>::min();
                        e->hasHighBit = false;
                        e->line = op.line; e->col = op.col;
                        return e;
                    }
                    if ((nt.suffix == "i8" && nt.u == 0x80ULL) ||
                        (nt.suffix == "i16" && nt.u == 0x8000ULL) ||
                        (nt.suffix == "i32" && nt.u == 0x80000000ULL)) {
                        long long negVal = -static_cast<long long>(nt.u);
                        advance();
                        auto e = std::make_shared<Expr>();
                        e->kind = ExprKind::NumInt;
                        e->i = negVal;
                        e->hasHighBit = false;
                        e->line = op.line; e->col = op.col;
                        return e;
                    }
                }
            }
            auto operand = parseUnary();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::Unary;
            e->name = (op.type == TT::Not || op.type == TT::Bang) ? "!" : op.text;
            e->left = operand;
            e->line = op.line; e->col = op.col;
            return e;
        }
        return parsePostfix();
    }

    ExprP parsePostfix() {
        auto expr = parsePrimary();
        while (true) {
            if (check(TT::Lparen)) {
                Token lp = advance();
                std::vector<ExprP> args;
                skipNewlines();
                if (!check(TT::Rparen)) {
                    do {
                        skipNewlines();
                        if (check(TT::Rparen)) break;
                        args.push_back(parseExpression());
                        skipNewlines();
                    } while (match(TT::Comma));
                }
                skipNewlines();
                expect(TT::Rparen, "Diharapkan ')' untuk menutup argumen panggilan");
                auto call = std::make_shared<Expr>();
                call->kind = ExprKind::Call;
                call->left = expr;
                call->args = std::move(args);
                call->line = lp.line; call->col = lp.col;
                expr = call;
                continue;
            }
            if (check(TT::Lbrack)) {
                Token lb = advance();
                skipNewlines();
                auto idx = parseExpression();
                skipNewlines();
                expect(TT::Rbrack, "Diharapkan ']' untuk menutup indeks");
                auto e = std::make_shared<Expr>();
                e->kind = ExprKind::Index;
                e->left = expr;
                e->right = idx;
                e->line = lb.line; e->col = lb.col;
                expr = e;
                continue;
            }
            if (check(TT::Dot)) {
                Token dot = advance();
                Token mem = cur();
                if (check(TT::Ident) || isKeywordToken(cur().type)) {
                    advance();
                } else {
                    fail("Diharapkan nama anggota setelah '.'", &mem);
                }
                auto e = std::make_shared<Expr>();
                e->kind = ExprKind::Member;
                e->left = expr;
                e->name = mem.text;
                e->line = dot.line; e->col = dot.col;
                expr = e;
                continue;
            }
            if (check(TT::PlusPlus) || check(TT::MinusMinus)) {
                Token op = advance();
                if (expr->kind != ExprKind::Var && expr->kind != ExprKind::Index &&
                    expr->kind != ExprKind::Member) {
                    fail("Target operator '" + op.text + "' tidak valid", &op);
                }
                auto e = std::make_shared<Expr>();
                e->kind = ExprKind::Update;
                e->name = op.text;
                e->left = expr;
                e->prefix = false;
                e->line = op.line; e->col = op.col;
                expr = e;
                continue;
            }
            break;
        }
        return expr;
    }

    bool looksLikeArrowParams() const {
        if (!check(TT::Lparen) || inMatchGuard_) return false;
        size_t i = pos_ + 1;
        int depth = 1;
        while (i < toks_.size() && depth > 0) {
            TT tt = toks_[i].type;
            if (tt == TT::Lparen) ++depth;
            else if (tt == TT::Rparen) --depth;
            ++i;
        }
        if (depth != 0) return false;
        while (i < toks_.size() && toks_[i].type == TT::Newline) ++i;
        return i < toks_.size() && toks_[i].type == TT::Arrow;
    }

    bool looksLikeMapLiteral() const {
        if (!check(TT::Lbrace)) return false;
        size_t i = pos_ + 1;
        while (i < toks_.size() && toks_[i].type == TT::Newline) ++i;
        if (i >= toks_.size()) return false;
        TT t1 = toks_[i].type;
        if (t1 == TT::Rbrace) return false;
        if (t1 == TT::Spread) return true;
        if (t1 == TT::Str || t1 == TT::Int || t1 == TT::Float ||
            t1 == TT::Ident || isKeywordToken(t1)) {
            size_t j = i + 1;
            while (j < toks_.size() && toks_[j].type == TT::Newline) ++j;
            if (j < toks_.size() && toks_[j].type == TT::Colon) return true;
        }
        return false;
    }

    ExprP parseMatchExpr() {
        Token tok = advance(); // cocokkan
        skipNewlines();
        ExprP subject = parseExpression();
        size_t save = pos_;
        skipNewlines();
        bool useBraces = match(TT::Lbrace);
        if (!useBraces) {
            pos_ = save;
            ++paperDepth_;
        }
        auto e = std::make_shared<Expr>();
        e->kind = ExprKind::Match;
        e->left = subject;
        e->line = tok.line; e->col = tok.col;

        try {
            skipSeparators();
            while (useBraces ? (!check(TT::Rbrace) && !atEnd())
                             : !isPaperCloser(false, false, true)) {
                MatchArm arm;
                Token armTok = cur();
                arm.line = armTok.line; arm.col = armTok.col;
                if (isIdent("lainnya") || (isIdent("pola") && isIdent("_", 1) &&
                                           peek(2).type != TT::Pipe && peek(2).type != TT::If)) {
                    if (isIdent("pola")) {
                        advance();
                        advance();
                    } else {
                        advance();
                    }
                    arm.isDefault = true;
                    MatchPattern wp;
                    wp.kind = MatchPattern::Kind::Wildcard;
                    wp.line = armTok.line; wp.col = armTok.col;
                    arm.patterns.push_back(wp);
                } else {
                    if (!isIdent("pola")) {
                        fail("Diharapkan 'pola' atau 'lainnya' di dalam 'cocokkan'");
                    }
                    advance(); // pola
                    do {
                        skipNewlines();
                        arm.patterns.push_back(parseMatchPattern());
                        skipNewlines();
                    } while (match(TT::Pipe));
                    if (match(TT::If)) {
                        skipNewlines();
                        bool prevG = inMatchGuard_;
                        inMatchGuard_ = true;
                        try {
                            arm.guard = parseExpression();
                        } catch (...) {
                            inMatchGuard_ = prevG;
                            throw;
                        }
                        inMatchGuard_ = prevG;
                    }
                }
                skipNewlines();
                if (match(TT::Arrow)) {
                } else if (isIdent("maka")) {
                    advance();
                } else {
                    fail("Diharapkan '=>' atau 'maka' setelah pola 'cocokkan'");
                }
                skipNewlines();
                if (check(TT::Lbrace) && !looksLikeMapLiteral()) {
                    arm.bodyIsBlock = true;
                    arm.bodyStmts = parseBlock();
                } else {
                    arm.bodyIsBlock = false;
                    arm.bodyExpr = parseExpression();
                }
                e->matchArms.push_back(std::move(arm));
                match(TT::Comma);
                skipSeparators();
            }
        } catch (...) {
            if (!useBraces) --paperDepth_;
            throw;
        }
        if (useBraces) {
            expect(TT::Rbrace, "Diharapkan '}' untuk menutup 'cocokkan'");
        } else {
            --paperDepth_;
            if (isIdent2("selesai", "akhir")) {
                advance();
            } else {
                fail("Blok 'cocokkan' yang dimulai di baris " +
                     std::to_string(tok.line) + " belum ditutup — tambahkan kata 'selesai'");
            }
        }
        return e;
    }

    ExprP parseMatchScalar() {
        Token t = cur();
        if (match(TT::Minus)) {
            if (check(TT::Int)) {
                const Token& nt = cur();
                if (nt.u == 9223372036854775808ULL &&
                    (nt.suffix.empty() || nt.suffix == "i64" || nt.suffix == "isize")) {
                    advance();
                    auto e = std::make_shared<Expr>();
                    e->kind = ExprKind::NumInt;
                    e->i = std::numeric_limits<long long>::min();
                    e->hasHighBit = false;
                    e->line = t.line; e->col = t.col;
                    return e;
                }
                if ((nt.suffix == "i8" && nt.u == 0x80ULL) ||
                    (nt.suffix == "i16" && nt.u == 0x8000ULL) ||
                    (nt.suffix == "i32" && nt.u == 0x80000000ULL)) {
                    long long negVal = -static_cast<long long>(nt.u);
                    advance();
                    auto e = std::make_shared<Expr>();
                    e->kind = ExprKind::NumInt;
                    e->i = negVal;
                    e->hasHighBit = false;
                    e->line = t.line; e->col = t.col;
                    return e;
                }
            }
            auto inner = parseMatchScalar();
            auto u = std::make_shared<Expr>();
            u->kind = ExprKind::Unary;
            u->name = "-";
            u->left = inner;
            u->line = t.line; u->col = t.col;
            return u;
        }
        if (check(TT::Int)) {
            validateNonNegatedIntToken(t);
            advance();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::NumInt; e->i = t.i; e->hasHighBit = t.hasHighBit;
            e->line = t.line; e->col = t.col;
            return e;
        }
        if (check(TT::Float)) {
            advance();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::NumFloat; e->d = t.d;
            e->line = t.line; e->col = t.col;
            return e;
        }
        if (check(TT::True) || check(TT::False)) {
            advance();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::BoolLit; e->b = (t.type == TT::True);
            e->line = t.line; e->col = t.col;
            return e;
        }
        if (check(TT::Null)) {
            advance();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::NullLit;
            e->line = t.line; e->col = t.col;
            return e;
        }
        if (check(TT::Str)) {
            advance();
            return buildStringExpr(t);
        }
        fail("Pola tidak valid di dalam 'cocokkan'", &t);
    }

    MatchPattern parseMatchPattern() {
        Token t = cur();
        MatchPattern p;
        p.line = t.line; p.col = t.col;
        if (check(TT::Ident)) {
            advance();
            if (t.text == "_") {
                p.kind = MatchPattern::Kind::Wildcard;
            } else {
                p.kind = MatchPattern::Kind::Bind;
                p.bindName = t.text;
            }
            return p;
        }
        ExprP first = parseMatchScalar();
        if (match(TT::DotDot)) {
            ExprP second = parseMatchScalar();
            p.kind = MatchPattern::Kind::Range;
            p.rangeStart = first;
            p.rangeEnd = second;
            return p;
        }
        p.kind = MatchPattern::Kind::Literal;
        p.litExpr = first;
        return p;
    }

    ExprP parsePrimary() {
        Token tok = cur();
        TT t = tok.type;

        if (t == TT::Client) throw NeedsPythonFallback("blok 'klien { ... }'");
        if (t == TT::Jalankan && (peek(1).type == TT::Latar ||
                                  (peek(1).type == TT::Newline && peek(2).type == TT::Latar))) {
            throw NeedsPythonFallback("ekspresi 'jalankan latar'");
        }
        if (t == TT::Async) throw NeedsPythonFallback("lambda 'asinkron'");
        if (t == TT::Match) return parseMatchExpr();

        if (t == TT::Int) {
            validateNonNegatedIntToken(tok);
            advance();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::NumInt; e->i = tok.i; e->hasHighBit = tok.hasHighBit;
            e->line = tok.line; e->col = tok.col;
            return e;
        }
        if (t == TT::Float) {
            advance();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::NumFloat; e->d = tok.d;
            e->line = tok.line; e->col = tok.col;
            return e;
        }
        if (t == TT::True || t == TT::False) {
            advance();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::BoolLit; e->b = (t == TT::True);
            e->line = tok.line; e->col = tok.col;
            return e;
        }
        if (t == TT::Null) {
            advance();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::NullLit;
            e->line = tok.line; e->col = tok.col;
            return e;
        }
        if (t == TT::Str) {
            advance();
            return buildStringExpr(tok);
        }
        if (t == TT::Ident) {
            // Single-param arrow lambda: x => expr  (tetapi JANGAN di dalam guard cocokkan!)
            if (!inMatchGuard_ && peek(1).type == TT::Arrow) {
                advance(); // x
                advance(); // =>
                skipNewlines();
                auto lam = std::make_shared<Expr>();
                lam->kind = ExprKind::Lambda;
                lam->params.push_back({tok.text, "", nullptr});
                lam->line = tok.line; lam->col = tok.col;
                if (check(TT::Lbrace) && !looksLikeMapLiteral()) {
                    lam->bodyIsBlock = true;
                    lam->lambdaBlock = parseBlock();
                } else {
                    lam->bodyIsBlock = false;
                    lam->lambdaBody = parseExpression();
                }
                return lam;
            }
            advance();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::Var;
            e->name = tok.text;
            e->line = tok.line; e->col = tok.col;
            return e;
        }
        if (t == TT::Lparen) {
            if (looksLikeArrowParams()) {
                auto params = parseParamsList();
                expect(TT::Arrow, "Diharapkan '=>' pada fungsi panah");
                skipNewlines();
                auto lam = std::make_shared<Expr>();
                lam->kind = ExprKind::Lambda;
                lam->params = std::move(params);
                lam->line = tok.line; lam->col = tok.col;
                if (check(TT::Lbrace) && !looksLikeMapLiteral()) {
                    lam->bodyIsBlock = true;
                    lam->lambdaBlock = parseBlock();
                } else {
                    lam->bodyIsBlock = false;
                    lam->lambdaBody = parseExpression();
                }
                return lam;
            }
            advance();
            skipNewlines();
            auto inner = parseExpression();
            skipNewlines();
            expect(TT::Rparen, "Diharapkan ')' untuk menutup ekspresi");
            return inner;
        }
        if (t == TT::Lbrack) {
            advance();
            skipNewlines();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::ListLit;
            e->line = tok.line; e->col = tok.col;
            if (!check(TT::Rbrack)) {
                do {
                    skipNewlines();
                    if (check(TT::Rbrack)) break;
                    if (match(TT::Spread)) {
                        Token sp = prev();
                        auto spE = std::make_shared<Expr>();
                        spE->kind = ExprKind::Spread;
                        spE->left = parseExpression();
                        spE->line = sp.line; spE->col = sp.col;
                        e->args.push_back(spE);
                    } else {
                        e->args.push_back(parseExpression());
                    }
                    skipNewlines();
                } while (match(TT::Comma));
            }
            skipNewlines();
            expect(TT::Rbrack, "Diharapkan ']' untuk menutup daftar");
            return e;
        }
        if (t == TT::Lbrace) {
            advance();
            skipNewlines();
            auto e = std::make_shared<Expr>();
            e->kind = ExprKind::MapLit;
            e->line = tok.line; e->col = tok.col;
            if (!check(TT::Rbrace)) {
                do {
                    skipNewlines();
                    if (check(TT::Rbrace)) break;
                    if (match(TT::Spread)) {
                        MapEntry me;
                        me.isSpread = true;
                        me.valExpr = parseExpression();
                        e->mapEntries.push_back(std::move(me));
                    } else {
                        Token kt = cur();
                        ExprP keyExpr;
                        std::string shorthandVar;
                        if (check(TT::Str)) {
                            advance();
                            keyExpr = buildStringExpr(kt);
                        } else if (check(TT::Ident) || isKeywordToken(cur().type)) {
                            advance();
                            auto ke = std::make_shared<Expr>();
                            ke->kind = ExprKind::StrLit;
                            ke->parts.push_back({false, kt.text, nullptr});
                            ke->line = kt.line; ke->col = kt.col;
                            keyExpr = ke;
                            if (kt.type == TT::Ident) shorthandVar = kt.text;
                        } else if (check(TT::Int)) {
                            validateNonNegatedIntToken(kt);
                            advance();
                            auto ke = std::make_shared<Expr>();
                            ke->kind = ExprKind::NumInt; ke->i = kt.i; ke->hasHighBit = kt.hasHighBit;
                            ke->line = kt.line; ke->col = kt.col;
                            keyExpr = ke;
                        } else if (check(TT::Float)) {
                            advance();
                            auto ke = std::make_shared<Expr>();
                            ke->kind = ExprKind::NumFloat; ke->d = kt.d;
                            ke->line = kt.line; ke->col = kt.col;
                            keyExpr = ke;
                        } else {
                            fail("Diharapkan kunci peta (ident atau string)", &kt);
                        }
                        skipNewlines();
                        ExprP valExpr;
                        if (match(TT::Colon)) {
                            skipNewlines();
                            valExpr = parseExpression();
                        } else if (!shorthandVar.empty() &&
                                   (check(TT::Comma) || check(TT::Rbrace) || check(TT::Newline))) {
                            auto ve = std::make_shared<Expr>();
                            ve->kind = ExprKind::Var;
                            ve->name = shorthandVar;
                            ve->line = kt.line; ve->col = kt.col;
                            valExpr = ve;
                        } else {
                            fail("Diharapkan ':' setelah kunci peta");
                        }
                        MapEntry me;
                        me.isSpread = false;
                        me.keyExpr = keyExpr;
                        me.valExpr = valExpr;
                        e->mapEntries.push_back(std::move(me));
                    }
                    skipNewlines();
                } while (match(TT::Comma));
            }
            skipNewlines();
            expect(TT::Rbrace, "Diharapkan '}' untuk menutup peta");
            return e;
        }
        if (t == TT::Fn) {
            advance();
            auto lam = std::make_shared<Expr>();
            lam->kind = ExprKind::Lambda;
            lam->line = tok.line; lam->col = tok.col;
            if (check(TT::Ident)) {
                lam->name = advance().text;
            }
            lam->params = parseParamsList();
            lam->returnType = parseOptionalType();
            skipNewlines();
            if (match(TT::Arrow)) {
                skipNewlines();
                lam->bodyIsBlock = false;
                lam->lambdaBody = parseExpression();
            } else {
                lam->bodyIsBlock = true;
                lam->lambdaBlock = parseBlock();
            }
            return lam;
        }
        fail("Ekspresi tidak terduga: " + tok.describe(), &tok);
    }

    ExprP buildStringExpr(const Token& tok) {
        auto e = std::make_shared<Expr>();
        e->kind = ExprKind::StrLit;
        e->line = tok.line; e->col = tok.col;
        if (tok.isRaw || tok.text.find("${") == std::string::npos) {
            e->parts.push_back({false, tok.isRaw ? tok.text : unescape(tok.text), nullptr});
            return e;
        }
        const std::string& raw = tok.text;
        std::string literalBuf;
        size_t i = 0;
        while (i < raw.size()) {
            if (raw[i] == '\\' && i + 1 < raw.size()) {
                literalBuf += raw[i];
                literalBuf += raw[i + 1];
                i += 2;
                continue;
            }
            if (raw[i] == '$' && i + 1 < raw.size() && raw[i + 1] == '{') {
                if (!literalBuf.empty()) {
                    e->parts.push_back({false, unescape(literalBuf), nullptr});
                    literalBuf.clear();
                }
                size_t j = i + 2;
                int depth = 1;
                char iq = 0;
                std::string inner;
                while (j < raw.size() && depth > 0) {
                    char c = raw[j];
                    if (iq) {
                        inner += c;
                        if (c == '\\' && j + 1 < raw.size()) {
                            inner += raw[j + 1];
                            j += 2;
                            continue;
                        }
                        if (c == iq) iq = 0;
                        ++j;
                        continue;
                    }
                    if (c == '"' || c == '\'') {
                        iq = c;
                        inner += c;
                        ++j;
                        continue;
                    }
                    if (c == '{') ++depth;
                    else if (c == '}') {
                        --depth;
                        if (depth == 0) { ++j; break; }
                    }
                    inner += c;
                    ++j;
                }
                if (depth != 0) {
                    fail("Interpolasi ${...} tidak ditutup dengan '}'", &tok);
                }
                Lexer subLx(inner, filename_);
                auto subToks = subLx.tokenize();
                Parser subPr(std::move(subToks), filename_, inner);
                ExprP subExpr = subPr.parseExpressionOnly();
                subExpr->line = tok.line;
                e->parts.push_back({true, "", subExpr});
                i = j;
                continue;
            }
            literalBuf += raw[i++];
        }
        if (!literalBuf.empty()) {
            e->parts.push_back({false, unescape(literalBuf), nullptr});
        }
        return e;
    }
};

} // namespace mohede
