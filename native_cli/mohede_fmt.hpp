#pragma once
// =====================================================================
// mohede_fmt.hpp — Formatter 4-Spasi Atomik (`rapikan`/`fmt`) &
// Penyeimbang Blok REPL (`braces_balanced`) untuk `{ ... }` & Gaya Kertas
// =====================================================================

#include <algorithm>
#include <cctype>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <regex>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

#include "mohede_ast.hpp"
#include "mohede_lexer.hpp"
#include "mohede_parser.hpp"
#include "mohede_vm.hpp"

namespace mohede {

namespace fmt_detail {

inline std::string rtrim(const std::string& s) {
    size_t b = s.size();
    while (b > 0 && (s[b - 1] == ' ' || s[b - 1] == '\t' || s[b - 1] == '\r')) --b;
    return s.substr(0, b);
}

inline std::string strip_line_code_skeleton(const std::string& line) {
    std::string out;
    size_t i = 0, n = line.size();
    char quote = 0;
    bool rawQ = false;
    while (i < n) {
        char ch = line[i];
        if (quote) {
            if (!rawQ && ch == '\\' && i + 1 < n) { i += 2; continue; }
            if (ch == quote) { out += quote; quote = 0; rawQ = false; }
            ++i;
            continue;
        }
        if ((ch == '/' && i + 1 < n && line[i + 1] == '/') || ch == '#') break;
        if (ch == '/' && i + 1 < n && line[i + 1] == '*') {
            auto end = line.find("*/", i + 2);
            if (end == std::string::npos) break;
            i = end + 2;
            continue;
        }
        if ((ch == 'r' || ch == 'R') &&
            (i == 0 || !(std::isalnum(static_cast<unsigned char>(line[i - 1])) || line[i - 1] == '_' || line[i - 1] == '$'))) {
            if (i + 1 < n && (line[i + 1] == '"' || line[i + 1] == '\'')) {
                quote = line[i + 1]; rawQ = true; out += quote; i += 2; continue;
            }
        }
        if (ch == '"' || ch == '\'') {
            quote = ch; rawQ = false; out += quote; ++i; continue;
        }
        out += ch;
        ++i;
    }
    return trim_str(out);
}

enum class PaperKind { None, Open, Mid, Close };

inline PaperKind classify_paper_line(const std::string& clean, bool nextStartsBrace = false) {
    if (clean.empty()) return PaperKind::None;
    if (clean == "selesai" || clean == "akhir") return PaperKind::Close;
    if (clean.back() == '{' || clean.back() == '}' || nextStartsBrace) return PaperKind::None;

    static const std::regex reMid(R"(^(?:selainnya\b|selain\s+jika\b|tangkap\b))");
    if (std::regex_search(clean, reMid)) return PaperKind::Mid;

    static const std::regex reJika(R"(^jika\b)");
    static const std::regex reMakaInline(R"(\bmaka\s+\S)");
    if (std::regex_search(clean, reJika)) {
        return std::regex_search(clean, reMakaInline) ? PaperKind::None : PaperKind::Open;
    }
    static const std::regex reSelama(R"(^selama\b)");
    static const std::regex reMakaLakInline(R"(\b(?:maka|lakukan)\s+\S)");
    if (std::regex_search(clean, reSelama)) {
        return std::regex_search(clean, reMakaLakInline) ? PaperKind::None : PaperKind::Open;
    }
    static const std::regex reUlangi(R"(^ulangi\b.*\bkali\s*$)");
    if (std::regex_search(clean, reUlangi)) return PaperKind::Open;

    static const std::regex reHitung(R"(^hitung\b.*(?:\bsampai\b|\.\.))");
    if (std::regex_search(clean, reHitung)) {
        return std::regex_search(clean, reMakaLakInline) ? PaperKind::None : PaperKind::Open;
    }
    static const std::regex reUntuk(R"(^untuk\b)");
    static const std::regex reUntukParen(R"(^untuk\s*\()");
    static const std::regex reDari(R"(\bdari\b)");
    if (std::regex_search(clean, reUntuk) && !std::regex_search(clean, reUntukParen) &&
        std::regex_search(clean, reDari)) {
        return std::regex_search(clean, reMakaLakInline) ? PaperKind::None : PaperKind::Open;
    }
    static const std::regex reTugas(R"(^(?:asinkron\s+)?tugas\s+[A-Za-z_][\w$]*)");
    if (std::regex_search(clean, reTugas)) {
        return (clean.find("=>") != std::string::npos) ? PaperKind::None : PaperKind::Open;
    }
    static const std::regex reKelas(R"(^(?:kelas|class)\s+[A-Za-z_][\w$]*)");
    if (std::regex_search(clean, reKelas)) return PaperKind::Open;

    if (clean == "coba") return PaperKind::Open;

    static const std::regex reCocokkan(R"((?:^|=\s*|kembalikan\s+)cocokkan\b)");
    if (std::regex_search(clean, reCocokkan)) return PaperKind::Open;

    return PaperKind::None;
}

inline std::vector<std::string> split_lines_norm(const std::string& src) {
    std::string norm = normalize_newlines(src);
    std::vector<std::string> lines;
    size_t start = 0;
    for (size_t i = 0; i <= norm.size(); ++i) {
        if (i == norm.size() || norm[i] == '\n') {
            lines.push_back(norm.substr(start, i - start));
            start = i + 1;
        }
    }
    return lines;
}

inline int paper_block_depth(const std::string& text) {
    auto lines = split_lines_norm(text);
    int depth = 0;
    std::string inTriple;
    bool inBlockComment = false;
    for (size_t idx = 0; idx < lines.size(); ++idx) {
        const std::string& raw = lines[idx];
        if (!inTriple.empty() || inBlockComment) {
            size_t i = 0;
            while (i < raw.size()) {
                if (inBlockComment) {
                    if (raw.compare(i, 2, "*/") == 0) { inBlockComment = false; i += 2; }
                    else ++i;
                } else if (!inTriple.empty()) {
                    if (raw.compare(i, 3, inTriple) == 0) { inTriple.clear(); i += 3; }
                    else ++i;
                }
            }
            continue;
        }
        std::string stripped = trim_str(raw);
        if (stripped.empty()) continue;
        if (stripped.find("\"\"\"") != std::string::npos || stripped.find("'''") != std::string::npos) {
            for (const char* q : {"\"\"\"", "'''"}) {
                size_t cnt = 0, p = 0;
                while ((p = stripped.find(q, p)) != std::string::npos) { ++cnt; p += 3; }
                if (cnt % 2 == 1) { inTriple = q; break; }
            }
            continue;
        }
        if (stripped.find("/*") != std::string::npos && stripped.find("*/") == std::string::npos) {
            inBlockComment = true;
            continue;
        }
        bool nxtBrace = false;
        for (size_t j = idx + 1; j < lines.size(); ++j) {
            std::string s2 = trim_str(lines[j]);
            if (!s2.empty()) { nxtBrace = (s2[0] == '{'); break; }
        }
        PaperKind k = classify_paper_line(strip_line_code_skeleton(stripped), nxtBrace);
        if (k == PaperKind::Open) ++depth;
        else if (k == PaperKind::Close) depth = std::max(0, depth - 1);
    }
    return depth;
}

} // namespace fmt_detail

inline std::string format_mohede_source(const std::string& source) {
    auto lines = fmt_detail::split_lines_norm(source);
    std::vector<std::string> out;
    int depth = 0;
    int paperDepth = 0;
    std::string inTriple;
    bool inBlockComment = false;

    auto scanBraces = [&](const std::string& line) -> std::pair<int, int> {
        int opens = 0, closes = 0;
        size_t i = 0, n = line.size();
        char quote = 0;
        bool rawQ = false;
        while (i < n) {
            char ch = line[i];
            if (inBlockComment) {
                if (line.compare(i, 2, "*/") == 0) { inBlockComment = false; i += 2; }
                else ++i;
                continue;
            }
            if (!inTriple.empty()) {
                if (line.compare(i, 3, inTriple) == 0) { inTriple.clear(); i += 3; }
                else ++i;
                continue;
            }
            if (quote) {
                if (!rawQ && ch == '\\' && i + 1 < n) { i += 2; continue; }
                if (ch == quote) { quote = 0; rawQ = false; }
                ++i;
                continue;
            }
            if (line.compare(i, 2, "//") == 0 || ch == '#') break;
            if (line.compare(i, 2, "/*") == 0) { inBlockComment = true; i += 2; continue; }
            if ((ch == 'r' || ch == 'R') &&
                (i == 0 || !(std::isalnum(static_cast<unsigned char>(line[i - 1])) || line[i - 1] == '_' || line[i - 1] == '$'))) {
                if (line.compare(i + 1, 3, "\"\"\"") == 0 || line.compare(i + 1, 3, "'''") == 0) {
                    inTriple = line.substr(i + 1, 3); i += 4; continue;
                }
                if (i + 1 < n && (line[i + 1] == '"' || line[i + 1] == '\'')) {
                    quote = line[i + 1]; rawQ = true; i += 2; continue;
                }
            }
            if (line.compare(i, 3, "\"\"\"") == 0 || line.compare(i, 3, "'''") == 0) {
                inTriple = line.substr(i, 3); i += 3; continue;
            }
            if (ch == '"' || ch == '\'') { quote = ch; rawQ = false; ++i; continue; }
            if (ch == '{') ++opens;
            else if (ch == '}') ++closes;
            ++i;
        }
        return {opens, closes};
    };

    for (size_t idx = 0; idx < lines.size(); ++idx) {
        const std::string& raw = lines[idx];
        if (!inTriple.empty() || inBlockComment) {
            out.push_back(fmt_detail::rtrim(raw));
            scanBraces(raw);
            continue;
        }
        std::string stripped = trim_str(raw);
        if (stripped.empty()) {
            if (!out.empty() && !out.back().empty()) out.push_back("");
            continue;
        }
        int leadingCloses = 0;
        for (char c : stripped) {
            if (c == '}') ++leadingCloses;
            else break;
        }
        bool nxtBrace = false;
        for (size_t j = idx + 1; j < lines.size(); ++j) {
            std::string s2 = trim_str(lines[j]);
            if (!s2.empty()) { nxtBrace = (s2[0] == '{'); break; }
        }
        auto pkind = fmt_detail::classify_paper_line(
            fmt_detail::strip_line_code_skeleton(stripped), nxtBrace);
        if (pkind == fmt_detail::PaperKind::Close && paperDepth > 0) {
            --paperDepth;
            depth = std::max(0, depth - 1);
            out.push_back(std::string(static_cast<size_t>(depth * 4), ' ') + stripped);
            scanBraces(stripped);
            continue;
        }
        if (pkind == fmt_detail::PaperKind::Mid && paperDepth > 0) {
            int ld = std::max(0, depth - 1);
            out.push_back(std::string(static_cast<size_t>(ld * 4), ' ') + stripped);
            scanBraces(stripped);
            continue;
        }
        int ld = std::max(0, depth - leadingCloses);
        out.push_back(std::string(static_cast<size_t>(ld * 4), ' ') + stripped);
        auto [opens, closes] = scanBraces(stripped);
        depth = std::max(0, depth + opens - closes);
        if (pkind == fmt_detail::PaperKind::Open && opens == closes) {
            ++paperDepth;
            ++depth;
        }
    }
    while (!out.empty() && out.back().empty()) out.pop_back();
    if (out.empty()) return "";
    std::ostringstream ss;
    for (size_t i = 0; i < out.size(); ++i) {
        ss << out[i] << '\n';
    }
    return ss.str();
}

inline bool braces_balanced(const std::string& text) {
    int braceD = 0, parenD = 0, brackD = 0;
    struct Frame { int kind; char quote; bool raw; int interpD; }; // 0=str, 1=triple, 2=interp
    std::vector<Frame> st;
    size_t i = 0, n = text.size();
    while (i < n) {
        char ch = text[i];
        if (!st.empty() && (st.back().kind == 0 || st.back().kind == 1)) {
            auto f = st.back();
            if (!f.raw && ch == '$' && i + 1 < n && text[i + 1] == '{') {
                st.push_back({2, 0, false, 0});
                i += 2;
                continue;
            }
            if (!f.raw && ch == '\\' && i + 1 < n) { i += 2; continue; }
            if (f.kind == 1 && i + 2 < n && text[i] == f.quote && text[i + 1] == f.quote && text[i + 2] == f.quote) {
                st.pop_back(); i += 3; continue;
            }
            if (f.kind == 0 && ch == f.quote) { st.pop_back(); ++i; continue; }
            ++i;
            continue;
        }
        if (!st.empty() && st.back().kind == 2) {
            if (ch == '{') { ++st.back().interpD; ++i; continue; }
            if (ch == '}') {
                if (st.back().interpD == 0) st.pop_back();
                else --st.back().interpD;
                ++i;
                continue;
            }
        }
        if (ch == '#' || (ch == '/' && i + 1 < n && text[i + 1] == '/')) {
            while (i < n && text[i] != '\n') ++i;
            continue;
        }
        if (ch == '/' && i + 1 < n && text[i + 1] == '*') {
            auto end = text.find("*/", i + 2);
            if (end == std::string::npos) return false;
            i = end + 2;
            continue;
        }
        if ((ch == 'r' || ch == 'R') &&
            (i == 0 || !(std::isalnum(static_cast<unsigned char>(text[i - 1])) || text[i - 1] == '_' || text[i - 1] == '$'))) {
            if (text.compare(i + 1, 3, "\"\"\"") == 0 || text.compare(i + 1, 3, "'''") == 0) {
                st.push_back({1, text[i + 1], true, 0}); i += 4; continue;
            }
            if (i + 1 < n && (text[i + 1] == '"' || text[i + 1] == '\'')) {
                st.push_back({0, text[i + 1], true, 0}); i += 2; continue;
            }
        }
        if (text.compare(i, 3, "\"\"\"") == 0 || text.compare(i, 3, "'''") == 0) {
            st.push_back({1, ch, false, 0}); i += 3; continue;
        }
        if (ch == '"' || ch == '\'') { st.push_back({0, ch, false, 0}); ++i; continue; }
        if (ch == '{') ++braceD;
        else if (ch == '}') --braceD;
        else if (ch == '(') ++parenD;
        else if (ch == ')') --parenD;
        else if (ch == '[') ++brackD;
        else if (ch == ']') --brackD;
        ++i;
    }
    return braceD <= 0 && parenD <= 0 && brackD <= 0 && st.empty() &&
           fmt_detail::paper_block_depth(text) <= 0;
}

inline int run_format_command(const fs::path& target, bool cekOnly) {
    std::vector<fs::path> files;
    std::error_code ec;
    if (fs::is_directory(target, ec)) {
        for (const auto& ent : fs::recursive_directory_iterator(target, ec)) {
            if (ent.is_regular_file(ec) && ent.path().extension() == ".mhd") {
                files.push_back(ent.path());
            }
        }
        std::sort(files.begin(), files.end());
    } else if (fs::is_regular_file(target, ec)) {
        files.push_back(target);
    } else {
        std::cerr << "Error: jalur tidak ditemukan: " << path_to_u8(target) << "\n";
        return 1;
    }

    // Fase 1 (ATOMIK): parse & format SEMUA file di memori dulu sebelum menulis ke disk!
    struct PlannedWrite { fs::path fp; std::string formatted; bool changed; };
    std::vector<PlannedWrite> plan;
    plan.reserve(files.size());
    for (const auto& fp : files) {
        std::string orig = read_text_file(fp);
        std::string normOrig = normalize_newlines(orig);
        Lexer lx(orig, path_to_u8(fp));
        auto toks = lx.tokenize();
        Parser(std::move(toks), path_to_u8(fp), lx.normalizedSource()).parse();
        std::string formatted = format_mohede_source(orig);
        plan.push_back({fp, formatted, formatted != normOrig});
    }

    // Fase 2: semua valid -> tulis perubahan atau laporkan status --cek
    int changed = 0;
    for (const auto& item : plan) {
        if (item.changed) {
            ++changed;
            if (cekOnly) {
                std::cout << "Perlu diformat: " << path_to_u8(item.fp) << "\n";
            } else {
                std::ofstream out(item.fp, std::ios::binary);
                if (!out) {
                    std::cerr << "Error: gagal membuka berkas untuk menulis: "
                              << path_to_u8(item.fp) << "\n";
                    return 1;
                }
                out << item.formatted;
                out.flush();
                if (!out.good()) {
                    std::cerr << "Error: gagal menulis hasil format ke: "
                              << path_to_u8(item.fp) << "\n";
                    return 1;
                }
                std::cout << "Diformat: " << path_to_u8(item.fp) << "\n";
            }
        }
    }
    if (cekOnly) {
        if (changed > 0) {
            std::cout << changed << " file perlu diformat (jalankan 'jalan.kode rapikan').\n";
            return 1;
        }
        std::cout << "OK: " << files.size() << " file sudah rapi.\n";
        return 0;
    }
    std::cout << "Selesai memformat " << changed << "/" << files.size() << " file .mhd.\n";
    return 0;
}

} // namespace mohede
