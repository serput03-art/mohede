#pragma once
// =====================================================================
// mohede_lexer.hpp — Lexer (Tokenizer) Mohede v2.6.0
// Paritas penuh dengan mohede/lexer.py (dwibahasa, raw & triple strings,
// UTF-8 BOM, ++/--, ..., .., ?, |, =>; kata Gaya Kertas tetap Ident).
// =====================================================================

#include <cctype>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <limits>
#include <string>
#include <unordered_map>
#include <vector>

#include "mohede_ast.hpp"

namespace mohede {

enum class TT {
    Newline, Eof, Ident,
    Int, Float, Str,
    Let, Const, Fn, If, Else, While, For, Repeat, Kali, Setiap, In,
    Return, Break, Continue, Try, Catch,
    True, False, Null,
    And, Or, Not,
    Component, Module, Import, As,
    Client, View,
    Jalankan, Latar, Izin, Syarat, Jamin, Reaktif, Kekal, Kompilasi,
    Gunakan, Paket, Async, Await, Match,
    Lparen, Rparen, Lbrace, Rbrace, Lbrack, Rbrack,
    Comma, Semi, Colon, Dot, Assign,
    Plus, Minus, Star, Slash, Percent,
    Eq, Ne, Lt, Le, Gt, Ge, Bang,
    PlusAssign, MinusAssign, StarAssign, SlashAssign, PercentAssign,
    AmpAssign, PipeAssign, CaretAssign, ShlAssign, ShrAssign,
    PlusPlus, MinusMinus,
    Power, Arrow, DotDot, Spread, Question, Coalesce, Pipe,
    Amp, Caret, Tilde, Shl, Shr,
    WrapPlus, WrapMinus, WrapStar,
    At, ColonColon, ThinArrow
};

struct Token {
    TT type = TT::Eof;
    std::string text;
    long long i = 0;
    double d = 0.0;
    int line = 1;
    int col = 1;
    bool isRaw = false;
    uint64_t u = 0;
    bool hasHighBit = false;
    int base = 10;
    std::string suffix;

    std::string describe() const {
        if (type == TT::Eof) return "akhir file";
        if (type == TT::Newline) return "akhir baris";
        return "'" + text + "'";
    }
};

inline const std::unordered_map<std::string, TT>& lexer_keywords() {
    static const std::unordered_map<std::string, TT> KW = {
        {"let", TT::Let}, {"var", TT::Let}, {"variabel", TT::Let}, {"buat", TT::Let},
        {"const", TT::Const}, {"konstanta", TT::Const}, {"tetap", TT::Const},
        {"fn", TT::Fn}, {"func", TT::Fn}, {"fungsi", TT::Fn}, {"function", TT::Fn},
        {"tugas", TT::Fn},
        {"if", TT::If}, {"jika", TT::If},
        {"else", TT::Else}, {"selainnya", TT::Else}, {"selain", TT::Else},
        {"while", TT::While}, {"saat", TT::While}, {"selama", TT::While},
        {"for", TT::For}, {"untuk", TT::For},
        {"ulangi", TT::Repeat}, {"kali", TT::Kali}, {"setiap", TT::Setiap},
        {"in", TT::In}, {"dari", TT::In}, {"dalam", TT::In},
        {"return", TT::Return}, {"kembalikan", TT::Return},
        {"break", TT::Break}, {"berhenti", TT::Break},
        {"continue", TT::Continue}, {"lanjut", TT::Continue},
        {"coba", TT::Try}, {"tangkap", TT::Catch},
        {"true", TT::True}, {"benar", TT::True}, {"True", TT::True},
        {"false", TT::False}, {"salah", TT::False}, {"False", TT::False},
        {"null", TT::Null}, {"kosong", TT::Null}, {"nil", TT::Null},
        {"and", TT::And}, {"dan", TT::And},
        {"or", TT::Or}, {"atau", TT::Or},
        {"not", TT::Not}, {"bukan", TT::Not},
        {"component", TT::Component}, {"komponen", TT::Component},
        {"module", TT::Module}, {"modul", TT::Module},
        {"import", TT::Import}, {"impor", TT::Import},
        {"as", TT::As}, {"sebagai", TT::As},
        {"klien", TT::Client},
        {"tampilan", TT::View},
        {"jalankan", TT::Jalankan}, {"latar", TT::Latar},
        {"izin", TT::Izin},
        {"syarat", TT::Syarat}, {"jamin", TT::Jamin},
        {"reaktif", TT::Reaktif}, {"kekal", TT::Kekal},
        {"kompilasi", TT::Kompilasi},
        {"gunakan", TT::Gunakan}, {"paket", TT::Paket},
        {"asinkron", TT::Async}, {"tunggu", TT::Await},
        {"cocokkan", TT::Match},
    };
    return KW;
}

inline void append_utf8_cp(std::string& out, unsigned int cp) {
    if (cp < 0x80) {
        out += static_cast<char>(cp);
    } else if (cp < 0x800) {
        out += static_cast<char>(0xC0 | (cp >> 6));
        out += static_cast<char>(0x80 | (cp & 0x3F));
    } else if (cp < 0x10000) {
        out += static_cast<char>(0xE0 | (cp >> 12));
        out += static_cast<char>(0x80 | ((cp >> 6) & 0x3F));
        out += static_cast<char>(0x80 | (cp & 0x3F));
    } else {
        out += static_cast<char>(0xF0 | (cp >> 18));
        out += static_cast<char>(0x80 | ((cp >> 12) & 0x3F));
        out += static_cast<char>(0x80 | ((cp >> 6) & 0x3F));
        out += static_cast<char>(0x80 | (cp & 0x3F));
    }
}

inline std::string unescape(const std::string& raw) {
    std::string out;
    out.reserve(raw.size());
    for (size_t i = 0; i < raw.size(); ++i) {
        if (raw[i] == '\\' && i + 1 < raw.size()) {
            char n = raw[i + 1];
            if (n == 'u' && i + 5 < raw.size()) {
                bool ok = true;
                unsigned int cp = 0;
                for (int k = 0; k < 4; ++k) {
                    char h = raw[i + 2 + k];
                    cp <<= 4;
                    if (h >= '0' && h <= '9') cp |= static_cast<unsigned int>(h - '0');
                    else if (h >= 'a' && h <= 'f') cp |= static_cast<unsigned int>(h - 'a' + 10);
                    else if (h >= 'A' && h <= 'F') cp |= static_cast<unsigned int>(h - 'A' + 10);
                    else { ok = false; break; }
                }
                if (ok) {
                    append_utf8_cp(out, cp);
                    i += 5;
                    continue;
                }
            }
            switch (n) {
                case 'n': out += '\n'; break;
                case 't': out += '\t'; break;
                case 'r': out += '\r'; break;
                case '0': out += '\0'; break;
                case '"': out += '"'; break;
                case '\'': out += '\''; break;
                case '$': out += '$'; break;
                case '\\': out += '\\'; break;
                default: out += n; break;
            }
            ++i;
        } else {
            out += raw[i];
        }
    }
    return out;
}

class Lexer {
public:
    Lexer(std::string src, std::string file = "<input>")
        : file_(std::move(file)) {
        strip_utf8_bom(src);
        src_ = normalize_newlines(src);
    }

    const std::string& normalizedSource() const { return src_; }

    std::vector<Token> tokenize() {
        std::vector<Token> out;
        const size_t n = src_.size();
        while (pos_ < n) {
            char c = src_[pos_];
            if (c == ' ' || c == '\t') { advance(); continue; }
            int line = line_, col = col_;
            if (c == '\n') {
                advance();
                out.push_back(makeTok(TT::Newline, "\n", line, col));
                continue;
            }
            if (c == '#' || (c == '/' && peek(1) == '/')) {
                while (pos_ < n && src_[pos_] != '\n') advance();
                continue;
            }
            if (c == '/' && peek(1) == '*') {
                advance(); advance();
                while (pos_ < n && !(src_[pos_] == '*' && peek(1) == '/')) advance();
                if (pos_ >= n) {
                    throw CompileError("Komentar blok /* tidak ditutup dengan */",
                                       line, col, "Error Leksikal", line_at(src_, line));
                }
                advance(); advance();
                continue;
            }
            // Raw strings: r"...", r'...', r"""...""", r'''...'''
            if ((c == 'r' || c == 'R') && (peek(1) == '"' || peek(1) == '\'')) {
                advance(); // skip r/R
                out.push_back(readString(line, col, true));
                continue;
            }
            if (c == '"' || c == '\'') {
                out.push_back(readString(line, col, false));
                continue;
            }
            if (std::isdigit(static_cast<unsigned char>(c))) {
                bool prevUnaryMinus = prevIsUnaryMinus(out);
                out.push_back(readNumber(line, col, prevUnaryMinus));
                continue;
            }
            if (isIdentStart(c)) {
                out.push_back(readIdent(line, col));
                continue;
            }
            if (pos_ + 2 < n) {
                std::string three = src_.substr(pos_, 3);
                TT t3 = TT::Eof;
                if (three == "...") t3 = TT::Spread;
                else if (three == "<<=") t3 = TT::ShlAssign;
                else if (three == ">>=") t3 = TT::ShrAssign;
                if (t3 != TT::Eof) {
                    advance(); advance(); advance();
                    out.push_back(makeTok(t3, three, line, col));
                    continue;
                }
            }
            if (pos_ + 1 < n) {
                std::string two = src_.substr(pos_, 2);
                TT mt = TT::Eof;
                if (two == "**") mt = TT::Power;
                else if (two == "==") mt = TT::Eq;
                else if (two == "!=") mt = TT::Ne;
                else if (two == "<=") mt = TT::Le;
                else if (two == ">=") mt = TT::Ge;
                else if (two == "+=") mt = TT::PlusAssign;
                else if (two == "-=") mt = TT::MinusAssign;
                else if (two == "*=") mt = TT::StarAssign;
                else if (two == "/=") mt = TT::SlashAssign;
                else if (two == "%=") mt = TT::PercentAssign;
                else if (two == "&=") mt = TT::AmpAssign;
                else if (two == "|=") mt = TT::PipeAssign;
                else if (two == "^=") mt = TT::CaretAssign;
                else if (two == "<<") mt = TT::Shl;
                else if (two == ">>") mt = TT::Shr;
                else if (two == "+%") mt = TT::WrapPlus;
                else if (two == "-%") mt = TT::WrapMinus;
                else if (two == "*%") mt = TT::WrapStar;
                else if (two == "::") mt = TT::ColonColon;
                else if (two == "->") mt = TT::ThinArrow;
                else if (two == "&&") mt = TT::And;
                else if (two == "||") mt = TT::Or;
                else if (two == "??") mt = TT::Coalesce;
                else if (two == "++") mt = TT::PlusPlus;
                else if (two == "--") mt = TT::MinusMinus;
                else if (two == "=>") mt = TT::Arrow;
                else if (two == "..") mt = TT::DotDot;
                if (mt != TT::Eof) {
                    advance(); advance();
                    out.push_back(makeTok(mt, two, line, col));
                    continue;
                }
            }
            TT st = TT::Eof;
            switch (c) {
                case '+': st = TT::Plus; break;
                case '-': st = TT::Minus; break;
                case '*': st = TT::Star; break;
                case '/': st = TT::Slash; break;
                case '%': st = TT::Percent; break;
                case '(': st = TT::Lparen; break;
                case ')': st = TT::Rparen; break;
                case '{': st = TT::Lbrace; break;
                case '}': st = TT::Rbrace; break;
                case '[': st = TT::Lbrack; break;
                case ']': st = TT::Rbrack; break;
                case ',': st = TT::Comma; break;
                case ';': st = TT::Semi; break;
                case ':': st = TT::Colon; break;
                case '.': st = TT::Dot; break;
                case '=': st = TT::Assign; break;
                case '<': st = TT::Lt; break;
                case '>': st = TT::Gt; break;
                case '!': st = TT::Bang; break;
                case '?': st = TT::Question; break;
                case '|': st = TT::Pipe; break;
                case '&': st = TT::Amp; break;
                case '^': st = TT::Caret; break;
                case '~': st = TT::Tilde; break;
                case '@': st = TT::At; break;
                default: break;
            }
            if (st == TT::Eof) {
                throw CompileError(std::string("Karakter tidak dikenal: '") + c + "'",
                                   line, col, "Error Leksikal", line_at(src_, line));
            }
            advance();
            out.push_back(makeTok(st, std::string(1, c), line, col));
        }
        out.push_back(makeTok(TT::Eof, "", line_, col_));
        return out;
    }

private:
    std::string src_;
    std::string file_;
    size_t pos_ = 0;
    int line_ = 1;
    int col_ = 1;

    static bool isIdentStart(char c) {
        unsigned char uc = static_cast<unsigned char>(c);
        return std::isalpha(uc) || c == '_' || c == '$' || uc >= 0x80;
    }
    static bool isIdentCont(char c) {
        unsigned char uc = static_cast<unsigned char>(c);
        return std::isalnum(uc) || c == '_' || c == '$' || uc >= 0x80;
    }
    char peek(size_t off = 0) const {
        return (pos_ + off < src_.size()) ? src_[pos_ + off] : '\0';
    }
    char advance() {
        char c = src_[pos_++];
        if (c == '\n') { ++line_; col_ = 1; } else { ++col_; }
        return c;
    }

    static Token makeTok(TT type, std::string text, int line, int col) {
        Token tok;
        tok.type = type;
        tok.text = std::move(text);
        tok.line = line;
        tok.col = col;
        return tok;
    }

    static bool canEndExpr(TT t) {
        switch (t) {
            case TT::Int:
            case TT::Float:
            case TT::Ident:
            case TT::Str:
            case TT::True:
            case TT::False:
            case TT::Null:
            case TT::Rparen:
            case TT::Rbrack:
            case TT::Rbrace:
            case TT::PlusPlus:
            case TT::MinusMinus:
                return true;
            default:
                return false;
        }
    }
    static bool prevIsUnaryMinus(const std::vector<Token>& out) {
        if (out.empty() || out.back().type != TT::Minus) return false;
        if (out.size() == 1) return true;
        return !canEndExpr(out[out.size() - 2].type);
    }

    static bool isIntSuffix(const std::string& s) {
        return s == "u8" || s == "u16" || s == "u32" || s == "u64" || s == "usize" ||
               s == "i8" || s == "i16" || s == "i32" || s == "i64" || s == "isize";
    }
    static bool isFloatSuffix(const std::string& s) {
        return s == "f32" || s == "f64";
    }

    std::string readNumSuffix() {
        std::string suf;
        while (pos_ < src_.size()) {
            unsigned char uc = static_cast<unsigned char>(src_[pos_]);
            if (std::isalnum(uc) || src_[pos_] == '_') suf += advance();
            else break;
        }
        return suf;
    }

    uint64_t parseCheckedUInt(const std::string& digits, uint64_t base, int line, int col) {
        uint64_t val = 0;
        constexpr uint64_t kMax = std::numeric_limits<uint64_t>::max();
        for (char ch : digits) {
            uint64_t d = 0;
            if (ch >= '0' && ch <= '9') d = static_cast<uint64_t>(ch - '0');
            else if (ch >= 'a' && ch <= 'f') d = static_cast<uint64_t>(ch - 'a' + 10);
            else d = static_cast<uint64_t>(ch - 'A' + 10);
            if (val > (kMax - d) / base) {
                throw CompileError("Literal bilangan bulat melebihi batas 64-bit (maksimum 18446744073709551615)",
                                   line, col, "Error Leksikal", line_at(src_, line));
            }
            val = val * base + d;
        }
        return val;
    }

    void validateIntRange(uint64_t val, int base, const std::string& suffix,
                          bool prevIsMinus, int line, int col) {
        if (!suffix.empty()) {
            uint64_t limit = std::numeric_limits<uint64_t>::max();
            if (suffix == "u8") limit = 0xFFULL;
            else if (suffix == "u16") limit = 0xFFFFULL;
            else if (suffix == "u32") limit = 0xFFFFFFFFULL;
            else if (suffix == "u64" || suffix == "usize") limit = std::numeric_limits<uint64_t>::max();
            else if (suffix == "i8") limit = prevIsMinus ? 0x80ULL : 0x7FULL;
            else if (suffix == "i16") limit = prevIsMinus ? 0x8000ULL : 0x7FFFULL;
            else if (suffix == "i32") limit = prevIsMinus ? 0x80000000ULL : 0x7FFFFFFFULL;
            else if (suffix == "i64" || suffix == "isize")
                limit = prevIsMinus ? 9223372036854775808ULL : 9223372036854775807ULL;
            if (val > limit) {
                throw CompileError("Literal bilangan bulat di luar jangkauan tipe '" + suffix + "'",
                                   line, col, "Error Leksikal", line_at(src_, line));
            }
            return;
        }
        if (base == 10) {
            uint64_t limit = prevIsMinus ? 9223372036854775808ULL : 9223372036854775807ULL;
            if (val > limit) {
                throw CompileError(
                    "Literal bilangan bulat melebihi batas bertanda 64-bit (INT64_MAX); "
                    "tambahkan akhiran u64 untuk nilai tak bertanda",
                    line, col, "Error Leksikal", line_at(src_, line));
            }
        }
    }

    Token readNumber(int line, int col, bool prevIsMinus) {
        if (peek() == '0' && (peek(1) == 'x' || peek(1) == 'X' ||
                              peek(1) == 'b' || peek(1) == 'B' ||
                              peek(1) == 'o' || peek(1) == 'O')) {
            char pfx = static_cast<char>(std::tolower(static_cast<unsigned char>(peek(1))));
            advance(); advance();
            int base = (pfx == 'x') ? 16 : (pfx == 'b' ? 2 : 8);
            const char* label = (pfx == 'x') ? "heksadesimal" : (pfx == 'b' ? "biner" : "oktal");
            auto validDigit = [base](char ch) -> bool {
                if (base == 2) return ch == '0' || ch == '1';
                if (base == 8) return ch >= '0' && ch <= '7';
                return (ch >= '0' && ch <= '9') || (ch >= 'a' && ch <= 'f') || (ch >= 'A' && ch <= 'F');
            };
            std::string digits;
            while (pos_ < src_.size()) {
                char c = peek();
                if (validDigit(c)) digits += advance();
                else if (c == '_') advance();
                else break;
            }
            std::string suffix = readNumSuffix();
            if (digits.empty()) {
                throw CompileError(std::string("Literal ") + label + " tidak memiliki digit valid",
                                   line, col, "Error Leksikal", line_at(src_, line));
            }
            if (!suffix.empty() && !isIntSuffix(suffix)) {
                throw CompileError(std::string("Digit atau akhiran tidak valid pada literal ") + label +
                                   ": '" + suffix + "'",
                                   line, col, "Error Leksikal", line_at(src_, line));
            }
            uint64_t val = parseCheckedUInt(digits, static_cast<uint64_t>(base), line, col);
            validateIntRange(val, base, suffix, prevIsMinus, line, col);
            Token tok;
            tok.type = TT::Int;
            tok.line = line;
            tok.col = col;
            tok.text = std::string("0") + pfx + digits;
            tok.u = val;
            tok.i = static_cast<long long>(val);
            tok.hasHighBit = (val > 9223372036854775807ULL);
            tok.base = base;
            tok.suffix = suffix;
            return tok;
        }

        std::string buf;
        bool isFloat = false;
        while (std::isdigit(static_cast<unsigned char>(peek())) || peek() == '_') {
            char c = advance();
            if (c != '_') buf += c;
        }
        if (peek() == '.' && std::isdigit(static_cast<unsigned char>(peek(1)))) {
            isFloat = true;
            buf += advance();
            while (std::isdigit(static_cast<unsigned char>(peek())) || peek() == '_') {
                char c = advance();
                if (c != '_') buf += c;
            }
        }
        if (peek() == 'e' || peek() == 'E') {
            char n1 = peek(1);
            if (std::isdigit(static_cast<unsigned char>(n1)) ||
                ((n1 == '+' || n1 == '-') && std::isdigit(static_cast<unsigned char>(peek(2))))) {
                isFloat = true;
                buf += advance();
                if (peek() == '+' || peek() == '-') buf += advance();
                while (std::isdigit(static_cast<unsigned char>(peek())) || peek() == '_') {
                    char c = advance();
                    if (c != '_') buf += c;
                }
            }
        }
        std::string suffix;
        if (std::isalpha(static_cast<unsigned char>(peek()))) {
            suffix = readNumSuffix();
            if (isFloat) {
                if (!isFloatSuffix(suffix)) {
                    throw CompileError("Akhiran tipe pecahan tidak valid: '" + suffix + "'",
                                       line, col, "Error Leksikal", line_at(src_, line));
                }
            } else if (isFloatSuffix(suffix)) {
                isFloat = true;
            } else if (!isIntSuffix(suffix)) {
                throw CompileError("Akhiran tipe angka tidak valid: '" + suffix + "'",
                                   line, col, "Error Leksikal", line_at(src_, line));
            }
        }
        Token tok;
        tok.line = line;
        tok.col = col;
        tok.text = buf;
        tok.suffix = suffix;
        if (!isFloat) {
            uint64_t val = parseCheckedUInt(buf, 10ULL, line, col);
            validateIntRange(val, 10, suffix, prevIsMinus, line, col);
            tok.type = TT::Int;
            tok.u = val;
            tok.i = static_cast<long long>(val);
            tok.hasHighBit = (val > 9223372036854775807ULL);
            tok.base = 10;
            return tok;
        }
        tok.type = TT::Float;
        char* end = nullptr;
        tok.d = std::strtod(buf.c_str(), &end);
        if (*end || !std::isfinite(tok.d)) {
            throw CompileError("Angka tidak valid atau di luar jangkauan",
                               line, col, "Error Leksikal", line_at(src_, line));
        }
        return tok;
    }

    Token readString(int line, int col, bool isRaw) {
        char quote = advance();
        bool isTriple = (peek() == quote && peek(1) == quote);
        if (isTriple) {
            advance();
            advance();
        }
        std::string raw;
        int interpDepth = 0;
        char innerQuote = 0;
        bool closed = false;
        while (pos_ < src_.size()) {
            char c = src_[pos_];
            if (isRaw) {
                if (isTriple) {
                    if (c == quote && peek(1) == quote && peek(2) == quote) {
                        advance(); advance(); advance();
                        closed = true;
                        break;
                    }
                } else {
                    if (c == '\n') {
                        throw CompileError("Raw string tidak ditutup sebelum akhir baris",
                                           line, col, "Error Leksikal", line_at(src_, line));
                    }
                    if (c == quote) {
                        advance();
                        closed = true;
                        break;
                    }
                }
                raw += advance();
                continue;
            }
            if (interpDepth > 0) {
                if (innerQuote) {
                    char ch = advance();
                    raw += ch;
                    if (ch == '\\' && pos_ < src_.size()) {
                        raw += advance();
                    } else if (ch == innerQuote) {
                        innerQuote = 0;
                    }
                    continue;
                }
                if (c == '"' || c == '\'') {
                    innerQuote = c;
                    raw += advance();
                    continue;
                }
                if (c == '{') ++interpDepth;
                else if (c == '}') --interpDepth;
                raw += advance();
                continue;
            }
            if (!isTriple && c == '\n') {
                throw CompileError("String tidak ditutup (gunakan \"\"\"...\"\"\" untuk string multi-baris)",
                                   line, col, "Error Leksikal", line_at(src_, line));
            }
            if (c == '\\') {
                raw += advance();
                if (pos_ < src_.size()) raw += advance();
                continue;
            }
            if (c == '$' && peek(1) == '{') {
                interpDepth = 1;
                raw += advance();
                raw += advance();
                continue;
            }
            if (isTriple) {
                if (c == quote && peek(1) == quote && peek(2) == quote) {
                    advance(); advance(); advance();
                    closed = true;
                    break;
                }
            } else {
                if (c == quote) {
                    advance();
                    closed = true;
                    break;
                }
            }
            raw += advance();
        }
        if (!closed) {
            throw CompileError(isTriple ? "String multi-baris tidak ditutup hingga akhir file"
                                        : "String tidak ditutup hingga akhir file",
                               line, col, "Error Leksikal", line_at(src_, line));
        }
        Token tok;
        tok.type = TT::Str;
        tok.text = raw;
        tok.line = line;
        tok.col = col;
        tok.isRaw = isRaw;
        return tok;
    }

    Token readIdent(int line, int col) {
        std::string w;
        while (pos_ < src_.size() && isIdentCont(src_[pos_])) w += advance();
        Token tok;
        tok.line = line;
        tok.col = col;
        tok.text = w;
        const auto& kw = lexer_keywords();
        auto it = kw.find(w);
        tok.type = (it != kw.end()) ? it->second : TT::Ident;
        return tok;
    }
};

} // namespace mohede
