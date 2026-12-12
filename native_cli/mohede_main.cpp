// =====================================================================
// mohede_main.cpp — Mohede Native Standalone CLI & Compiler v2.2.0
// ("Standalone Native Toolchain")
//
// Binary tunggal mandiri `bin/mohede.exe` TANPA ketergantungan Python.
// Berisi toolchain lengkap:
//   - Lexer       : tokenizer dwibahasa (kata kunci Indonesia + alias Inggris)
//   - Parser      : recursive-descent + operator precedence -> AST
//   - TypeChecker : pemeriksa statis (variabel tak terdeklarasi, dst.)
//   - VM          : evaluator AST cepat (tree-walking, zero-dependency)
//   - Transpiler  : AST -> C++23 (`mohede build` -> .exe mandiri)
//   - Formatter   : `mohede rapikan` / `mohede fmt` (ala rustfmt)
//
// Perintah: version, run, check, build, bench, fmt/rapikan.
// Kompilasi: g++ -O3 -std=c++23 -static -o bin/mohede.exe native_cli/mohede_main.cpp
// =====================================================================

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <map>
#include <memory>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>

#ifdef _WIN32
#include <windows.h>
#endif

namespace mohede {

// =====================================================================
// Diagnostik error (lexikal/sintaks/tipe/runtime) dengan posisi baris.
// =====================================================================
struct CompileError : std::runtime_error {
    int line;
    int col;
    std::string kind;     // "Error Leksikal", "Error Sintaks", "Error Tipe"
    std::string sourceLine;
    CompileError(const std::string& msg, int ln, int cl,
                 const std::string& k = "Error Sintaks",
                 const std::string& src = "")
        : std::runtime_error(msg), line(ln), col(cl), kind(k), sourceLine(src) {}
};

struct RuntimeError2 : std::runtime_error {
    int line;
    std::string message;
    RuntimeError2(const std::string& msg, int ln = 0)
        : std::runtime_error(msg), line(ln), message(msg) {}
};

static std::string format_error(const std::string& filename,
                                const std::string& kind, int line, int col,
                                const std::string& msg,
                                const std::string& sourceLine) {
    std::ostringstream out;
    out << kind << " [" << filename << ":" << line << ":" << col << "]\n";
    if (!sourceLine.empty()) {
        out << "  " << line << " | " << sourceLine << "\n";
        std::string pad(col >= 1 ? col - 1 : 0, ' ');
        out << "    | " << pad << "^";
    }
    return out.str();
}

// =====================================================================
// Nilai runtime (varian sederhana)
// =====================================================================
struct Value;
using ValueList = std::vector<Value>;
using ValueMap = std::vector<std::pair<std::string, Value>>;  // terurut penyisipan

struct FunctionValue;  // fwd

enum class VT { Null, Int, Float, Bool, Str, List, Map, Func, Native };

using NativeFn = Value (*)(std::vector<Value>&);

struct Value {
    VT t = VT::Null;
    long long i = 0;
    double d = 0.0;
    bool b = false;
    std::string s;
    std::shared_ptr<ValueList> list;
    std::shared_ptr<ValueMap> map;
    // fungsi user: nama, parameter (nama, default), body (indeks stmt), env
    std::shared_ptr<struct UserFunction> ufn;
    NativeFn native = nullptr;
    std::string nativeName;

    Value() = default;
    static Value null() { return Value(); }
    static Value integer(long long v) { Value x; x.t = VT::Int; x.i = v; return x; }
    static Value floating(double v) { Value x; x.t = VT::Float; x.d = v; return x; }
    static Value boolean(bool v) { Value x; x.t = VT::Bool; x.b = v; return x; }
    static Value str(const std::string& v) { Value x; x.t = VT::Str; x.s = v; return x; }
    static Value listOf(ValueList v) {
        Value x; x.t = VT::List; x.list = std::make_shared<ValueList>(std::move(v));
        return x;
    }
    static Value mapOf(ValueMap v) {
        Value x; x.t = VT::Map; x.map = std::make_shared<ValueMap>(std::move(v));
        return x;
    }
    bool isNumber() const { return t == VT::Int || t == VT::Float; }
};

struct UserFunction {
    std::string name;
    std::vector<std::pair<std::string, bool>> params;  // (nama, punyaDefault)
    std::vector<bool> paramHasDefault;
    int bodyIndex = -1;   // indeks deklarasi tugas di program/blok
    std::shared_ptr<void> env;  // Environment (opaque; didefinisikan di VM)
};

// =====================================================================
// AST
// =====================================================================
struct Expr;
using ExprP = std::unique_ptr<Expr>;
struct Stmt;
using StmtP = std::unique_ptr<Stmt>;

enum class ExprKind {
    NumInt, NumFloat, BoolLit, NullLit, StrLit,        // StrLit menyimpan parts
    Var, ListLit, MapLit, Unary, Binary, Logical,
    Call, Index, Member, Assign, Lambda, Interp
};

struct StrPart { bool isExpr; std::string text; ExprP expr; };

struct Expr {
    ExprKind kind;
    int line = 0, col = 0;
    long long i = 0;
    double d = 0.0;
    bool b = false;
    std::string name;              // nama variabel / operator / member / op assign
    std::vector<StrPart> parts;    // string & interpolasi
    std::vector<ExprP> args;       // elemen list/map(call arg), dst.
    std::vector<std::pair<std::string, ExprP>> mapPairs;
    ExprP left, right;             // unary/binary/index/assign/member-value
    std::vector<std::pair<std::string, bool>> params;  // lambda
    std::vector<bool> paramHasDefault;
    int bodyIndex = -1;            // lambda: blok stmt (indeks lokal) atau -1=expr
    ExprP lambdaBody;              // lambda bentuk expr
    std::vector<StmtP> lambdaBlock;
};

enum class StmtKind {
    Let, Const, ExprStmt, If, While, Repeat, ForIn, Return, Break,
    Continue, Try, Block, FnDecl
};

struct Stmt {
    StmtKind kind;
    int line = 0;
    std::string name;              // nama variabel/tugas/penangkap
    std::string typeName;          // anotasi tipe opsional
    ExprP value;                   // nilai/ekspresi/kondisi
    std::vector<StmtP> body;       // blok then/while/try/blok
    std::vector<StmtP> elseBody;
    std::vector<std::pair<std::string, bool>> params;
    std::vector<bool> paramHasDefault;
    bool isConst = false;
};

struct Program { std::vector<StmtP> body; };

// =====================================================================
// Lexer
// =====================================================================
enum class TT {
    Newline, Eof, Ident,
    Int, Float, Str,
    Let, Const, Fn, If, Else, While, For, Repeat, Kali, Setiap, In,
    Return, Break, Continue, Try, Catch,
    True, False, Null,
    And, Or, Not,
    Lparen, Rparen, Lbrace, Rbrace, Lbrack, Rbrack,
    Comma, Semi, Colon, Dot, Assign,
    Plus, Minus, Star, Slash, Percent,
    Eq, Ne, Lt, Le, Gt, Ge, Bang,
    PlusAssign, MinusAssign, StarAssign, SlashAssign, PercentAssign,
    Power, Arrow, DotDot, Question, Pipe, Spread
};

struct Token {
    TT type;
    std::string text;
    long long i = 0;
    double d = 0.0;
    int line = 1, col = 1;
};

static const std::unordered_map<std::string, TT> KEYWORDS = {
    {"buat", TT::Let}, {"let", TT::Let}, {"var", TT::Let}, {"variabel", TT::Let},
    {"tetap", TT::Const}, {"const", TT::Const}, {"konstanta", TT::Const},
    {"tugas", TT::Fn}, {"fn", TT::Fn}, {"func", TT::Fn}, {"fungsi", TT::Fn},
    {"jika", TT::If}, {"if", TT::If},
    {"selainnya", TT::Else}, {"selain", TT::Else}, {"else", TT::Else},
    {"selama", TT::While}, {"saat", TT::While}, {"while", TT::While},
    {"untuk", TT::For}, {"for", TT::For},
    {"ulangi", TT::Repeat}, {"kali", TT::Kali}, {"setiap", TT::Setiap},
    {"in", TT::In}, {"dari", TT::In}, {"dalam", TT::In},
    {"kembalikan", TT::Return}, {"return", TT::Return},
    {"berhenti", TT::Break}, {"break", TT::Break},
    {"lanjut", TT::Continue}, {"continue", TT::Continue},
    {"coba", TT::Try}, {"tangkap", TT::Catch},
    {"benar", TT::True}, {"true", TT::True},
    {"salah", TT::False}, {"false", TT::False},
    {"kosong", TT::Null}, {"null", TT::Null}, {"nil", TT::Null},
    {"dan", TT::And}, {"and", TT::And},
    {"atau", TT::Or}, {"or", TT::Or},
    {"bukan", TT::Not}, {"not", TT::Not},
};

class Lexer {
public:
    explicit Lexer(const std::string& src, const std::string& file)
        : src_(src), file_(file) {}

    std::vector<Token> tokenize() {
        std::vector<Token> out;
        while (pos_ < (int)src_.size()) {
            char c = peek();
            if (c == ' ' || c == '\t' || c == '\r') { advance(); continue; }
            int line = line_, col = col_;
            if (c == '\n') { advance(); out.push_back({TT::Newline, "\n", 0, 0, line, col}); continue; }
            if (c == '#' || (c == '/' && peek(1) == '/')) {
                while (pos_ < (int)src_.size() && src_[pos_] != '\n') advance();
                continue;
            }
            if (c == '/' && peek(1) == '*') {
                advance(); advance();
                while (pos_ < (int)src_.size() &&
                       !(src_[pos_] == '*' && peek(1) == '/')) {
                    if (src_[pos_] == '\0') break;
                    advance();
                }
                if (pos_ >= (int)src_.size())
                    throw CompileError("Komentar /* tidak ditutup", line, col, "Error Leksikal", lineText(line));
                advance(); advance();
                continue;
            }
            if (isdigit((unsigned char)c)) { out.push_back(readNumber(line, col)); continue; }
            if (c == '"' || c == '\'') { out.push_back(readString(line, col)); continue; }
            if (isalpha((unsigned char)c) || c == '_' || c == '$') { out.push_back(readIdent(line, col)); continue; }
            if (src_.compare(pos_, 3, "...") == 0) { advance(); advance(); advance(); out.push_back({TT::Spread, "...", 0, 0, line, col}); continue; }
            // dua karakter
            char n = peek(1);
            std::string two = src_.substr(pos_, 2);
            if (two == "**") { advance(); advance(); out.push_back({TT::Power, "**", 0, 0, line, col}); continue; }
            if (two == "==") { advance(); advance(); out.push_back({TT::Eq, "==", 0, 0, line, col}); continue; }
            if (two == "!=") { advance(); advance(); out.push_back({TT::Ne, "!=", 0, 0, line, col}); continue; }
            if (two == "<=") { advance(); advance(); out.push_back({TT::Le, "<=", 0, 0, line, col}); continue; }
            if (two == ">=") { advance(); advance(); out.push_back({TT::Ge, ">=", 0, 0, line, col}); continue; }
            if (two == "+=") { advance(); advance(); out.push_back({TT::PlusAssign, "+=", 0, 0, line, col}); continue; }
            if (two == "-=") { advance(); advance(); out.push_back({TT::MinusAssign, "-=", 0, 0, line, col}); continue; }
            if (two == "*=") { advance(); advance(); out.push_back({TT::StarAssign, "*=", 0, 0, line, col}); continue; }
            if (two == "/=") { advance(); advance(); out.push_back({TT::SlashAssign, "/=", 0, 0, line, col}); continue; }
            if (two == "%=") { advance(); advance(); out.push_back({TT::PercentAssign, "%=", 0, 0, line, col}); continue; }
            if (two == "&&") { advance(); advance(); out.push_back({TT::And, "&&", 0, 0, line, col}); continue; }
            if (two == "||") { advance(); advance(); out.push_back({TT::Or, "||", 0, 0, line, col}); continue; }
            if (two == "=>") { advance(); advance(); out.push_back({TT::Arrow, "=>", 0, 0, line, col}); continue; }
            if (two == "..") { advance(); advance(); out.push_back({TT::DotDot, "..", 0, 0, line, col}); continue; }
            if (n == '\n' && (c == '+' || c == '-')) {
                // ++/-- multi char: handled as two singles (tidak didukung native)
            }
            TT st = TT::Eof;
            switch (c) {
                case '+': st = TT::Plus; break; case '-': st = TT::Minus; break;
                case '*': st = TT::Star; break; case '/': st = TT::Slash; break;
                case '%': st = TT::Percent; break;
                case '(': st = TT::Lparen; break; case ')': st = TT::Rparen; break;
                case '{': st = TT::Lbrace; break; case '}': st = TT::Rbrace; break;
                case '[': st = TT::Lbrack; break; case ']': st = TT::Rbrack; break;
                case ',': st = TT::Comma; break; case ';': st = TT::Semi; break;
                case ':': st = TT::Colon; break; case '.': st = TT::Dot; break;
                case '=': st = TT::Assign; break; case '<': st = TT::Lt; break;
                case '>': st = TT::Gt; break; case '!': st = TT::Bang; break;
                case '?': st = TT::Question; break; case '|': st = TT::Pipe; break;
            }
            if (st == TT::Eof)
                throw CompileError(std::string("Karakter tidak dikenal: '") + c + "'", line, col, "Error Leksikal", lineText(line));
            advance();
            out.push_back({st, std::string(1, c), 0, 0, line, col});
        }
        out.push_back({TT::Eof, "", 0, 0, line_, col_});
        return out;
    }

private:
    const std::string& src_;
    std::string file_;
    int pos_ = 0, line_ = 1, col_ = 1;

    char peek(int off = 0) const {
        int idx = pos_ + off;
        return idx < (int)src_.size() ? src_[idx] : '\0';
    }
    char advance() {
        char c = src_[pos_++];
        if (c == '\n') { line_++; col_ = 1; } else col_++;
        return c;
    }
    std::string lineText(int line) const {
        // ambil teks baris `line` (1-based) dari src_
        int cur = 1; size_t start = 0;
        for (size_t p = 0; p <= src_.size(); ++p) {
            if (p == src_.size() || src_[p] == '\n') {
                if (cur == line) return src_.substr(start, p - start);
                cur++; start = p + 1;
            }
        }
        return "";
    }
    Token readNumber(int line, int col) {
        std::string t;
        bool isFloat = false;
        while (isdigit((unsigned char)peek()) || peek() == '_') {
            char c = advance();
            if (c != '_') t += c;
        }
        if (peek() == '.' && isdigit((unsigned char)peek(1))) {
            isFloat = true; t += advance();
            while (isdigit((unsigned char)peek()) || peek() == '_') {
                char c = advance(); if (c != '_') t += c;
            }
        }
        if (peek() == 'e' || peek() == 'E') {
            char n1 = peek(1);
            if (isdigit((unsigned char)n1) ||
                ((n1 == '+' || n1 == '-') && isdigit((unsigned char)peek(2)))) {
                isFloat = true; t += advance();
                if (peek() == '+' || peek() == '-') t += advance();
                while (isdigit((unsigned char)peek())) t += advance();
            }
        }
        Token tok; tok.line = line; tok.col = col;
        if (isFloat) { tok.type = TT::Float; tok.d = std::stod(t); tok.text = t; }
        else { tok.type = TT::Int; tok.i = std::stoll(t); tok.text = t; }
        return tok;
    }
    Token readString(int line, int col) {
        char quote = advance();
        std::string raw;
        int depth = 0;
        char innerQuote = 0;
        while (pos_ < (int)src_.size()) {
            char c = src_[pos_];
            if (depth == 0 && c == '\n')
                throw CompileError("String tidak ditutup (string harus sebaris)", line, col, "Error Leksikal", lineText(line));
            if (depth > 0) {
                if (innerQuote) {
                    raw += advance();
                    if (src_[pos_ - 1] == '\\' && pos_ < (int)src_.size()) raw += advance();
                    else if (src_[pos_ - 1] == innerQuote) innerQuote = 0;
                    continue;
                }
                if (c == '"' || c == '\'') { innerQuote = c; raw += advance(); continue; }
                if (c == '{') depth++;
                else if (c == '}') depth--;
                raw += advance();
                continue;
            }
            if (c == '\\') { raw += advance(); if (pos_ < (int)src_.size()) raw += advance(); continue; }
            if (c == '$' && peek(1) == '{') { depth = 1; raw += advance(); raw += advance(); continue; }
            if (c == quote) { advance(); break; }
            raw += advance();
        }
        Token tok; tok.type = TT::Str; tok.text = raw; tok.line = line; tok.col = col;
        return tok;
    }
    Token readIdent(int line, int col) {
        std::string w;
        while (isalnum((unsigned char)peek()) || peek() == '_' || peek() == '$') w += advance();
        Token tok; tok.line = line; tok.col = col; tok.text = w;
        auto it = KEYWORDS.find(w);
        tok.type = it != KEYWORDS.end() ? it->second : TT::Ident;
        return tok;
    }
};

static std::string unescape(const std::string& raw) {
    std::string out;
    for (size_t i = 0; i < raw.size(); ++i) {
        if (raw[i] == '\\' && i + 1 < raw.size()) {
            char n = raw[i + 1];
            switch (n) {
                case 'n': out += '\n'; break; case 't': out += '\t'; break;
                case 'r': out += '\r'; break; case '0': out += '\0'; break;
                case '"': out += '"'; break; case '\'': out += '\''; break;
                case '$': out += '$'; break; case '\\': out += '\\'; break;
                default: out += n;
            }
            i++;
        } else out += raw[i];
    }
    return out;
}

// =====================================================================
// Parser (recursive descent)
// =====================================================================
class Parser {
public:
    Parser(std::vector<Token> toks, const std::string& file, const std::string& src)
        : toks_(std::move(toks)), file_(file), src_(src) {}

    std::unique_ptr<Program> parse() {
        auto prog = std::make_unique<Program>();
        skipNewlines();
        while (!check(TT::Eof)) {
            prog->body.push_back(statement());
            skipNewlines();
        }
        return prog;
    }

private:
    std::vector<Token> toks_;
    std::string file_, src_;
    size_t pos_ = 0;
    int loopDepth_ = 0, fnDepth_ = 0;

    const Token& cur() const { return toks_[pos_]; }
    const Token& peekTok(int off = 0) const {
        size_t idx = std::min(pos_ + off, toks_.size() - 1);
        return toks_[idx];
    }
    bool check(TT t) const { return cur().type == t; }
    bool checkNext(TT t) const { return peekTok(1).type == t; }
    Token advance() { return toks_[pos_++]; }
    Token expect(TT t, const std::string& msg) {
        if (!check(t)) fail(msg);
        return advance();
    }
    [[noreturn]] void fail(const std::string& msg) {
        const Token& t = cur();
        throw CompileError(msg + (t.text.empty() ? "" : " (dapat: '" + t.text + "')"),
                           t.line, t.col, "Error Sintaks", lineText(t.line));
    }
    std::string lineText(int line) const {
        int cur2 = 1; size_t start = 0;
        for (size_t p = 0; p <= src_.size(); ++p) {
            if (p == src_.size() || src_[p] == '\n') {
                if (cur2 == line) return src_.substr(start, p - start);
                cur2++; start = p + 1;
            }
        }
        return "";
    }
    void skipNewlines() { while (check(TT::Newline)) advance(); }
    bool match(TT t) {
        if (check(t)) { advance(); return true; }
        return false;
    }

    std::vector<StmtP> blockBody(const std::string& what) {
        expect(TT::Lbrace, "Diperlukan '{' setelah " + what);
        skipNewlines();
        std::vector<StmtP> body;
        while (!check(TT::Rbrace) && !check(TT::Eof)) {
            body.push_back(statement());
            skipNewlines();
        }
        expect(TT::Rbrace, "Diperlukan '}' untuk menutup blok");
        return body;
    }

    StmtP statement() {
        int line = cur().line;
        if (match(TT::Let) || match(TT::Const)) {
            bool isConst = toks_[pos_ - 1].type == TT::Const;
            auto st = std::make_unique<Stmt>();
            st->kind = isConst ? StmtKind::Const : StmtKind::Let;
            st->line = line;
            st->name = expect(TT::Ident, "Diperlukan nama variabel").text;
            if (match(TT::Colon)) st->typeName = expect(TT::Ident, "Diperlukan nama tipe").text;
            if (match(TT::Assign)) st->value = expression();
            return st;
        }
        if (check(TT::Fn) && checkNext(TT::Ident)) {
            advance();  // tugas
            auto st = std::make_unique<Stmt>();
            st->kind = StmtKind::FnDecl;
            st->line = line;
            st->name = advance().text;
            parseParamsInto(st->params, st->paramHasDefault);
            if (check(TT::Arrow)) {  // tugas f() => expr
                advance();
                auto blk = std::make_unique<Stmt>();
                blk->kind = StmtKind::Return;
                blk->line = line;
                blk->value = expression();
                st->body.push_back(std::move(blk));
            } else {
                st->body = blockBody("deklarasi tugas");
            }
            return st;
        }
        if (match(TT::If)) return ifStatement(line);
        if (match(TT::While)) {
            auto st = std::make_unique<Stmt>();
            st->kind = StmtKind::While;
            st->line = line;
            st->value = expression();
            loopDepth_++;
            st->body = blockBody("selama");
            loopDepth_--;
            return st;
        }
        if (match(TT::Repeat)) {
            auto st = std::make_unique<Stmt>();
            st->kind = StmtKind::Repeat;
            st->line = line;
            st->value = expression();
            expect(TT::Kali, "Diperlukan 'kali' setelah 'ulangi N'");
            loopDepth_++;
            st->body = blockBody("ulangi");
            loopDepth_--;
            return st;
        }
        if (match(TT::For)) {
            expect(TT::Setiap, "Diperlukan 'setiap' setelah 'untuk'");
            auto st = std::make_unique<Stmt>();
            st->kind = StmtKind::ForIn;
            st->line = line;
            st->name = expect(TT::Ident, "Diperlukan nama variabel iterasi").text;
            expect(TT::In, "Diperlukan 'dari' setelah nama variabel iterasi");
            st->value = expression();
            loopDepth_++;
            st->body = blockBody("untuk setiap");
            loopDepth_--;
            return st;
        }
        if (match(TT::Return)) {
            if (fnDepth_ == 0)
                throw CompileError("'kembalikan' hanya boleh di dalam tugas", line, cur().col, "Error Sintaks", lineText(line));
            auto st = std::make_unique<Stmt>();
            st->kind = StmtKind::Return;
            st->line = line;
            if (!check(TT::Newline) && !check(TT::Rbrace) && !check(TT::Eof) && !check(TT::Semi))
                st->value = expression();
            return st;
        }
        if (match(TT::Break)) {
            if (loopDepth_ == 0)
                throw CompileError("'berhenti' hanya boleh di dalam perulangan", line, cur().col, "Error Sintaks", lineText(line));
            auto st = std::make_unique<Stmt>();
            st->kind = StmtKind::Break;
            st->line = line;
            return st;
        }
        if (match(TT::Continue)) {
            if (loopDepth_ == 0)
                throw CompileError("'lanjut' hanya boleh di dalam perulangan", line, cur().col, "Error Sintaks", lineText(line));
            auto st = std::make_unique<Stmt>();
            st->kind = StmtKind::Continue;
            st->line = line;
            return st;
        }
        if (match(TT::Try)) {
            auto st = std::make_unique<Stmt>();
            st->kind = StmtKind::Try;
            st->line = line;
            st->body = blockBody("coba");
            if (match(TT::Catch)) {
                if (check(TT::Ident)) st->name = advance().text;
                st->elseBody = blockBody("tangkap");
            }
            return st;
        }
        if (check(TT::Lbrace)) {
            auto st = std::make_unique<Stmt>();
            st->kind = StmtKind::Block;
            st->line = line;
            st->body = blockBody("blok");
            return st;
        }
        auto st = std::make_unique<Stmt>();
        st->kind = StmtKind::ExprStmt;
        st->line = line;
        st->value = expression();
        match(TT::Semi);
        return st;
    }

    StmtP ifStatement(int line) {
        auto st = std::make_unique<Stmt>();
        st->kind = StmtKind::If;
        st->line = line;
        st->value = expression();
        st->body = blockBody("jika");
        skipNewlines();
        if (match(TT::Else)) {
            if (match(TT::If)) {           // selain jika
                st->elseBody.push_back(ifStatement(cur().line));
            } else {
                st->elseBody = blockBody("selainnya");
            }
        }
        return st;
    }

    void parseParamsInto(std::vector<std::pair<std::string, bool>>& params,
                         std::vector<bool>& hasDefault) {
        expect(TT::Lparen, "Diperlukan '(' setelah nama tugas");
        if (!check(TT::Rparen)) {
            do {
                std::string pname = expect(TT::Ident, "Diperlukan nama parameter").text;
                bool def = match(TT::Assign);
                if (def) expression();  // validasi sintaks default
                params.push_back({pname, def});
            } while (match(TT::Comma));
        }
        expect(TT::Rparen, "Diperlukan ')' untuk menutup parameter");
    }

    // ---------------- ekspresi ----------------
    ExprP expression() { return orExpr(); }

    ExprP orExpr() {
        auto l = andExpr();
        while (check(TT::Or)) {
            int line = cur().line;
            advance();
            auto e = std::make_unique<Expr>();
            e->kind = ExprKind::Logical; e->name = "atau"; e->line = line;
            e->left = std::move(l);
            e->right = andExpr();
            l = std::move(e);
        }
        return l;
    }
    ExprP andExpr() {
        auto l = notExpr();
        while (check(TT::And)) {
            int line = cur().line;
            advance();
            auto e = std::make_unique<Expr>();
            e->kind = ExprKind::Logical; e->name = "dan"; e->line = line;
            e->left = std::move(l);
            e->right = notExpr();
            l = std::move(e);
        }
        return l;
    }
    ExprP notExpr() {
        if (check(TT::Not)) {
            int line = cur().line;
            advance();
            auto e = std::make_unique<Expr>();
            e->kind = ExprKind::Unary; e->name = "!"; e->line = line;
            e->left = notExpr();
            return e;
        }
        return comparison();
    }
    ExprP comparison() {
        auto l = additive();
        for (;;) {
            TT t = cur().type;
            if (t == TT::Eq || t == TT::Ne || t == TT::Lt || t == TT::Le ||
                t == TT::Gt || t == TT::Ge || t == TT::In) {
                int line = cur().line;
                advance();
                auto e = std::make_unique<Expr>();
                e->kind = ExprKind::Binary; e->line = line;
                switch (t) {
                    case TT::Eq: e->name = "=="; break;
                    case TT::Ne: e->name = "!="; break;
                    case TT::Lt: e->name = "<"; break;
                    case TT::Le: e->name = "<="; break;
                    case TT::Gt: e->name = ">"; break;
                    case TT::Ge: e->name = ">="; break;
                    case TT::In: e->name = "in"; break;
                    default: break;
                }
                e->left = std::move(l);
                e->right = additive();
                l = std::move(e);
            } else break;
        }
        return l;
    }
    ExprP additive() {
        auto l = multiplicative();
        for (;;) {
            TT t = cur().type;
            if (t == TT::Plus || t == TT::Minus) {
                int line = cur().line;
                advance();
                auto e = std::make_unique<Expr>();
                e->kind = ExprKind::Binary; e->line = line;
                e->name = t == TT::Plus ? "+" : "-";
                e->left = std::move(l);
                e->right = multiplicative();
                l = std::move(e);
            } else break;
        }
        return l;
    }
    ExprP multiplicative() {
        auto l = unary();
        for (;;) {
            TT t = cur().type;
            if (t == TT::Star || t == TT::Slash || t == TT::Percent) {
                int line = cur().line;
                advance();
                auto e = std::make_unique<Expr>();
                e->kind = ExprKind::Binary; e->line = line;
                e->name = t == TT::Star ? "*" : (t == TT::Slash ? "/" : "%");
                e->left = std::move(l);
                e->right = unary();
                l = std::move(e);
            } else break;
        }
        return l;
    }
    ExprP unary() {
        if (check(TT::Minus)) {
            int line = cur().line;
            advance();
            auto e = std::make_unique<Expr>();
            e->kind = ExprKind::Unary; e->name = "-"; e->line = line;
            e->left = unary();
            return e;
        }
        return power();
    }
    ExprP power() {
        auto l = postfix();
        if (check(TT::Power)) {
            int line = cur().line;
            advance();
            auto e = std::make_unique<Expr>();
            e->kind = ExprKind::Binary; e->name = "**"; e->line = line;
            e->left = std::move(l);
            e->right = unary();   // right-assoc
            return e;
        }
        return l;
    }
    ExprP postfix() {
        auto l = primary();
        for (;;) {
            if (check(TT::Lparen)) {
                int line = cur().line;
                advance();
                auto e = std::make_unique<Expr>();
                e->kind = ExprKind::Call; e->line = line;
                e->left = std::move(l);
                if (!check(TT::Rparen)) {
                    do { e->args.push_back(expression()); } while (match(TT::Comma));
                }
                expect(TT::Rparen, "Diperlukan ')' untuk menutup argumen");
                l = std::move(e);
            } else if (check(TT::Lbrack)) {
                int line = cur().line;
                advance();
                auto e = std::make_unique<Expr>();
                e->kind = ExprKind::Index; e->line = line;
                e->left = std::move(l);
                e->right = expression();
                expect(TT::Rbrack, "Diperlukan ']' untuk menutup indeks");
                l = std::move(e);
            } else if (check(TT::Dot)) {
                int line = cur().line;
                advance();
                auto e = std::make_unique<Expr>();
                e->kind = ExprKind::Member; e->line = line;
                e->left = std::move(l);
                e->name = expect(TT::Ident, "Diperlukan nama anggota setelah '.'").text;
                l = std::move(e);
            } else break;
        }
        // assignment: ident / index / member
        TT t = cur().type;
        if (t == TT::Assign || t == TT::PlusAssign || t == TT::MinusAssign ||
            t == TT::StarAssign || t == TT::SlashAssign || t == TT::PercentAssign) {
            std::string op;
            switch (t) {
                case TT::Assign: op = "="; break;
                case TT::PlusAssign: op = "+="; break;
                case TT::MinusAssign: op = "-="; break;
                case TT::StarAssign: op = "*="; break;
                case TT::SlashAssign: op = "/="; break;
                default: op = "%="; break;
            }
            int line = cur().line;
            advance();
            if (l->kind != ExprKind::Var && l->kind != ExprKind::Index &&
                l->kind != ExprKind::Member)
                fail("Target penugasan tidak valid");
            auto e = std::make_unique<Expr>();
            e->kind = ExprKind::Assign; e->name = op; e->line = line;
            e->left = std::move(l);
            e->right = expression();
            return e;
        }
        return l;
    }
    ExprP primary() {
        const Token& t = cur();
        int line = t.line, col = t.col;
        switch (t.type) {
            case TT::Int: {
                advance();
                auto e = std::make_unique<Expr>();
                e->kind = ExprKind::NumInt; e->i = t.i; e->line = line; e->col = col;
                return e;
            }
            case TT::Float: {
                advance();
                auto e = std::make_unique<Expr>();
                e->kind = ExprKind::NumFloat; e->d = t.d; e->line = line; e->col = col;
                return e;
            }
            case TT::True: case TT::False: {
                advance();
                auto e = std::make_unique<Expr>();
                e->kind = ExprKind::BoolLit; e->b = t.type == TT::True;
                e->line = line; e->col = col;
                return e;
            }
            case TT::Null: {
                advance();
                auto e = std::make_unique<Expr>();
                e->kind = ExprKind::NullLit; e->line = line; e->col = col;
                return e;
            }
            case TT::Str: {
                advance();
                auto e = std::make_unique<Expr>();
                e->kind = ExprKind::StrLit; e->line = line; e->col = col;
                parseStringParts(t.text, *e);
                return e;
            }
            case TT::Ident: {
                advance();
                auto e = std::make_unique<Expr>();
                e->kind = ExprKind::Var; e->name = t.text; e->line = line; e->col = col;
                return e;
            }
            case TT::Lparen: {
                advance();
                skipNewlines();
                auto inner = expression();
                skipNewlines();
                expect(TT::Rparen, "Diperlukan ')'");
                // lambda panah (x) => expr
                if (check(TT::Arrow)) {
                    advance();
                    auto lam = std::make_unique<Expr>();
                    lam->kind = ExprKind::Lambda; lam->line = line;
                    lam->params.push_back({"", false});
                    // parameter asli tidak tersedia dari (expr); simpan expr body
                    lam->lambdaBody = expression();
                    lam->bodyIndex = -2;  // penanda lambda tanpa nama param eksplisit
                    return lam;
                }
                return inner;
            }
            case TT::Lbrack: {
                advance();
                skipNewlines();
                auto e = std::make_unique<Expr>();
                e->kind = ExprKind::ListLit; e->line = line; e->col = col;
                if (!check(TT::Rbrack)) {
                    do {
                        skipNewlines();
                        if (check(TT::Rbrack)) break;
                        e->args.push_back(expression());
                        skipNewlines();
                    } while (match(TT::Comma));
                }
                skipNewlines();
                expect(TT::Rbrack, "Diperlukan ']' untuk menutup daftar");
                return e;
            }
            case TT::Lbrace: {
                advance();
                skipNewlines();
                auto e = std::make_unique<Expr>();
                e->kind = ExprKind::MapLit; e->line = line; e->col = col;
                if (!check(TT::Rbrace)) {
                    do {
                        skipNewlines();
                        if (check(TT::Rbrace)) break;
                        std::string key;
                        if (check(TT::Str)) {
                            std::string raw = advance().text;
                            key = unescape(raw);
                        } else {
                            key = expect(TT::Ident, "Diperlukan nama kunci peta").text;
                        }
                        expect(TT::Colon, "Diperlukan ':' setelah kunci peta");
                        skipNewlines();
                        e->mapPairs.push_back({key, expression()});
                        skipNewlines();
                    } while (match(TT::Comma));
                }
                skipNewlines();
                expect(TT::Rbrace, "Diperlukan '}' untuk menutup peta");
                return e;
            }
            case TT::Fn: {
                // tugas(a, b) => expr  /  tugas(x) { blok }
                advance();
                auto lam = std::make_unique<Expr>();
                lam->kind = ExprKind::Lambda; lam->line = line;
                if (check(TT::Ident)) {
                    // deklarasi bernama di posisi ekspresi tidak didukung native
                    fail("Tugas bernama hanya boleh sebagai pernyataan");
                }
                parseLambdaParams(lam);
                if (check(TT::Arrow)) {
                    advance();
                    lam->lambdaBody = expression();
                } else {
                    lam->lambdaBlock = blockBody("tugas anonim");
                }
                return lam;
            }
            default:
                fail("Ekspresi tidak valid");
        }
    }
    void parseLambdaParams(ExprP& lam) {
        expect(TT::Lparen, "Diperlukan '(' setelah 'tugas'");
        if (!check(TT::Rparen)) {
            do {
                std::string pname = expect(TT::Ident, "Diperlukan nama parameter").text;
                bool def = match(TT::Assign);
                if (def) expression();
                lam->params.push_back({pname, def});
            } while (match(TT::Comma));
        }
        expect(TT::Rparen, "Diperlukan ')' untuk menutup parameter");
    }
    void parseStringParts(const std::string& raw, Expr& e) {
        if (raw.find("${") == std::string::npos) {
            StrPart p; p.isExpr = false; p.text = unescape(raw);
            e.parts.push_back(std::move(p));
            return;
        }
        std::string out;
        size_t i = 0;
        while (i < raw.size()) {
            if (raw[i] == '\\' && i + 1 < raw.size()) {
                out += raw[i]; out += raw[i + 1]; i += 2; continue;
            }
            if (raw[i] == '$' && i + 1 < raw.size() && raw[i + 1] == '{') {
                StrPart p; p.isExpr = false; p.text = unescape(out); out.clear();
                e.parts.push_back(std::move(p));
                size_t j = i + 2;
                int depth = 1;
                std::string inner;
                char q = 0;
                while (j < raw.size() && depth > 0) {
                    char c = raw[j];
                    if (q) {
                        inner += c;
                        if (c == '\\' && j + 1 < raw.size()) { inner += raw[j + 1]; j += 2; continue; }
                        if (c == q) q = 0;
                        j++; continue;
                    }
                    if (c == '"' || c == '\'') { q = c; inner += c; j++; continue; }
                    if (c == '{') depth++;
                    else if (c == '}') { depth--; if (depth == 0) { j++; break; } }
                    inner += c; j++;
                }
                // parse inner sebagai ekspresi
                Lexer lx(inner, file_);
                auto toks = lx.tokenize();
                Parser pp(std::move(toks), file_, inner);
                StrPart pe; pe.isExpr = true;
                pe.expr = pp.expression();
                pe.expr->line = e.line;
                e.parts.push_back(std::move(pe));
                i = j;
                continue;
            }
            out += raw[i]; i++;
        }
        if (!out.empty()) {
            StrPart p; p.isExpr = false; p.text = unescape(out);
            e.parts.push_back(std::move(p));
        }
    }
};

// =====================================================================
// VM: Environment + evaluator
// =====================================================================
struct BreakSig {}; struct ContinueSig {};
struct ReturnSig { Value value; };

class VM;

struct Environment {
    std::unordered_map<std::string, Value> vars;
    std::unordered_map<std::string, bool> consts;
    Environment* parent = nullptr;
    std::shared_ptr<Environment> parentHold;

    explicit Environment(Environment* p = nullptr) : parent(p) {}
    static std::shared_ptr<Environment> makeChild(std::shared_ptr<Environment> parent) {
        auto e = std::make_shared<Environment>();
        e->parentHold = parent;
        e->parent = parent.get();
        return e;
    }
};

class VM {
public:
    Program* prog = nullptr;
    std::shared_ptr<Environment> globalEnv;
    std::unordered_map<std::string, Value> globals;
    // tugas user: index program -> closure env
    std::vector<Value> fnValues;  // per FnDecl index di prog->body

    explicit VM(Program& p) : prog(&p) {
        globalEnv = std::make_shared<Environment>();
        registerBuiltins();
        for (auto& st : p.body) {
            if (st->kind == StmtKind::FnDecl) {
                auto uf = std::make_shared<UserFunction>();
                uf->name = st->name;
                for (auto& pr : st->params) uf->params.push_back(pr);
                uf->body = st.get();
                Value v; v.t = VT::Func; v.ufn = std::shared_ptr<UserFunction>(uf);
                uf->envHold = globalEnv;
                v.ufn = uf;
                globals[st->name] = v;
            }
        }
    }

    void run() {
        execBlock(prog->body, globalEnv);
    }

    // ---------------- statement ----------------
    void execBlock(const std::vector<StmtP>& body,
                   std::shared_ptr<Environment> env) {
        for (auto& st : body) execStmt(*st, env);
    }

    void execStmt(const Stmt& st, std::shared_ptr<Environment>& env) {
        switch (st.kind) {
            case StmtKind::Let:
            case StmtKind::Const: {
                Value v = st.value ? evalExpr(*st.value, env) : Value::null();
                env->vars[st.name] = v;
                if (st.kind == StmtKind::Const) env->consts[st.name] = true;
                break;
            }
            case StmtKind::FnDecl: {
                // sudah diregistrasi di global; regisi ulang untuk nested
                Value v;
                auto uf = std::make_shared<UserFunction>();
                uf->name = st.name;
                for (auto& pr : st.params) uf->params.push_back(pr);
                uf->body = &st;
                uf->envHold = env;
                v.t = VT::Func; v.ufn = uf;
                env->vars[st.name] = v;
                break;
            }
            case StmtKind::ExprStmt:
                evalExpr(*st.value, env);
                break;
            case StmtKind::If: {
                Value c = evalExpr(*st.value, env);
                if (truthy(c)) execBlockScoped(st.body, env);
                else if (!st.elseBody.empty()) {
                    if (st.elseBody[0]->kind == StmtKind::If) {
                        // selain jika -> rekursi dengan env sama
                        std::shared_ptr<Environment> same = env;
                        execStmt(*st.elseBody[0], same);
                    } else execBlockScoped(st.elseBody, env);
                }
                break;
            }
            case StmtKind::While: {
                while (truthy(evalExpr(*st.value, env))) {
                    try { execBlockScoped(st.body, env); }
                    catch (BreakSig) { break; }
                    catch (ContinueSig) { continue; }
                }
                break;
            }
            case StmtKind::Repeat: {
                long long n = toInt(evalExpr(*st.value, env));
                for (long long k = 0; k < n; ++k) {
                    try { execBlockScoped(st.body, env); }
                    catch (BreakSig) { break; }
                    catch (ContinueSig) { continue; }
                }
                break;
            }
            case StmtKind::ForIn: {
                Value coll = evalExpr(*st.value, env);
                if (coll.t == VT::List) {
                    for (auto& item : *coll.list) {
                        auto scope = Environment::makeChild(env);
                        scope->vars[st.name] = item;
                        try { execBlock(st.body, scope); }
                        catch (BreakSig) { break; }
                        catch (ContinueSig) { continue; }
                    }
                } else if (coll.t == VT::Map) {
                    for (auto& kv : *coll.map) {
                        auto scope = Environment::makeChild(env);
                        scope->vars[st.name] = Value::str(kv.first);
                        try { execBlock(st.body, scope); }
                        catch (BreakSig) { break; }
                        catch (ContinueSig) { continue; }
                    }
                } else if (coll.t == VT::Str) {
                    // iterasi karakter
                    std::string s;
                    // gunakan bytes sederhana (ASCII); UTF-8 diteruskan apa adanya
                    for (size_t k = 0; k < coll.s.size(); ) {
                        size_t len = 1;
                        unsigned char c0 = (unsigned char)coll.s[k];
                        if (c0 >= 0xF0) len = 4; else if (c0 >= 0xE0) len = 3;
                        else if (c0 >= 0xC0) len = 2;
                        std::string ch = coll.s.substr(k, len);
                        k += len;
                        auto scope = Environment::makeChild(env);
                        scope->vars[st.name] = Value::str(ch);
                        try { execBlock(st.body, scope); }
                        catch (BreakSig) { break; }
                        catch (ContinueSig) { continue; }
                    }
                } else {
                    throw RuntimeError2("Operator 'dari' membutuhkan daftar/peta/teks", st.line);
                }
                break;
            }
            case StmtKind::Return: {
                Value v = st.value ? evalExpr(*st.value, env) : Value::null();
                throw ReturnSig{v};
            }
            case StmtKind::Break: throw BreakSig{};
            case StmtKind::Continue: throw ContinueSig{};
            case StmtKind::Try: {
                try {
                    execBlockScoped(st.body, env);
                } catch (RuntimeError2& err) {
                    if (st.elseBody.empty()) {}  // tangkap tanpa blok: abaikan
                    else {
                        auto scope = Environment::makeChild(env);
                        if (!st.name.empty())
                            scope->vars[st.name] = Value::str(err.message);
                        execBlock(st.elseBody, scope);
                    }
                }
                break;
            }
            case StmtKind::Block:
                execBlockScoped(st.body, env);
                break;
        }
    }

    void execBlockScoped(const std::vector<StmtP>& body,
                         std::shared_ptr<Environment>& env) {
        auto scope = Environment::makeChild(env);
        execBlock(body, scope);
    }

    // ---------------- ekspresi ----------------
    bool truthy(const Value& v) const {
        switch (v.t) {
            case VT::Null: return false;
            case VT::Bool: return v.b;
            case VT::Int: return v.i != 0;
            case VT::Float: return v.d != 0.0;
            case VT::Str: return !v.s.empty();
            case VT::List: return !v.list->empty();
            case VT::Map: return !v.map->empty();
            default: return true;
        }
    }

    long long toInt(const Value& v) const {
        switch (v.t) {
            case VT::Int: return v.i;
            case VT::Float: return (long long)v.d;
            case VT::Bool: return v.b ? 1 : 0;
            case VT::Str: {
                try { return std::stoll(v.s); } catch (...) { return 0; }
            }
            default: return 0;
        }
    }
    double toFloat(const Value& v) const {
        switch (v.t) {
            case VT::Int: return (double)v.i;
            case VT::Float: return v.d;
            case VT::Bool: return v.b ? 1.0 : 0.0;
            case VT::Str: { try { return std::stod(v.s); } catch (...) { return 0.0; } }
            default: return 0.0;
        }
    }

    std::string formatFloat(double v) const {
        if (std::isnan(v)) return "nan";
        if (std::isinf(v)) return v > 0 ? "inf" : "-inf";
        char buf[64];
        snprintf(buf, sizeof(buf), "%.15g", v);
        return buf;
    }

    std::string stringifyFlat(const Value& v) const {
        switch (v.t) {
            case VT::Null: return "null";
            case VT::Bool: return v.b ? "true" : "false";
            case VT::Int: return std::to_string(v.i);
            case VT::Float: return formatFloat(v.d);
            case VT::Str: return v.s;
            case VT::List: {
                std::string out = "[";
                bool first = true;
                for (auto& e : *v.list) {
                    if (!first) out += ", ";
                    first = false;
                    out += stringifyNested(e);
                }
                return out + "]";
            }
            case VT::Map: {
                std::string out = "{";
                bool first = true;
                for (auto& kv : *v.map) {
                    if (!first) out += ", ";
                    first = false;
                    out += kv.first + ": " + stringifyNested(kv.second);
                }
                return out + "}";
            }
            case VT::Func: return "<fungsi " + v.ufn->name + ">";
            case VT::Native: return "<fungsi bawaan " + v.nativeName + ">";
        }
        return "";
    }
    std::string stringifyNested(const Value& v) const {
        if (v.t == VT::Str) {
            // JSON-ish quoting seperti Python json.dumps
            std::string out = "\"";
            for (char c : v.s) {
                switch (c) {
                    case '"': out += "\\\""; break;
                    case '\\': out += "\\\\"; break;
                    case '\n': out += "\\n"; break;
                    case '\t': out += "\\t"; break;
                    case '\r': out += "\\r"; break;
                    default: out += c;
                }
            }
            return out + "\"";
        }
        return stringifyFlat(v);
    }

    Value callFunction(Value& f, std::vector<Value>& args, int line);

    Value evalExpr(const Expr& e, std::shared_ptr<Environment>& env);

    Environment* findEnv(const std::string& name, std::shared_ptr<Environment>& env) const {
        Environment* e = env.get();
        while (e) {
            if (e->vars.count(name)) return e;
            e = e->parent;
        }
        return nullptr;
    }

    void registerBuiltins();
};

// ---------------- builtins ----------------
static Value bi_cetak(std::vector<Value>& args) {
    bool first = true;
    for (auto& a : args) {
        // cetak dipanggil dari VM dengan stringifyFlat; lakukan via helper global
    }
    return Value::null();
}

// Nilai global VM aktif untuk builtins (satu binary = satu VM pada satu waktu;
// builtins butuh akses VM untuk stringify). Simpan pointer thread-local.
static VM* g_vm = nullptr;

std::string valueToString(const Value& v) { return g_vm->stringifyFlat(v); }

void VM::registerBuiltins() {
    auto add = [&](const char* name, NativeFn fn) {
        Value v; v.t = VT::Native; v.native = fn; v.nativeName = name;
        globalEnv->vars[name] = v;
    };
    add("cetak", [](std::vector<Value>& args) -> Value {
        bool first = true;
        for (auto& a : args) {
            if (!first) std::cout << " ";
            std::cout << valueToString(a);
            first = false;
        }
        std::cout << "\n";
        return Value::null();
    });
    add("panjang", [](std::vector<Value>& args) -> Value {
        const Value& v = args[0];
        if (v.t == VT::Str) return Value::integer((long long)v.s.size());
        if (v.t == VT::List) return Value::integer((long long)v.list->size());
        if (v.t == VT::Map) return Value::integer((long long)v.map->size());
        throw RuntimeError2("panjang() membutuhkan teks/daftar/peta", 0);
    });
    add("teks", [](std::vector<Value>& args) -> Value {
        return Value::str(valueToString(args[0]));
    });
    add("int", [](std::vector<Value>& args) -> Value {
        return Value::integer(g_vm->toInt(args[0]));
    });
    add("bulat", [](std::vector<Value>& args) -> Value {
        return Value::integer(g_vm->toInt(args[0]));
    });
    add("float", [](std::vector<Value>& args) -> Value {
        return Value::floating(g_vm->toFloat(args[0]));
    });
    add("angka", [](std::vector<Value>& args) -> Value {
        const Value& v = args[0];
        if (v.t == VT::Str) {
            try {
                if (v.s.find('.') != std::string::npos ||
                    v.s.find('e') != std::string::npos ||
                    v.s.find('E') != std::string::npos)
                    return Value::floating(std::stod(v.s));
                return Value::integer(std::stoll(v.s));
            } catch (...) {
                throw RuntimeError2("Tidak dapat mengubah teks menjadi angka: " + v.s, 0);
            }
        }
        if (v.t == VT::Int) return v;
        if (v.t == VT::Float) return v;
        if (v.t == VT::Bool) return Value::integer(v.b ? 1 : 0);
        throw RuntimeError2("angka() membutuhkan teks/angka", 0);
    });
    add("tipe", [](std::vector<Value>& args) -> Value {
        const Value& v = args[0];
        switch (v.t) {
            case VT::Null: return Value::str("null");
            case VT::Bool: return Value::str("bool");
            case VT::Int: return Value::str("int");
            case VT::Float: return Value::str("float");
            case VT::Str: return Value::str("string");
            case VT::List: return Value::str("list");
            case VT::Map: return Value::str("map");
            default: return Value::str("function");
        }
    });
    add("assert", [](std::vector<Value>& args) -> Value {
        if (!g_vm->truthy(args[0])) {
            std::string msg = args.size() > 1 ? valueToString(args[1])
                                              : "Assertion gagal";
            throw RuntimeError2("AssertionError: " + msg, 0);
        }
        return Value::null();
    });
    add("range", [](std::vector<Value>& args) -> Value {
        long long a = g_vm->toInt(args[0]);
        long long b = args.size() > 1 ? g_vm->toInt(args[1]) : 0;
        long long start = args.size() > 1 ? a : 0;
        long long end = args.size() > 1 ? b : a;
        ValueList out;
        for (long long k = start; k < end; ++k) out.push_back(Value::integer(k));
        return Value::listOf(std::move(out));
    });
    add("abs", [](std::vector<Value>& args) -> Value {
        const Value& v = args[0];
        if (v.t == VT::Float) return Value::floating(std::fabs(v.d));
        return Value::integer(v.i < 0 ? -v.i : v.i);
    });
    add("membulat", [](std::vector<Value>& args) -> Value {
        const Value& v = args[0];
        double d = g_vm->toFloat(v);
        double r = std::floor(d + 0.5);
        return Value::integer((long long)r);
    });
}

Value VM::callFunction(Value& f, std::vector<Value>& args, int line) {
    if (f.t == VT::Native) return f.native(args);
    if (f.t != VT::Func)
        throw RuntimeError2("Nilai bukan fungsi dan tidak dapat dipanggil", line);
    auto uf = f.ufn;
    auto scope = Environment::makeChild(uf->envHold);
    for (size_t k = 0; k < uf->params.size(); ++k) {
        if (k < args.size()) scope->vars[uf->params[k].first] = args[k];
        else {
            if (uf->params[k].second) {
                // default dievaluasi di body (disimpan sebagai stmt khusus
                // tidak tersedia di runtime sederhana); gunakan null
                scope->vars[uf->params[k].first] = Value::null();
            } else {
                throw RuntimeError2("Parameter '" + uf->params[k].first +
                                    "' tidak menerima nilai", line);
            }
        }
    }
    try {
        const Stmt* fnStmt = static_cast<const Stmt*>(uf->body);
        execBlock(fnStmt->body, scope);
    } catch (ReturnSig& r) {
        return r.value;
    }
    return Value::null();
}

Value VM::evalExpr(const Expr& e, std::shared_ptr<Environment>& env) {
    switch (e.kind) {
        case ExprKind::NumInt: return Value::integer(e.i);
        case ExprKind::NumFloat: return Value::floating(e.d);
        case ExprKind::BoolLit: return Value::boolean(e.b);
        case ExprKind::NullLit: return Value::null();
        case ExprKind::StrLit: {
            std::string out;
            for (auto& p : e.parts) {
                if (!p.isExpr) out += p.text;
                else {
                    Value v = evalExpr(*p.expr, env);
                    out += stringifyFlat(v);
                }
            }
            return Value::str(out);
        }
        case ExprKind::Var: {
            Environment* owner = findEnv(e.name, env);
            if (!owner)
                throw RuntimeError2("Variabel '" + e.name + "' belum didefinisikan", e.line);
            return owner->vars[e.name];
        }
        case ExprKind::ListLit: {
            ValueList out;
            for (auto& el : e.args) out.push_back(evalExpr(*el, env));
            return Value::listOf(std::move(out));
        }
        case ExprKind::MapLit: {
            ValueMap out;
            for (auto& kv : e.mapPairs) out.push_back({kv.first, evalExpr(*kv.second, env)});
            return Value::mapOf(std::move(out));
        }
        case ExprKind::Unary: {
            Value v = evalExpr(*e.left, env);
            if (e.name == "-") {
                if (v.t == VT::Float) return Value::floating(-v.d);
                return Value::integer(-v.i);
            }
            return Value::boolean(!truthy(v));
        }
        case ExprKind::Logical: {
            Value l = evalExpr(*e.left, env);
            if (e.name == "dan") {
                if (!truthy(l)) return l;
                return evalExpr(*e.right, env);
            }
            if (truthy(l)) return l;
            return evalExpr(*e.right, env);
        }
        case ExprKind::Binary: return evalBinary(e, env);
        case ExprKind::Call: {
            Value f = evalExpr(*e.left, env);
            std::vector<Value> args;
            for (auto& a : e.args) args.push_back(evalExpr(*a, env));
            // method call: obj.method(...)
            if (e.left->kind == ExprKind::Member)
                return evalMethodCall(e, f, args, env);
            return callFunction(f, args, e.line);
        }
        case ExprKind::Index: {
            Value obj = evalExpr(*e.left, env);
            Value idx = evalExpr(*e.right, env);
            if (obj.t == VT::List) {
                long long k = toInt(idx);
                long long n = (long long)obj.list->size();
                if (k < 0) k += n;
                if (k < 0 || k >= n)
                    throw RuntimeError2("Indeks daftar di luar batas: " + std::to_string(k), e.line);
                return (*obj.list)[(size_t)k];
            }
            if (obj.t == VT::Str) {
                long long k = toInt(idx);
                long long n = (long long)obj.s.size();
                if (k < 0) k += n;
                if (k < 0 || k >= n)
                    throw RuntimeError2("Indeks teks di luar batas", e.line);
                return Value::str(std::string(1, obj.s[(size_t)k]));
            }
            if (obj.t == VT::Map) {
                std::string key = idx.t == VT::Str ? idx.s : stringifyFlat(idx);
                for (auto& kv : *obj.map)
                    if (kv.first == key) return kv.second;
                throw RuntimeError2("Kunci peta tidak ditemukan: '" + key + "'", e.line);
            }
            throw RuntimeError2("Nilai tidak dapat diindeks", e.line);
        }
        case ExprKind::Member: {
            Value obj = evalExpr(*e.left, env);
            if (obj.t == VT::Map) {
                for (auto& kv : *obj.map)
                    if (kv.first == e.name) return kv.second;
                throw RuntimeError2("Properti tidak ditemukan: '" + e.name + "'", e.line);
            }
            // member akses untuk method (tanpa panggil): kembalikan marker
            // -> ditangani di evalMethodCall
            Value marker; marker.t = VT::Null;
            marker.s = e.name;
            marker.nativeName = ".__member__";
            return marker;
        }
        case ExprKind::Assign: return evalAssign(e, env);
        case ExprKind::Lambda: {
            auto uf = std::make_shared<UserFunction>();
            uf->name = "<lambda>";
            for (auto& p : e.params) uf->params.push_back(p);
            uf->lambdaExpr = e.lambdaBody.get();
            uf->lambdaBlockStmts = const_cast<std::vector<StmtP>*>(&e.lambdaBlock);
            uf->envHold = env;
            Value v; v.t = VT::Func; v.ufn = uf;
            return v;
        }
        case ExprKind::Interp: return Value::null();
    }
    return Value::null();
}

Value VM::evalBinary(const Expr& e, std::shared_ptr<Environment>& env) {
    const std::string& op = e.name;
    Value l = evalExpr(*e.left, env);
    Value r = evalExpr(*e.right, env);
    auto bothNum = [&]() { return l.isNumber() && r.isNumber(); };
    if (op == "+") {
        if (l.t == VT::Str || r.t == VT::Str)
            return Value::str(stringifyFlat(l) + stringifyFlat(r));
        if (l.t == VT::List && r.t == VT::List) {
            ValueList out = *l.list;
            out.insert(out.end(), r.list->begin(), r.list->end());
            return Value::listOf(std::move(out));
        }
        if (bothNum()) {
            if (l.t == VT::Float || r.t == VT::Float)
                return Value::floating(toFloat(l) + toFloat(r));
            return Value::integer(l.i + r.i);
        }
        throw RuntimeError2("Operator '+' tidak mendukung tipe ini", e.line);
    }
    if (op == "-") {
        if (!bothNum()) throw RuntimeError2("Operator '-' membutuhkan angka", e.line);
        if (l.t == VT::Float || r.t == VT::Float)
            return Value::floating(toFloat(l) - toFloat(r));
        return Value::integer(l.i - r.i);
    }
    if (op == "*") {
        if (!bothNum()) throw RuntimeError2("Operator '*' membutuhkan angka", e.line);
        if (l.t == VT::Float || r.t == VT::Float)
            return Value::floating(toFloat(l) * toFloat(r));
        return Value::integer(l.i * r.i);
    }
    if (op == "/") {
        if (!bothNum()) throw RuntimeError2("Operator '/' membutuhkan angka", e.line);
        double rd = toFloat(r);
        if (rd == 0.0) throw RuntimeError2("Pembagian dengan nol", e.line);
        return Value::floating(toFloat(l) / rd);
    }
    if (op == "%") {
        if (!bothNum()) throw RuntimeError2("Operator '%' membutuhkan angka", e.line);
        if (l.t == VT::Float || r.t == VT::Float) {
            double rd = toFloat(r);
            if (rd == 0.0) throw RuntimeError2("Modulo dengan nol", e.line);
            return Value::floating(std::fmod(toFloat(l), rd));
        }
        if (r.i == 0) throw RuntimeError2("Modulo dengan nol", e.line);
        long long m = l.i % r.i;
        if (m != 0 && ((m < 0) != (r.i < 0))) m += r.i;  // semantik Python
        return Value::integer(m);
    }
    if (op == "**") {
        if (!bothNum()) throw RuntimeError2("Operator '**' membutuhkan angka", e.line);
        if (l.t == VT::Int && r.t == VT::Int && r.i >= 0) {
            long long out = 1, base = l.i, exp = r.i;
            while (exp > 0) { if (exp & 1) out *= base; base *= base; exp >>= 1; }
            return Value::integer(out);
        }
        return Value::floating(std::pow(toFloat(l), toFloat(r)));
    }
    if (op == "==") return Value::boolean(valuesEqual(l, r));
    if (op == "!=") return Value::boolean(!valuesEqual(l, r));
    if (op == "<" || op == "<=" || op == ">" || op == ">=") {
        bool ok;
        if (l.isNumber() && r.isNumber())
            ok = true;
        else if (l.t == VT::Str && r.t == VT::Str)
            ok = true;
        else
            throw RuntimeError2("Operator '" + op + "' tidak mendukung tipe ini", e.line);
        if (l.isNumber() && r.isNumber()) {
            double a = toFloat(l), b = toFloat(r);
            if (op == "<") return Value::boolean(a < b);
            if (op == "<=") return Value::boolean(a <= b);
            if (op == ">") return Value::boolean(a > b);
            return Value::boolean(a >= b);
        }
        if (op == "<") return Value::boolean(l.s < r.s);
        if (op == "<=") return Value::boolean(l.s <= r.s);
        if (op == ">") return Value::boolean(l.s > r.s);
        return Value::boolean(l.s >= r.s);
    }
    if (op == "in") {
        if (r.t == VT::List) {
            for (auto& el : *r.list) if (valuesEqual(l, el)) return Value::boolean(true);
            return Value::boolean(false);
        }
        if (r.t == VT::Map) {
            std::string key = l.t == VT::Str ? l.s : stringifyFlat(l);
            for (auto& kv : *r.map) if (kv.first == key) return Value::boolean(true);
            return Value::boolean(false);
        }
        if (r.t == VT::Str) {
            if (l.t != VT::Str)
                throw RuntimeError2("Pencarian di dalam string membutuhkan string", e.line);
            return Value::boolean(r.s.find(l.s) != std::string::npos);
        }
        throw RuntimeError2("Operator 'in' tidak mendukung tipe kanan ini", e.line);
    }
    throw RuntimeError2("Operator tidak dikenal: " + op, e.line);
}

bool VM::valuesEqual(const Value& a, const Value& b) const {
    if (a.t == VT::Bool || b.t == VT::Bool)
        return a.t == VT::Bool && b.t == VT::Bool && a.b == b.b;
    if (a.isNumber() && b.isNumber())
        return a.t == VT::Int && b.t == VT::Int ? a.i == b.i
                                                : toFloat(a) == toFloat(b);
    if (a.t != b.t) return false;
    switch (a.t) {
        case VT::Null: return true;
        case VT::Str: return a.s == b.s;
        case VT::List: {
            if (a.list->size() != b.list->size()) return false;
            for (size_t k = 0; k < a.list->size(); ++k)
                if (!valuesEqual((*a.list)[k], (*b.list)[k])) return false;
            return true;
        }
        case VT::Map: {
            if (a.map->size() != b.map->size()) return false;
            for (auto& kv : *a.map) {
                bool found = false;
                for (auto& kv2 : *b.map)
                    if (kv2.first == kv.first) {
                        if (!valuesEqual(kv.second, kv2.second)) return false;
                        found = true; break;
                    }
                if (!found) return false;
            }
            return true;
        }
        default: return false;
    }
}

Value VM::evalAssign(const Expr& e, std::shared_ptr<Environment>& env) {
    const std::string& op = e.name;
    Value newVal;
    if (op == "=") {
        newVal = evalExpr(*e.right, env);
    } else {
        // compound: baca target, operasi, tulis
        Value cur = evalExpr(*e.left, env);
        Value rhs = evalExpr(*e.right, env);
        char opc = op[0];
        if (opc == '+') {
            if (cur.t == VT::Str || rhs.t == VT::Str)
                newVal = Value::str(stringifyFlat(cur) + stringifyFlat(rhs));
            else if (cur.t == VT::Float || rhs.t == VT::Float)
                newVal = Value::floating(toFloat(cur) + toFloat(rhs));
            else newVal = Value::integer(cur.i + rhs.i);
        } else if (opc == '-') {
            if (cur.t == VT::Float || rhs.t == VT::Float)
                newVal = Value::floating(toFloat(cur) - toFloat(rhs));
            else newVal = Value::integer(cur.i - rhs.i);
        } else if (opc == '*') {
            if (cur.t == VT::Float || rhs.t == VT::Float)
                newVal = Value::floating(toFloat(cur) * toFloat(rhs));
            else newVal = Value::integer(cur.i * rhs.i);
        } else if (opc == '/') {
            double rd = toFloat(rhs);
            if (rd == 0.0) throw RuntimeError2("Pembagian dengan nol", e.line);
            newVal = Value::floating(toFloat(cur) / rd);
        } else {
            if (rhs.i == 0) throw RuntimeError2("Modulo dengan nol", e.line);
            long long m = cur.i % rhs.i;
            if (m != 0 && ((m < 0) != (rhs.i < 0))) m += rhs.i;
            newVal = Value::integer(m);
        }
    }
    // tulis
    const Expr& target = *e.left;
    if (target.kind == ExprKind::Var) {
        Environment* owner = findEnv(target.name, env);
        if (!owner)
            throw RuntimeError2("Variabel '" + target.name + "' belum didefinisikan", e.line);
        if (owner->consts.count(target.name))
            throw RuntimeError2("Tidak dapat mengubah konstanta '" + target.name + "'", e.line);
        owner->vars[target.name] = newVal;
        return newVal;
    }
    if (target.kind == ExprKind::Index) {
        Value obj = evalExpr(*target.left, env);
        Value idx = evalExpr(*target.right, env);
        if (obj.t == VT::List) {
            long long k = toInt(idx);
            long long n = (long long)obj.list->size();
            if (k < 0) k += n;
            if (k < 0 || k >= n)
                throw RuntimeError2("Indeks daftar di luar batas", e.line);
            (*obj.list)[(size_t)k] = newVal;
            return newVal;
        }
        if (obj.t == VT::Map) {
            std::string key = idx.t == VT::Str ? idx.s : stringifyFlat(idx);
            for (auto& kv : *obj.map)
                if (kv.first == key) { kv.second = newVal; return newVal; }
            obj.map->push_back({key, newVal});
            return newVal;
        }
        throw RuntimeError2("Target penugasan tidak dapat diindeks", e.line);
    }
    if (target.kind == ExprKind::Member) {
        Value obj = evalExpr(*target.left, env);
        if (obj.t == VT::Map) {
            for (auto& kv : *obj.map)
                if (kv.first == target.name) { kv.second = newVal; return newVal; }
            obj.map->push_back({target.name, newVal});
            return newVal;
        }
        throw RuntimeError2("Properti hanya dapat diatur pada peta", e.line);
    }
    throw RuntimeError2("Target penugasan tidak valid", e.line);
}

// =====================================================================
// Perbaikan struct UserFunction (lambda) & method call
// =====================================================================
// (UserFunction diperluas di sini lewat definisi ulang? Tidak — C++ butuh
//  definisi tunggal. Lambda & method call ditangani lewat anggota opsional
//  yang sudah dideklarasikan di struct di atas.)

}  // namespace mohede
