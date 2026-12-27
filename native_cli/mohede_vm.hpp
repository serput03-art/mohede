#pragma once
// =====================================================================
// mohede_vm.hpp — Pre-Exec Static Fallback Scanner, VM C++23 Penuh,
// OOP (kelas/warisi/ini/induk/adalah), Multi-File impor/gunakan,
// Kontrak syarat/jamin, & Stdlib Native (Berkas, Waktu, JSON, Kripto).
// =====================================================================

#include <algorithm>
#include <cctype>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <deque>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <memory>
#include <optional>
#include <random>
#include <regex>
#include <set>
#include <sstream>
#include <string>
#include <thread>
#include <unordered_map>
#include <unordered_set>
#include <vector>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <psapi.h>
#else
#include <sys/resource.h>
#endif

#include "../mohede/lumbung.hpp"
#include "mohede_fitur.hpp"
#include "mohede_jaringan.hpp"
#include "mohede_akal.hpp"
#include "mohede_jendela.hpp"
#include "mohede_ast.hpp"
#include "mohede_lexer.hpp"
#include "mohede_parser.hpp"

namespace mohede {

namespace fs = std::filesystem;

// ---------------------------------------------------------------------
// Util UTF-8 & Path
// ---------------------------------------------------------------------
inline fs::path u8path_mohede(const std::string& p) {
    return fs::path(std::u8string(p.begin(), p.end()));
}

inline std::string path_to_u8(const fs::path& p) {
    auto u8 = p.u8string();
    return std::string(u8.begin(), u8.end());
}

inline std::string read_text_file(const fs::path& p) {
    std::ifstream f(p, std::ios::binary);
    if (!f) throw RuntimeError2("Berkas tidak ditemukan: " + path_to_u8(p), 1);
    std::ostringstream ss;
    ss << f.rdbuf();
    std::string data = ss.str();
    strip_utf8_bom(data);
    return data;
}

inline std::vector<std::string> split_utf8_chars(const std::string& s) {
    std::vector<std::string> out;
    for (size_t i = 0; i < s.size();) {
        unsigned char c = static_cast<unsigned char>(s[i]);
        size_t len = 1;
        if (c >= 0xF0) len = 4;
        else if (c >= 0xE0) len = 3;
        else if (c >= 0xC0) len = 2;
        if (i + len > s.size()) len = s.size() - i;
        out.push_back(s.substr(i, len));
        i += len;
    }
    return out;
}

inline std::string trim_str(const std::string& s) {
    size_t a = 0;
    while (a < s.size() && std::isspace(static_cast<unsigned char>(s[a]))) ++a;
    size_t b = s.size();
    while (b > a && std::isspace(static_cast<unsigned char>(s[b - 1]))) --b;
    return s.substr(a, b - a);
}

inline double peak_memory_mb() {
#ifdef _WIN32
    PROCESS_MEMORY_COUNTERS pmc{};
    if (GetProcessMemoryInfo(GetCurrentProcess(), &pmc, sizeof(pmc))) {
        return static_cast<double>(pmc.PeakWorkingSetSize) / (1024.0 * 1024.0);
    }
    return 0.0;
#else
#ifdef __linux__
    // ru_maxrss dapat mewarisi puncak proses pemanggil sebelum exec().
    // VmHWM hanya mengukur ruang alamat program yang sedang berjalan.
    std::ifstream status("/proc/self/status");
    std::string baris;
    while (std::getline(status, baris)) {
        if (!baris.starts_with("VmHWM:")) continue;
        std::istringstream angka(baris.substr(6));
        double kib = 0;
        if (angka >> kib && kib > 0) return static_cast<double>(kib) / 1024.0;
        break;
    }
#endif
    struct rusage ru{};
    if (getrusage(RUSAGE_SELF, &ru) == 0) {
#ifdef __APPLE__
        return static_cast<double>(ru.ru_maxrss) / (1024.0 * 1024.0);
#else
        return static_cast<double>(ru.ru_maxrss) / 1024.0;
#endif
    }
    return 0.0;
#endif
}

// ---------------------------------------------------------------------
// Resolusi impor / gunakan (paritas mohede/module_resolver.py)
// ---------------------------------------------------------------------
inline std::string strip_toml_inline_comment(const std::string& s) {
    char q = 0;
    for (size_t i = 0; i < s.size(); ++i) {
        char c = s[i];
        if (q) {
            if (c == '\\' && q == '"' && i + 1 < s.size()) { ++i; continue; }
            if (c == q) q = 0;
        } else {
            if (c == '"' || c == '\'') q = c;
            else if (c == '#') return s.substr(0, i);
        }
    }
    return s;
}

inline std::optional<std::string> parse_toml_entry(const fs::path& tomlPath) {
    if (!fs::is_regular_file(tomlPath)) return std::nullopt;
    std::ifstream f(tomlPath, std::ios::binary);
    if (!f) return std::nullopt;
    std::ostringstream ss;
    ss << f.rdbuf();
    std::string raw = ss.str();
    strip_utf8_bom(raw);
    raw = normalize_newlines(raw);
    std::istringstream iss(raw);
    std::string line;
    bool inProyek = false;
    while (std::getline(iss, line)) {
        std::string t = trim_str(strip_toml_inline_comment(line));
        if (t.empty()) continue;
        if (t.front() == '[' && t.back() == ']') {
            inProyek = (trim_str(t.substr(1, t.size() - 2)) == "proyek");
            continue;
        }
        if (inProyek) {
            auto eq = t.find('=');
            if (eq != std::string::npos) {
                std::string k = trim_str(t.substr(0, eq));
                if (k == "entry") {
                    std::string v = trim_str(t.substr(eq + 1));
                    if (v.size() >= 2 && (v.front() == '"' || v.front() == '\'') && v.back() == v.front()) {
                        return v.substr(1, v.size() - 2);
                    }
                }
            }
        }
    }
    return std::nullopt;
}

inline std::optional<fs::path> resolve_package_dir(const fs::path& dir, const std::string& stem) {
    if (!fs::is_directory(dir)) return std::nullopt;
    if (auto ent = parse_toml_entry(dir / "mohede.toml")) {
        fs::path p = dir / u8path_mohede(*ent);
        if (fs::is_regular_file(p)) return fs::weakly_canonical(p);
    }
    for (const std::string& cand : {std::string("utama.mhd"), std::string("index.mhd"), stem + ".mhd"}) {
        fs::path p = dir / u8path_mohede(cand);
        if (fs::is_regular_file(p)) return fs::weakly_canonical(p);
    }
    return std::nullopt;
}

inline std::optional<fs::path> resolve_import_path(const std::string& raw, const fs::path& baseDir) {
    fs::path rel = u8path_mohede(raw);
    std::vector<fs::path> direct;
    if (rel.is_absolute()) {
        direct.push_back(rel);
    } else {
        auto addFrom = [&](const fs::path& root) {
            direct.push_back(root / rel);
            if (!rel.has_extension()) {
                direct.push_back(root / u8path_mohede(raw + ".mhd"));
                direct.push_back(root / u8path_mohede(raw + ".ns"));
            }
        };
        addFrom(baseDir);
        fs::path cwd = fs::current_path();
        if (cwd != baseDir) addFrom(cwd);
    }
    for (const auto& c : direct) {
        std::error_code ec;
        if (fs::is_regular_file(c, ec)) return fs::weakly_canonical(c, ec);
        if (fs::is_directory(c, ec)) {
            if (auto r = resolve_package_dir(c, path_to_u8(c.filename()))) return r;
        }
    }
    // Cari di paket_mohede/ dan paket/ naik dari baseDir lalu dari CWD
    auto searchPkgUp = [&](fs::path startDir) -> std::optional<fs::path> {
        fs::path cur = std::move(startDir);
        for (int depth = 0; depth < 8; ++depth) {
            for (const char* folder : {"paket_mohede", "paket"}) {
                fs::path pdir = cur / folder / rel;
                std::error_code ec;
                if (fs::is_regular_file(pdir, ec)) return fs::weakly_canonical(pdir, ec);
                if (fs::is_regular_file(cur / folder / u8path_mohede(raw + ".mhd"), ec)) {
                    return fs::weakly_canonical(cur / folder / u8path_mohede(raw + ".mhd"), ec);
                }
                if (fs::is_directory(pdir, ec)) {
                    if (auto r = resolve_package_dir(pdir, raw)) return r;
                }
            }
            if (!cur.has_parent_path() || cur.parent_path() == cur) break;
            cur = cur.parent_path();
        }
        return std::nullopt;
    };
    if (auto r = searchPkgUp(baseDir)) return r;
    fs::path cwd = fs::current_path();
    if (cwd != baseDir) {
        if (auto r = searchPkgUp(cwd)) return r;
    }
    return std::nullopt;
}

// ---------------------------------------------------------------------
// Pre-Execution Static Scanner untuk NeedsPythonFallback (0 side-effects!)
// ---------------------------------------------------------------------
namespace detail {

inline bool is_python_only_global(const std::string& name) {
    static const std::unordered_set<std::string> PY_ONLY = {
        "Layanan", "Server", "Http",
        "Tampilan", "Web", "UI",
        "BasisData", "DB", "Database",
        "Permainan", "Game", "Kanvas",
        "Jendela", "Window",
        "KlienHTTP", "Ambil", "Fetch",
        "Akal", "AI", "tanyaAI", "askAI",
        "Regex", "Pola",
        "saluran", "buatSaluran", "channel",
        "paralelPeta", "parallelMap",
    };
    return PY_ONLY.count(name) > 0;
}

inline bool is_native_kripto_method(const std::string& m) {
    return m == "sha256" || m == "base64Enkode" || m == "base64Encode" ||
           m == "base64Dekode" || m == "base64Decode";
}

inline bool is_native_waktu_method(const std::string& m) {
    return m == "tidurAsinkron" || m == "sekarang" || m == "now" || m == "ms" ||
           m == "tidur" || m == "sleep" || m == "ukur" || m == "measure";
}

inline bool is_python_only_berkas_method(const std::string& m) {
    return m == "readTextAsync" ||
           m == "tulisTeksAsinkron" || m == "writeTextAsync" ||
           m == "bacaJSONAsinkron" || m == "readJSONAsync" ||
           m == "tulisJSONAsinkron" || m == "writeJSONAsync";
}

inline void scan_stmts(const std::vector<StmtP>& stmts,
                       std::unordered_set<std::string> shadowed,
                       const fs::path& baseDir,
                       std::unordered_set<std::string>& visitedFiles);

inline void scan_expr(const ExprP& e,
                      const std::unordered_set<std::string>& shadowed,
                      const fs::path& baseDir,
                      std::unordered_set<std::string>& visitedFiles) {
    if (!e) return;
    switch (e->kind) {
        case ExprKind::NumInt:
            if (e->hasHighBit) {
                throw NeedsPythonFallback(
                    "literal bulat unsigned > INT64_MAX (memerlukan interpreter Python atau profil inti)");
            }
            return;
        case ExprKind::Var:
            if (!shadowed.count(e->name) && is_python_only_global(e->name)) {
                throw NeedsPythonFallback("modul/fungsi khusus Python '" + e->name + "'");
            }
            return;
        case ExprKind::Member:
            if (e->left && e->left->kind == ExprKind::Var && !shadowed.count(e->left->name)) {
                const std::string& mod = e->left->name;
                if ((mod=="Tampilan" && (e->name=="elemen" || e->name=="tag" || e->name=="tautan" ||
                        e->name=="gambar" || e->name=="teksAman" || e->name=="dokumen" ||
                        e->name=="gaya" || e->name=="skrip")) ||
                    (mod=="Jendela" && (e->name=="pesan" || e->name=="buat" || e->name=="baru" ||
                    e->name=="create" || e->name=="window")) ||
                    (mod=="Layanan" && e->name=="sajikan") ||
                    (mod=="Akal" && (e->name=="klasifikasi" || e->name=="tanyaAI" || e->name=="tanya" ||
                    e->name=="askAI" || e->name=="status" || e->name=="ringkas" || e->name=="summarize" ||
                    e->name=="validasi" || e->name=="validate"))) return;
                if (mod == "Akal" || mod == "AI") {
                    throw NeedsPythonFallback("metode " + mod + "." + e->name + " (profil aplikasi, Python 3.10+)");
                }
                if ((mod == "Kripto" || mod == "Crypto") && !is_native_kripto_method(e->name)) {
                    throw NeedsPythonFallback("method '" + mod + "." + e->name + "' (runtime Python)");
                }
                if ((mod == "Waktu" || mod == "Time") && !is_native_waktu_method(e->name)) {
                    throw NeedsPythonFallback("method '" + mod + "." + e->name + "' (runtime Python)");
                }
                if ((mod == "Berkas" || mod == "File") && is_python_only_berkas_method(e->name)) {
                    throw NeedsPythonFallback("method '" + mod + "." + e->name + "' (runtime Python)");
                }
            }
            scan_expr(e->left, shadowed, baseDir, visitedFiles);
            return;
        case ExprKind::StrLit:
            for (const auto& p : e->parts) if (p.isExpr) scan_expr(p.expr, shadowed, baseDir, visitedFiles);
            return;
        case ExprKind::ListLit:
            for (const auto& a : e->args) scan_expr(a, shadowed, baseDir, visitedFiles);
            return;
        case ExprKind::MapLit:
            for (const auto& me : e->mapEntries) {
                scan_expr(me.keyExpr, shadowed, baseDir, visitedFiles);
                scan_expr(me.valExpr, shadowed, baseDir, visitedFiles);
            }
            return;
        case ExprKind::Spread:
        case ExprKind::Unary:
        case ExprKind::Update:
            scan_expr(e->left, shadowed, baseDir, visitedFiles);
            return;
        case ExprKind::Binary:
        case ExprKind::Logical:
        case ExprKind::Index:
        case ExprKind::Assign:
            scan_expr(e->left, shadowed, baseDir, visitedFiles);
            scan_expr(e->right, shadowed, baseDir, visitedFiles);
            return;
        case ExprKind::Ternary:
            scan_expr(e->left, shadowed, baseDir, visitedFiles);
            scan_expr(e->right, shadowed, baseDir, visitedFiles);
            scan_expr(e->third, shadowed, baseDir, visitedFiles);
            return;
        case ExprKind::Call:
            scan_expr(e->left, shadowed, baseDir, visitedFiles);
            for (const auto& a : e->args) scan_expr(a, shadowed, baseDir, visitedFiles);
            return;
        case ExprKind::Lambda: {
            auto inner = shadowed;
            for (const auto& p : e->params) {
                scan_expr(p.defaultExpr, inner, baseDir, visitedFiles);
                inner.insert(p.name);
            }
            if (e->bodyIsBlock) scan_stmts(e->lambdaBlock, inner, baseDir, visitedFiles);
            else scan_expr(e->lambdaBody, inner, baseDir, visitedFiles);
            return;
        }
        case ExprKind::Match:
            scan_expr(e->left, shadowed, baseDir, visitedFiles);
            for (const auto& arm : e->matchArms) {
                auto inner = shadowed;
                for (const auto& pat : arm.patterns) {
                    if (pat.kind == MatchPattern::Kind::Literal) scan_expr(pat.litExpr, shadowed, baseDir, visitedFiles);
                    else if (pat.kind == MatchPattern::Kind::Range) {
                        scan_expr(pat.rangeStart, shadowed, baseDir, visitedFiles);
                        scan_expr(pat.rangeEnd, shadowed, baseDir, visitedFiles);
                    } else if (pat.kind == MatchPattern::Kind::Bind) {
                        inner.insert(pat.bindName);
                    }
                }
                scan_expr(arm.guard, inner, baseDir, visitedFiles);
                if (arm.bodyIsBlock) scan_stmts(arm.bodyStmts, inner, baseDir, visitedFiles);
                else scan_expr(arm.bodyExpr, inner, baseDir, visitedFiles);
            }
            return;
        default:
            return;
    }
}

inline void scan_stmts(const std::vector<StmtP>& stmts,
                       std::unordered_set<std::string> shadowed,
                       const fs::path& baseDir,
                       std::unordered_set<std::string>& visitedFiles) {
    // Hoist deklarasi fungsi & kelas top-level di blok ini
    for (const auto& st : stmts) {
        if (!st) continue;
        if (st->kind == StmtKind::FnDecl || st->kind == StmtKind::ClassDecl) {
            shadowed.insert(st->name);
        } else if (st->kind == StmtKind::Import) {
            std::string alias = st->name.empty() ? path_to_u8(u8path_mohede(st->importPath).stem()) : st->name;
            shadowed.insert(alias);
        }
    }
    for (const auto& st : stmts) {
        if (!st) continue;
        switch (st->kind) {
            case StmtKind::Let:
            case StmtKind::Const:
                scan_expr(st->value, shadowed, baseDir, visitedFiles);
                shadowed.insert(st->name);
                break;
            case StmtKind::ExprStmt:
            case StmtKind::Return:
                scan_expr(st->value, shadowed, baseDir, visitedFiles);
                break;
            case StmtKind::Namespace:
                scan_stmts(st->body, shadowed, baseDir, visitedFiles);
                shadowed.insert(st->name);
                break;
            case StmtKind::Block:
                scan_stmts(st->body, shadowed, baseDir, visitedFiles);
                break;
            case StmtKind::If:
                scan_expr(st->value, shadowed, baseDir, visitedFiles);
                scan_stmts(st->body, shadowed, baseDir, visitedFiles);
                scan_stmts(st->elseBody, shadowed, baseDir, visitedFiles);
                break;
            case StmtKind::While:
            case StmtKind::Repeat:
                scan_expr(st->value, shadowed, baseDir, visitedFiles);
                scan_stmts(st->body, shadowed, baseDir, visitedFiles);
                break;
            case StmtKind::ForIn: {
                scan_expr(st->value, shadowed, baseDir, visitedFiles);
                auto inner = shadowed;
                inner.insert(st->name);
                scan_stmts(st->body, inner, baseDir, visitedFiles);
                break;
            }
            case StmtKind::ForRange: {
                scan_expr(st->value, shadowed, baseDir, visitedFiles);
                scan_expr(st->rangeEnd, shadowed, baseDir, visitedFiles);
                scan_expr(st->rangeStep, shadowed, baseDir, visitedFiles);
                auto inner = shadowed;
                inner.insert(st->name);
                scan_stmts(st->body, inner, baseDir, visitedFiles);
                break;
            }
            case StmtKind::ForC: {
                auto inner = shadowed;
                if (st->forInit) {
                    if (st->forInit->kind == StmtKind::Let || st->forInit->kind == StmtKind::Const) {
                        scan_expr(st->forInit->value, inner, baseDir, visitedFiles);
                        inner.insert(st->forInit->name);
                    } else {
                        scan_expr(st->forInit->value, inner, baseDir, visitedFiles);
                    }
                }
                scan_expr(st->value, inner, baseDir, visitedFiles);
                scan_expr(st->forStep, inner, baseDir, visitedFiles);
                scan_stmts(st->body, inner, baseDir, visitedFiles);
                break;
            }
            case StmtKind::Try: {
                scan_stmts(st->body, shadowed, baseDir, visitedFiles);
                auto inner = shadowed;
                if (!st->name.empty()) inner.insert(st->name);
                scan_stmts(st->elseBody, inner, baseDir, visitedFiles);
                break;
            }
            case StmtKind::FnDecl: {
                auto inner = shadowed;
                for (const auto& p : st->params) {
                    scan_expr(p.defaultExpr, inner, baseDir, visitedFiles);
                    inner.insert(p.name);
                }
                scan_expr(st->syarat, inner, baseDir, visitedFiles);
                scan_stmts(st->body, inner, baseDir, visitedFiles);
                inner.insert("hasil");
                scan_expr(st->jamin, inner, baseDir, visitedFiles);
                break;
            }
            case StmtKind::ClassDecl: {
                for (const auto& f : st->fields) scan_expr(f->value, shadowed, baseDir, visitedFiles);
                for (const auto& m : st->methods) {
                    auto inner = shadowed;
                    inner.insert("ini"); inner.insert("induk");
                    for (const auto& p : m->params) {
                        scan_expr(p.defaultExpr, inner, baseDir, visitedFiles);
                        inner.insert(p.name);
                    }
                    scan_expr(m->syarat, inner, baseDir, visitedFiles);
                    scan_stmts(m->body, inner, baseDir, visitedFiles);
                    inner.insert("hasil");
                    scan_expr(m->jamin, inner, baseDir, visitedFiles);
                }
                break;
            }
            case StmtKind::Import: {
                if (auto resolved = resolve_import_path(st->importPath, baseDir)) {
                    std::string canon = path_to_u8(*resolved);
                    if (!visitedFiles.count(canon)) {
                        visitedFiles.insert(canon);
                        std::string subSrc = read_text_file(*resolved);
                        Lexer lx(subSrc, canon);
                        auto subProg = Parser(lx.tokenize(), canon, lx.normalizedSource()).parse();
                        scan_stmts(subProg->body, {}, resolved->parent_path(), visitedFiles);
                    }
                }
                break;
            }
            default:
                break;
        }
    }
}

} // namespace detail

inline void scan_for_python_only_features(const Program& prog, const fs::path& sourcePath) {
    fs::path baseDir = fs::current_path();
    std::error_code ec;
    if (!sourcePath.empty() && fs::exists(sourcePath, ec)) {
        baseDir = fs::weakly_canonical(sourcePath, ec).parent_path();
    }
    std::unordered_set<std::string> visited;
    if (!sourcePath.empty() && fs::exists(sourcePath, ec)) {
        visited.insert(path_to_u8(fs::weakly_canonical(sourcePath, ec)));
    }
    detail::scan_stmts(prog.body, {}, baseDir, visited);
}

// ---------------------------------------------------------------------
// SHA-256 (RFC 6234 murni C++23) & Base64
// ---------------------------------------------------------------------
inline std::string sha256_hex(const std::string& msg) {
    static const uint32_t K[64] = {
        0x428a2f98u,0x71374491u,0xb5c0fbcfu,0xe9b5dba5u,0x3956c25bu,0x59f111f1u,0x923f82a4u,0xab1c5ed5u,
        0xd807aa98u,0x12835b01u,0x243185beu,0x550c7dc3u,0x72be5d74u,0x80deb1feu,0x9bdc06a7u,0xc19bf174u,
        0xe49b69c1u,0xefbe4786u,0x0fc19dc6u,0x240ca1ccu,0x2de92c6fu,0x4a7484aau,0x5cb0a9dcu,0x76f988dau,
        0x983e5152u,0xa831c66du,0xb00327c8u,0xbf597fc7u,0xc6e00bf3u,0xd5a79147u,0x06ca6351u,0x14292967u,
        0x27b70a85u,0x2e1b2138u,0x4d2c6dfcu,0x53380d13u,0x650a7354u,0x766a0abbu,0x81c2c92eu,0x92722c85u,
        0xa2bfe8a1u,0xa81a664bu,0xc24b8b70u,0xc76c51a3u,0xd192e819u,0xd6990624u,0xf40e3585u,0x106aa070u,
        0x19a4c116u,0x1e376c08u,0x2748774cu,0x34b0bcb5u,0x391c0cb3u,0x4ed8aa4au,0x5b9cca4fu,0x682e6ff3u,
        0x748f82eeu,0x78a5636fu,0x84c87814u,0x8cc70208u,0x90befffau,0xa4506cebu,0xbef9a3f7u,0xc67178f2u
    };
    auto rotr = [](uint32_t x, uint32_t n) -> uint32_t { return (x >> n) | (x << (32 - n)); };
    uint32_t H[8] = {
        0x6a09e667u, 0xbb67ae85u, 0x3c6ef372u, 0xa54ff53au,
        0x510e527fu, 0x9b05688cu, 0x1f83d9abu, 0x5be0cd19u
    };
    std::vector<uint8_t> buf(msg.begin(), msg.end());
    uint64_t bitLen = static_cast<uint64_t>(buf.size()) * 8ULL;
    buf.push_back(0x80u);
    while ((buf.size() % 64) != 56) buf.push_back(0x00u);
    for (int i = 7; i >= 0; --i) buf.push_back(static_cast<uint8_t>((bitLen >> (i * 8)) & 0xFFu));
    for (size_t off = 0; off < buf.size(); off += 64) {
        uint32_t w[64];
        for (int i = 0; i < 16; ++i) {
            w[i] = (static_cast<uint32_t>(buf[off + i * 4]) << 24) |
                   (static_cast<uint32_t>(buf[off + i * 4 + 1]) << 16) |
                   (static_cast<uint32_t>(buf[off + i * 4 + 2]) << 8) |
                   (static_cast<uint32_t>(buf[off + i * 4 + 3]));
        }
        for (int i = 16; i < 64; ++i) {
            uint32_t s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3);
            uint32_t s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16] + s0 + w[i - 7] + s1;
        }
        uint32_t a = H[0], b = H[1], c = H[2], d = H[3], e = H[4], f = H[5], g = H[6], h = H[7];
        for (int i = 0; i < 64; ++i) {
            uint32_t S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
            uint32_t ch = (e & f) ^ ((~e) & g);
            uint32_t t1 = h + S1 + ch + K[i] + w[i];
            uint32_t S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
            uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
            uint32_t t2 = S0 + maj;
            h = g; g = f; f = e; e = d + t1;
            d = c; c = b; b = a; a = t1 + t2;
        }
        H[0] += a; H[1] += b; H[2] += c; H[3] += d;
        H[4] += e; H[5] += f; H[6] += g; H[7] += h;
    }
    char hex[65];
    for (int i = 0; i < 8; ++i) std::snprintf(hex + i * 8, 9, "%08x", H[i]);
    hex[64] = '\0';
    return std::string(hex, 64);
}

inline std::string base64_encode(const std::string& in) {
    static const char* B = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    std::string out;
    int val = 0, valb = -6;
    for (unsigned char c : in) {
        val = (val << 8) + c;
        valb += 8;
        while (valb >= 0) {
            out.push_back(B[(val >> valb) & 0x3F]);
            valb -= 6;
        }
    }
    if (valb > -6) out.push_back(B[((val << 8) >> (valb + 8)) & 0x3F]);
    while (out.size() % 4) out.push_back('=');
    return out;
}

inline std::string base64_decode(const std::string& in) {
    static const std::vector<int> T = [] {
        std::vector<int> t(256, -1);
        const char* B = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
        for (int i = 0; i < 64; ++i) t[static_cast<unsigned char>(B[i])] = i;
        return t;
    }();
    std::string out;
    int val = 0, valb = -8;
    for (unsigned char c : in) {
        if (std::isspace(c)) continue;
        if (c == '=') break;
        if (T[c] == -1) throw RuntimeError2("Input Base64 tidak valid", 0);
        val = (val << 6) + T[c];
        valb += 6;
        if (valb >= 0) {
            out.push_back(static_cast<char>((val >> valb) & 0xFF));
            valb -= 8;
        }
    }
    return out;
}

// ---------------------------------------------------------------------
// JSON Parser & Serializer (RFC 8259, float utuh tetap berakhiran .0)
// ---------------------------------------------------------------------
inline std::string json_quote(const std::string& s) {
    std::string out = "\"";
    for (unsigned char c : s) {
        switch (c) {
            case '"': out += "\\\""; break;
            case '\\': out += "\\\\"; break;
            case '\n': out += "\\n"; break;
            case '\t': out += "\\t"; break;
            case '\r': out += "\\r"; break;
            case '\b': out += "\\b"; break;
            case '\f': out += "\\f"; break;
            default:
                if (c < 0x20) {
                    char buf[8];
                    std::snprintf(buf, sizeof(buf), "\\u%04x", c);
                    out += buf;
                } else {
                    out += static_cast<char>(c);
                }
        }
    }
    out += '"';
    return out;
}

inline std::string json_stringify(const Value& v, int indent = 0, int depth = 0) {
    if (v.t == VT::Null) return "null";
    if (v.t == VT::Bool) return v.b ? "true" : "false";
    if (v.t == VT::Int) return std::to_string(v.i);
    if (v.t == VT::Float) {
        if (!std::isfinite(v.d)) throw RuntimeError2("Float non-finite tidak valid di JSON", 0);
        char buf[64];
        std::snprintf(buf, sizeof(buf), "%.15g", v.d);
        std::string s(buf);
        if (s.find('.') == std::string::npos && s.find('e') == std::string::npos && s.find('E') == std::string::npos) {
            s += ".0";
        }
        return s;
    }
    if (v.t == VT::Str) return json_quote(v.s);
    if (v.t == VT::List) {
        if (v.list->empty()) return "[]";
        std::string out = "[";
        for (size_t i = 0; i < v.list->size(); ++i) {
            if (i) out += (indent > 0 ? ",\n" : ", ");
            else if (indent > 0) out += "\n";
            if (indent > 0) out += std::string((depth + 1) * indent, ' ');
            out += json_stringify((*v.list)[i], indent, depth + 1);
        }
        if (indent > 0) out += "\n" + std::string(depth * indent, ' ');
        return out + "]";
    }
    if (v.t == VT::Map) {
        if (v.map->empty()) return "{}";
        std::string out = "{";
        for (size_t i = 0; i < v.map->size(); ++i) {
            if (i) out += (indent > 0 ? ",\n" : ", ");
            else if (indent > 0) out += "\n";
            if (indent > 0) out += std::string((depth + 1) * indent, ' ');
            out += json_quote((*v.map)[i].first) + ": " +
                   json_stringify((*v.map)[i].second, indent, depth + 1);
        }
        if (indent > 0) out += "\n" + std::string(depth * indent, ' ');
        return out + "}";
    }
    throw RuntimeError2("Nilai tidak dapat diserialisasi ke JSON", 0);
}

struct JsonParser {
    const std::string& s;
    size_t i = 0;
    explicit JsonParser(const std::string& str) : s(str) {}
    void ws() { while (i < s.size() && std::isspace(static_cast<unsigned char>(s[i]))) ++i; }
    char peek() { ws(); return i < s.size() ? s[i] : '\0'; }
    void expect(char c) {
        ws();
        if (i >= s.size() || s[i] != c) throw RuntimeError2(std::string("JSON tidak valid: diharapkan '") + c + "'", 0);
        ++i;
    }
    unsigned int hex4() {
        if (i + 4 > s.size()) throw RuntimeError2("JSON tidak valid: \\u tidak lengkap", 0);
        unsigned int v = 0;
        for (int k = 0; k < 4; ++k) {
            char c = s[i++];
            v <<= 4;
            if (c >= '0' && c <= '9') v |= static_cast<unsigned int>(c - '0');
            else if (c >= 'a' && c <= 'f') v |= static_cast<unsigned int>(c - 'a' + 10);
            else if (c >= 'A' && c <= 'F') v |= static_cast<unsigned int>(c - 'A' + 10);
            else throw RuntimeError2("JSON tidak valid: digit hex buruk", 0);
        }
        return v;
    }
    std::string parseStr() {
        expect('"');
        std::string out;
        while (i < s.size()) {
            char c = s[i++];
            if (c == '"') return out;
            if (static_cast<unsigned char>(c) < 0x20)
                throw RuntimeError2("JSON tidak valid: karakter kontrol tanpa escape", 0);
            if (c == '\\') {
                if (i >= s.size()) break;
                char e = s[i++];
                if (e == '"' || e == '\\' || e == '/') out += e;
                else if (e == 'n') out += '\n';
                else if (e == 't') out += '\t';
                else if (e == 'r') out += '\r';
                else if (e == 'b') out += '\b';
                else if (e == 'f') out += '\f';
                else if (e == 'u') {
                    unsigned int cp = hex4();
                    if (cp >= 0xD800 && cp <= 0xDBFF && i + 1 < s.size() && s[i] == '\\' && s[i + 1] == 'u') {
                        size_t save = i; i += 2;
                        unsigned int lo = hex4();
                        if (lo >= 0xDC00 && lo <= 0xDFFF) cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00);
                        else i = save;
                    }
                    append_utf8_cp(out, cp);
                } else throw RuntimeError2(std::string("JSON tidak valid: escape \\") + e, 0);
                continue;
            }
            out += c;
        }
        throw RuntimeError2("JSON tidak valid: string tidak ditutup", 0);
    }
    Value parseVal() {
        char c = peek();
        if (c == '{') {
            ++i;
            ValueMap m;
            if (peek() == '}') { ++i; return Value::mapOf(std::move(m)); }
            while (true) {
                std::string k = parseStr();
                expect(':');
                Value val = parseVal();
                m.set(k, std::move(val));
                char nxt = peek();
                if (nxt == ',') { ++i; continue; }
                if (nxt == '}') { ++i; break; }
                throw RuntimeError2("JSON tidak valid: diharapkan ',' atau '}'", 0);
            }
            return Value::mapOf(std::move(m));
        }
        if (c == '[') {
            ++i;
            ValueList arr;
            if (peek() == ']') { ++i; return Value::listOf(std::move(arr)); }
            while (true) {
                arr.push_back(parseVal());
                char nxt = peek();
                if (nxt == ',') { ++i; continue; }
                if (nxt == ']') { ++i; break; }
                throw RuntimeError2("JSON tidak valid: diharapkan ',' atau ']'", 0);
            }
            return Value::listOf(std::move(arr));
        }
        if (c == '"') return Value::str(parseStr());
        if (s.compare(i, 4, "true") == 0) { i += 4; return Value::boolean(true); }
        if (s.compare(i, 5, "false") == 0) { i += 5; return Value::boolean(false); }
        if (s.compare(i, 4, "null") == 0) { i += 4; return Value::null(); }
        size_t start = i;
        bool isF = false;
        if (i < s.size() && s[i] == '-') ++i;
        if (i >= s.size() || !std::isdigit(static_cast<unsigned char>(s[i])))
            throw RuntimeError2("JSON tidak valid pada posisi " + std::to_string(start), 0);
        if (s[i] == '0') {
            ++i;
            if (i < s.size() && std::isdigit(static_cast<unsigned char>(s[i])))
                throw RuntimeError2("JSON tidak valid: nol di depan angka", 0);
        } else {
            while (i < s.size() && std::isdigit(static_cast<unsigned char>(s[i]))) ++i;
        }
        if (i < s.size() && s[i] == '.') {
            isF = true; ++i;
            if (i >= s.size() || !std::isdigit(static_cast<unsigned char>(s[i])))
                throw RuntimeError2("JSON tidak valid: pecahan tanpa digit", 0);
            while (i < s.size() && std::isdigit(static_cast<unsigned char>(s[i]))) ++i;
        }
        if (i < s.size() && (s[i] == 'e' || s[i] == 'E')) {
            isF = true; ++i;
            if (i < s.size() && (s[i] == '+' || s[i] == '-')) ++i;
            if (i >= s.size() || !std::isdigit(static_cast<unsigned char>(s[i])))
                throw RuntimeError2("JSON tidak valid: eksponen tanpa digit", 0);
            while (i < s.size() && std::isdigit(static_cast<unsigned char>(s[i]))) ++i;
        }
        std::string num = s.substr(start, i - start);
        try {
            if (!isF) {
                size_t p = 0;
                long long iv = std::stoll(num, &p);
                if (p == num.size()) return Value::integer(iv);
            }
            size_t p = 0;
            double dv = std::stod(num, &p);
            if (p != num.size() || !std::isfinite(dv)) throw RuntimeError2("JSON angka buruk", 0);
            return Value::floating(dv);
        } catch (...) {
            throw RuntimeError2("JSON tidak valid: angka '" + num + "'", 0);
        }
    }
};

inline Value json_parse(const std::string& text) {
    JsonParser p(text);
    Value v = p.parseVal();
    p.ws();
    if (p.i != text.size()) throw RuntimeError2("JSON tidak valid: sisa karakter", 0);
    return v;
}

// ---------------------------------------------------------------------
// VM Evaluator C++23
// ---------------------------------------------------------------------
struct BreakSig {};
struct ContinueSig {};
struct ReturnSig { Value value; };

class VM {
public:
    struct DepthGuard {
        static constexpr int MAX_DEPTH = 1024;
        int& depth;
        int line;
        DepthGuard(int& d, int ln) : depth(d), line(ln) {
            if (++depth > MAX_DEPTH) {
                --depth;
                throw RuntimeError2("Kedalaman rekursi maksimum terlampaui (batas 1024)", line);
            }
        }
        ~DepthGuard() { --depth; }
    };

    const Program* prog_ = nullptr;
    std::shared_ptr<Environment> globalEnv;
    std::vector<fs::path> fileDirStack_;
    std::unordered_map<std::string, std::shared_ptr<ModuleObj>> importCache_;
    std::unordered_set<std::string> activeImports_;
    std::mt19937_64 rng_{std::random_device{}()};
    int callDepth_ = 0;

    explicit VM(const Program& prog, const std::string& sourceFile = "<input>")
        : prog_(&prog) {
        globalEnv = std::make_shared<Environment>();
        std::error_code ec;
        fs::path sp = u8path_mohede(sourceFile);
        if (!sourceFile.empty() && sourceFile[0] != '<' && fs::exists(sp, ec)) {
            fileDirStack_.push_back(fs::weakly_canonical(sp, ec).parent_path());
        } else {
            fileDirStack_.push_back(fs::current_path());
        }
        installBuiltins();
    }

    static VM*& activeVM() {
        static thread_local VM* cur = nullptr;
        return cur;
    }

    void run() {
        VM* prev = activeVM();
        activeVM() = this;
        try {
            execStatements(prog_->body, globalEnv);
        } catch (...) {
            activeVM() = prev;
            throw;
        }
        activeVM() = prev;
    }

    void evalReplProgram(const Program& p, std::shared_ptr<Environment>& env,
                         bool& hasVal, Value& outVal) {
        hasVal = false;
        VM* prev = activeVM();
        activeVM() = this;
        try {
            for (size_t k = 0; k < p.body.size(); ++k) {
                const auto& st = p.body[k];
                if (k + 1 == p.body.size() && st->kind == StmtKind::ExprStmt) {
                    outVal = evalExpr(*st->value, env);
                    hasVal = true;
                } else {
                    execStmt(*st, env);
                }
            }
        } catch (...) {
            activeVM() = prev;
            throw;
        }
        activeVM() = prev;
    }

    // -----------------------------------------------------------------
    // Nilai Helpers
    // -----------------------------------------------------------------
    static std::string typeName(const Value& v) {
        switch (v.t) {
            case VT::Null: return "null";
            case VT::Bool: return "bool";
            case VT::Int: return "int";
            case VT::Float: return "float";
            case VT::Str: return "string";
            case VT::List: return "list";
            case VT::Map: return "map";
            case VT::Func:
            case VT::Native: return "function";
            case VT::Class: return "class";
            case VT::Instance: return v.inst->cls->name;
            case VT::Module: return "module";
            case VT::Super: return "super";
        }
        return "unknown";
    }

    static bool truthy(const Value& v) {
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

    static std::string formatFloat(double v) {
        if (std::isnan(v)) return "nan";
        if (std::isinf(v)) return v > 0 ? "inf" : "-inf";
        char buf[64];
        std::snprintf(buf, sizeof(buf), "%.15g", v);
        return std::string(buf);
    }

    static bool isSimpleIdent(const std::string& s) {
        if (s.empty()) return false;
        unsigned char c0 = static_cast<unsigned char>(s[0]);
        if (!(std::isalpha(c0) || c0 == '_')) return false;
        for (unsigned char c : s) if (!(std::isalnum(c) || c == '_')) return false;
        return true;
    }

    std::string stringifyFlat(const Value& v, bool nested = false) const {
        switch (v.t) {
            case VT::Null: return "null";
            case VT::Bool: return v.b ? "true" : "false";
            case VT::Int: return std::to_string(v.i);
            case VT::Float: return formatFloat(v.d);
            case VT::Str: return nested ? json_quote(v.s) : v.s;
            case VT::List: {
                std::string out = "[";
                for (size_t k = 0; k < v.list->size(); ++k) {
                    if (k) out += ", ";
                    out += stringifyFlat((*v.list)[k], true);
                }
                return out + "]";
            }
            case VT::Map: {
                std::string out = "{";
                for (size_t k = 0; k < v.map->size(); ++k) {
                    if (k) out += ", ";
                    const std::string& key = (*v.map)[k].first;
                    out += (isSimpleIdent(key) ? key : json_quote(key)) + ": " +
                           stringifyFlat((*v.map)[k].second, true);
                }
                return out + "}";
            }
            case VT::Func: return "<fungsi " + v.ufn->name + ">";
            case VT::Native: return "<fungsi bawaan " + v.nativeName + ">";
            case VT::Class: return "<kelas " + v.cls->name + ">";
            case VT::Instance: return "<" + v.inst->cls->name + ">";
            case VT::Module: return "<modul " + v.mod->name + ">";
            case VT::Super: return "<induk>";
        }
        return "";
    }

    static double toDouble(const Value& v, int line) {
        if (v.t == VT::Int) return static_cast<double>(v.i);
        if (v.t == VT::Float) return v.d;
        throw RuntimeError2("Diharapkan angka, mendapat " + typeName(v), line);
    }

    static long long toIntNum(const Value& v, int line) {
        if (v.t == VT::Int) return v.i;
        if (v.t == VT::Float) return static_cast<long long>(v.d);
        throw RuntimeError2("Diharapkan angka bulat, mendapat " + typeName(v), line);
    }

    static bool valuesEqual(const Value& a, const Value& b) {
        if (a.t == VT::Bool || b.t == VT::Bool)
            return a.t == VT::Bool && b.t == VT::Bool && a.b == b.b;
        if (a.isNumber() && b.isNumber()) {
            long double x = (a.t == VT::Int) ? static_cast<long double>(a.i) : static_cast<long double>(a.d);
            long double y = (b.t == VT::Int) ? static_cast<long double>(b.i) : static_cast<long double>(b.d);
            return x == y;
        }
        if (a.t != b.t) return false;
        switch (a.t) {
            case VT::Null: return true;
            case VT::Str: return a.s == b.s;
            case VT::List:
                if (a.list == b.list) return true;
                if (a.list->size() != b.list->size()) return false;
                for (size_t k = 0; k < a.list->size(); ++k)
                    if (!valuesEqual((*a.list)[k], (*b.list)[k])) return false;
                return true;
            case VT::Map:
                if (a.map == b.map) return true;
                if (a.map->size() != b.map->size()) return false;
                for (const auto& kv : *a.map) {
                    const Value* other = b.map->findPtr(kv.first);
                    if (!other || !valuesEqual(kv.second, *other)) return false;
                }
                return true;
            case VT::Class: return a.cls == b.cls;
            case VT::Instance: return a.inst == b.inst;
            case VT::Module: return a.mod == b.mod;
            case VT::Func: return a.ufn == b.ufn;
            case VT::Native: return a.native == b.native;
            default: return false;
        }
    }

    static int compareValues(const Value& a, const Value& b, int line) {
        if (a.isNumber() && b.isNumber()) {
            long double x = (a.t == VT::Int) ? static_cast<long double>(a.i) : static_cast<long double>(a.d);
            long double y = (b.t == VT::Int) ? static_cast<long double>(b.i) : static_cast<long double>(b.d);
            return (x < y) ? -1 : (x > y ? 1 : 0);
        }
        if (a.t == VT::Str && b.t == VT::Str) {
            return (a.s < b.s) ? -1 : (a.s > b.s ? 1 : 0);
        }
        throw RuntimeError2("Tidak dapat membandingkan tipe " + typeName(a) + " dan " + typeName(b), line);
    }

    // -----------------------------------------------------------------
    // Environment & Type Checking
    // -----------------------------------------------------------------
    static Environment* findEnv(const std::string& name, const std::shared_ptr<Environment>& env) {
        Environment* e = env.get();
        while (e) {
            if (e->vars.count(name)) return e;
            e = e->parent.get();
        }
        return nullptr;
    }

    std::shared_ptr<ClassObj> resolveClassRef(const std::string& name,
                                              const std::shared_ptr<Environment>& env) const {
        auto dot = name.find('.');
        if (dot != std::string::npos) {
            std::string modName = name.substr(0, dot);
            std::string clsName = name.substr(dot + 1);
            Environment* owner = findEnv(modName, env);
            if (owner && owner->vars[modName].t == VT::Module) {
                auto& menv = owner->vars[modName].mod->env;
                auto it = menv->vars.find(clsName);
                if (it != menv->vars.end() && it->second.t == VT::Class) return it->second.cls;
            }
            return nullptr;
        }
        Environment* owner = findEnv(name, env);
        if (owner && owner->vars[name].t == VT::Class) return owner->vars[name].cls;
        return nullptr;
    }

    void checkType(const Value& val, const std::string& rawType,
                   const std::shared_ptr<Environment>& env, int line) const {
        if (rawType.empty()) return;
        std::string lo = rawType;
        for (char& c : lo) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
        if (lo == "any" || lo == "semua") return;
        bool ok = false;
        if (lo == "bulat" || lo == "int" || lo == "integer") ok = (val.t == VT::Int);
        else if (lo == "pecahan" || lo == "float") ok = (val.t == VT::Int || val.t == VT::Float);
        else if (lo == "angka" || lo == "number") ok = val.isNumber();
        else if (lo == "teks" || lo == "string" || lo == "str") ok = (val.t == VT::Str);
        else if (lo == "logika" || lo == "bool" || lo == "boolean") ok = (val.t == VT::Bool);
        else if (lo == "daftar" || lo == "list" || lo == "array") ok = (val.t == VT::List);
        else if (lo == "objek" || lo == "map" || lo == "dict") ok = (val.t == VT::Map);
        else if (lo == "kosong" || lo == "null" || lo == "nil") ok = (val.t == VT::Null);
        else if (lo == "tugas" || lo == "fn" || lo == "fungsi" || lo == "function")
            ok = (val.t == VT::Func || val.t == VT::Native);
        else {
            auto cls = resolveClassRef(rawType, env);
            if (cls) ok = (val.t == VT::Instance && val.inst->cls->isSubclassOf(cls.get()));
            else throw RuntimeError2("Tipe anotasi tidak dikenal: '" + rawType + "'", line);
        }
        if (!ok) {
            throw RuntimeError2("Tipe tidak cocok: diharapkan " + rawType +
                                ", mendapat " + typeName(val) +
                                " (nilai: " + stringifyFlat(val, true) + ")", line);
        }
    }

    // -----------------------------------------------------------------
    // Execution
    // -----------------------------------------------------------------
    void execStatements(const std::vector<StmtP>& stmts, std::shared_ptr<Environment>& env) {
        // Hoist FnDecl dalam blok ini agar saling memanggil sebelum definisi
        for (const auto& st : stmts) {
            if (st && st->kind == StmtKind::FnDecl) {
                auto uf = std::make_shared<UserFunction>();
                uf->name = st->name;
                uf->asinkron = st->asinkron;
                uf->params = st->params;
                uf->returnType = st->typeName;
                uf->syarat = st->syarat;
                uf->jamin = st->jamin;
                uf->bodyIsBlock = true;
                uf->bodyStmts = st->body;
                uf->closure = env;
                env->vars[st->name] = Value::funcOf(uf);
                env->consts.erase(st->name);
            }
        }
        for (const auto& st : stmts) {
            if (!st) continue;
            if (st->kind == StmtKind::FnDecl) continue; // sudah di-hoist
            execStmt(*st, env);
        }
    }

    void execBlockScoped(const std::vector<StmtP>& stmts, const std::shared_ptr<Environment>& parent) {
        auto child = Environment::makeChild(parent);
        execStatements(stmts, child);
    }

    // Siapkan seluruh instruksi sebelum menulis variabel apa pun. Tanpa
    // deklarasi atau panggilan, alamat sel dalam scope ini tetap stabil.
    static bool loopBulat(const Stmt& st, const std::shared_ptr<Environment>& env) {
        const Expr& cond = *st.value;
        if (cond.kind != ExprKind::Binary || st.body.empty() ||
            (cond.name != "<" && cond.name != "<=" && cond.name != ">" && cond.name != ">="))
            return false;
        struct Instruksi {
            char op;
            long long *dst, *a, *b;
        };
        std::vector<Instruksi> kode;
        std::deque<long long> sementara;
        auto sel = [&](const Expr& e, bool tulis) -> long long* {
            if (e.kind == ExprKind::NumInt && !e.hasHighBit && !tulis) return &sementara.emplace_back(e.i);
            if (e.kind != ExprKind::Var) return nullptr;
            auto pemilik = findEnv(e.name, env);
            if (!pemilik || (tulis && pemilik->consts.count(e.name))) return nullptr;
            auto& v = pemilik->vars.at(e.name);
            return v.t == VT::Int ? &v.i : nullptr;
        };
        auto baca = [&](auto&& self, const Expr& e) -> long long* {
            if (e.kind != ExprKind::Binary) return sel(e, false);
            if (e.name != "+" && e.name != "-" && e.name != "*" &&
                !(e.name == "%" && e.right->kind == ExprKind::NumInt && e.right->i > 0))
                return nullptr;
            auto a = self(self, *e.left);
            auto b = self(self, *e.right);
            if (!a || !b) return nullptr;
            auto dst = &sementara.emplace_back(0);
            kode.push_back({e.name[0], dst, a, b});
            return dst;
        };
        auto kiri = sel(*cond.left, false);
        auto kanan = sel(*cond.right, false);
        if (!kiri || !kanan) return false;
        for (const auto& s : st.body) {
            if (s->kind != StmtKind::ExprStmt || !s->value) return false;
            const auto& e = *s->value;
            if (e.kind != ExprKind::Assign ||
                (e.name != "=" && e.name != "+=" && e.name != "-=" && e.name != "*="))
                return false;
            auto dst = sel(*e.left, true);
            auto src = baca(baca, *e.right);
            if (!dst || !src) return false;
            kode.push_back({e.name[0], dst, dst, src});
        }
        if (cond.name[0] == '>') std::swap(kiri, kanan);
        const bool inklusif = cond.name.size() == 2;
        while (inklusif ? *kiri <= *kanan : *kiri < *kanan) {
            for (const auto& ins : kode) {
                const auto a = static_cast<uint64_t>(*ins.a);
                const auto b = static_cast<uint64_t>(*ins.b);
                switch (ins.op) {
                    case '=': *ins.dst = *ins.b; break;
                    case '+': *ins.dst = static_cast<long long>(a + b); break;
                    case '-': *ins.dst = static_cast<long long>(a - b); break;
                    case '*': *ins.dst = static_cast<long long>(a * b); break;
                    case '%': {
                        const auto r = *ins.a % *ins.b;
                        *ins.dst = r < 0 ? r + *ins.b : r;
                        break;
                    }
                }
            }
        }
        return true;
    }

    void execStmt(const Stmt& st, std::shared_ptr<Environment>& env) {
        switch (st.kind) {
            case StmtKind::Let:
            case StmtKind::Const: {
                if (env->consts.count(st.name)) {
                    throw RuntimeError2("Tidak dapat mendefinisikan ulang konstanta '" + st.name + "'", st.line);
                }
                Value val = st.value ? evalExpr(*st.value, env) : Value::null();
                if (!st.typeName.empty()) checkType(val, st.typeName, env, st.line);
                env->vars[st.name] = val;
                if (st.kind == StmtKind::Const) env->consts[st.name] = true;
                if (!st.typeName.empty()) env->declaredTypes[st.name] = st.typeName;
                else env->declaredTypes.erase(st.name);
                break;
            }
            case StmtKind::FnDecl: {
                auto uf = std::make_shared<UserFunction>();
                uf->name = st.name;
                uf->asinkron = st.asinkron;
                uf->params = st.params;
                uf->returnType = st.typeName;
                uf->syarat = st.syarat;
                uf->jamin = st.jamin;
                uf->bodyIsBlock = true;
                uf->bodyStmts = st.body;
                uf->closure = env;
                env->vars[st.name] = Value::funcOf(uf);
                break;
            }
            case StmtKind::ClassDecl: {
                auto cls = std::make_shared<ClassObj>();
                cls->name = st.name;
                cls->fields = st.fields;
                cls->closure = env;
                if (!st.parentName.empty()) {
                    auto parentCls = resolveClassRef(st.parentName, env);
                    if (!parentCls) {
                        throw RuntimeError2("Kelas induk '" + st.parentName + "' tidak ditemukan", st.line);
                    }
                    cls->parent = parentCls;
                }
                for (const auto& m : st.methods) {
                    auto uf = std::make_shared<UserFunction>();
                    uf->name = m->name;
                    uf->params = m->params;
                    uf->returnType = m->typeName;
                    uf->syarat = m->syarat;
                    uf->jamin = m->jamin;
                    uf->bodyIsBlock = true;
                    uf->bodyStmts = m->body;
                    uf->closure = env;
                    uf->ownerClass = cls;
                    cls->methods[m->name] = uf;
                }
                env->vars[st.name] = Value::classOf(cls);
                break;
            }
            case StmtKind::Namespace: {
                auto child = Environment::makeChild(env);
                execStatements(st.body, child);
                if (env->consts[st.name]) throw RuntimeError2("Tidak dapat menimpa konstanta " + st.name, st.line);
                env->vars[st.name] = Value::moduleOf(std::make_shared<ModuleObj>(
                    ModuleObj{st.name, "", child, nullptr}));
                break;
            }
            case StmtKind::Import: {
                auto mod = execImport(st);
                std::string alias = st.name.empty() ? mod->name : st.name;
                env->vars[alias] = Value::moduleOf(mod);
                break;
            }
            case StmtKind::ExprStmt:
                evalExpr(*st.value, env);
                break;
            case StmtKind::Block:
                execBlockScoped(st.body, env);
                break;
            case StmtKind::If:
                if (truthy(evalExpr(*st.value, env))) {
                    execBlockScoped(st.body, env);
                } else if (!st.elseBody.empty()) {
                    if (st.elseBody.size() == 1 && st.elseBody[0]->kind == StmtKind::If) {
                        execStmt(*st.elseBody[0], env);
                    } else {
                        execBlockScoped(st.elseBody, env);
                    }
                }
                break;
            case StmtKind::While:
                if (loopBulat(st, env)) break;
                while (truthy(evalExpr(*st.value, env))) {
                    try { execBlockScoped(st.body, env); }
                    catch (ContinueSig) { continue; }
                    catch (BreakSig) { break; }
                }
                break;
            case StmtKind::Repeat: {
                Value cv = evalExpr(*st.value, env);
                if (!cv.isNumber()) throw RuntimeError2("'ulangi' butuh jumlah angka", st.line);
                long long n = toIntNum(cv, st.line);
                if (n < 0) throw RuntimeError2("'ulangi' butuh jumlah >= 0", st.line);
                for (long long k = 0; k < n; ++k) {
                    try { execBlockScoped(st.body, env); }
                    catch (ContinueSig) { continue; }
                    catch (BreakSig) { break; }
                }
                break;
            }
            case StmtKind::ForIn: {
                Value iter = evalExpr(*st.value, env);
                ValueList items;
                if (iter.t == VT::List) items = *iter.list;
                else if (iter.t == VT::Map) {
                    for (const auto& kv : *iter.map) items.push_back(Value::str(kv.first));
                } else if (iter.t == VT::Str) {
                    for (const auto& ch : split_utf8_chars(iter.s)) items.push_back(Value::str(ch));
                } else {
                    throw RuntimeError2("Tidak dapat mengiterasi tipe " + typeName(iter), st.line);
                }
                for (const auto& item : items) {
                    auto loopEnv = Environment::makeChild(env);
                    loopEnv->vars[st.name] = item;
                    try { execBlockScoped(st.body, loopEnv); }
                    catch (ContinueSig) { continue; }
                    catch (BreakSig) { break; }
                }
                break;
            }
            case StmtKind::ForRange: {
                Value sv = evalExpr(*st.value, env);
                Value ev = evalExpr(*st.rangeEnd, env);
                if (!sv.isNumber() || !ev.isNumber()) {
                    throw RuntimeError2("Perulangan 'hitung/untuk ... sampai ...' butuh angka bulat", st.line);
                }
                long long s = toIntNum(sv, st.line);
                long long e = toIntNum(ev, st.line);
                long long step = (s <= e) ? 1 : -1;
                if (st.rangeStep) {
                    Value spv = evalExpr(*st.rangeStep, env);
                    if (!spv.isNumber()) throw RuntimeError2("'langkah' pada perulangan harus berupa angka", st.line);
                    step = toIntNum(spv, st.line);
                    if (step == 0) throw RuntimeError2("'langkah' pada perulangan tidak boleh 0", st.line);
                }
                for (long long cur = s; (step > 0 ? cur <= e : cur >= e); cur += step) {
                    auto loopEnv = Environment::makeChild(env);
                    loopEnv->vars[st.name] = Value::integer(cur);
                    try { execBlockScoped(st.body, loopEnv); }
                    catch (ContinueSig) { continue; }
                    catch (BreakSig) { break; }
                }
                break;
            }
            case StmtKind::ForC: {
                auto loopEnv = Environment::makeChild(env);
                if (st.forInit) execStmt(*st.forInit, loopEnv);
                while (true) {
                    if (st.value && !truthy(evalExpr(*st.value, loopEnv))) break;
                    try { execBlockScoped(st.body, loopEnv); }
                    catch (ContinueSig) {}
                    catch (BreakSig) { break; }
                    if (st.forStep) evalExpr(*st.forStep, loopEnv);
                }
                break;
            }
            case StmtKind::Try:
                try {
                    execBlockScoped(st.body, env);
                } catch (const RuntimeError2& err) {
                    auto catchEnv = Environment::makeChild(env);
                    if (!st.name.empty()) {
                        catchEnv->vars[st.name] = Value::str(err.message + " (baris " +
                                                             std::to_string(err.line) + ", kolom " +
                                                             std::to_string(err.col) + ")");
                    }
                    execStatements(st.elseBody, catchEnv);
                }
                break;
            case StmtKind::Return:
                throw ReturnSig{st.value ? evalExpr(*st.value, env) : Value::null()};
            case StmtKind::Break:
                throw BreakSig{};
            case StmtKind::Continue:
                throw ContinueSig{};
        }
    }

    std::shared_ptr<ModuleObj> execImport(const Stmt& st) {
        fs::path baseDir = fileDirStack_.empty() ? fs::current_path() : fileDirStack_.back();
        auto resolved = resolve_import_path(st.importPath, baseDir);
        if (!resolved) {
            throw RuntimeError2("File/paket impor tidak ditemukan: '" + st.importPath + "'", st.line);
        }
        std::string canon = path_to_u8(*resolved);
        std::string defaultName = path_to_u8(u8path_mohede(st.importPath).stem());
        if (auto it = importCache_.find(canon); it != importCache_.end()) {
            // Kembalikan salinan wrapper dengan defaultName baru agar tidak meracuni alias cache
            auto copy = std::make_shared<ModuleObj>(*it->second);
            copy->name = defaultName;
            return copy;
        }
        if (activeImports_.count(canon)) {
            throw RuntimeError2("Impor melingkar terdeteksi pada: " + canon, st.line);
        }
        activeImports_.insert(canon);
        try {
            std::string src = read_text_file(*resolved);
            Lexer lx(src, canon);
            auto subProg = Parser(lx.tokenize(), canon, lx.normalizedSource()).parse();
            auto modEnv = Environment::makeChild(globalEnv);
            fileDirStack_.push_back(resolved->parent_path());
            try {
                execStatements(subProg->body, modEnv);
            } catch (...) {
                fileDirStack_.pop_back();
                throw;
            }
            fileDirStack_.pop_back();
            auto mod = std::make_shared<ModuleObj>();
            mod->name = defaultName;
            mod->canonicalPath = canon;
            mod->env = modEnv;
            mod->programKeepAlive = subProg;
            importCache_[canon] = mod;
            activeImports_.erase(canon);
            return mod;
        } catch (...) {
            activeImports_.erase(canon);
            throw;
        }
    }

    // -----------------------------------------------------------------
    // Call / OOP / Methods
    // -----------------------------------------------------------------
    Value instantiateClass(const std::shared_ptr<ClassObj>& cls,
                           std::vector<Value>& args, int line) {
        DepthGuard _dg(callDepth_, line);
        auto inst = std::make_shared<InstanceObj>();
        inst->cls = cls;
        // Inisialisasi field dari induk ke anak
        std::vector<std::shared_ptr<ClassObj>> chain;
        for (auto cur = cls; cur; cur = cur->parent) chain.push_back(cur);
        std::reverse(chain.begin(), chain.end());
        for (const auto& c : chain) {
            for (const auto& f : c->fields) {
                auto evalEnv = c->closure;
                Value val = f->value ? evalExpr(*f->value, evalEnv) : Value::null();
                if (!f->typeName.empty()) checkType(val, f->typeName, c->closure, f->line);
                inst->setField(f->name, val);
            }
        }
        // Cari konstruktor: baru -> init -> constructor
        std::shared_ptr<UserFunction> ctor;
        std::shared_ptr<ClassObj> owner;
        for (const char* cname : {"baru", "init", "constructor"}) {
            auto res = cls->lookupMethod(cname, cls);
            if (res.first) { ctor = res.first; owner = res.second; break; }
        }
        if (ctor) {
            callUserFunc(ctor, args, line, inst, owner);
        } else if (!args.empty()) {
            throw RuntimeError2("Kelas '" + cls->name + "' tidak memiliki konstruktor baru(...) tetapi diberi " +
                                std::to_string(args.size()) + " argumen", line);
        }
        return Value::instanceOf(inst);
    }

    Value callUserFunc(const std::shared_ptr<UserFunction>& fn,
                       std::vector<Value>& args, int line,
                       const std::shared_ptr<InstanceObj>& selfInst = nullptr,
                       const std::shared_ptr<ClassObj>& ownerCls = nullptr) {
        DepthGuard _dg(callDepth_, line);
        size_t req = 0;
        for (const auto& p : fn->params) if (!p.defaultExpr) ++req;
        if (args.size() < req || args.size() > fn->params.size()) {
            throw RuntimeError2("Fungsi '" + fn->name + "' butuh " + std::to_string(req) +
                                ".." + std::to_string(fn->params.size()) + " argumen, mendapat " +
                                std::to_string(args.size()), line);
        }
        auto callEnv = Environment::makeChild(fn->closure);
        auto effSelf = selfInst ? selfInst : fn->boundSelf;
        auto effOwner = ownerCls ? ownerCls : fn->ownerClass;
        if (effSelf) {
            callEnv->vars["ini"] = Value::instanceOf(effSelf);
            callEnv->vars["this"] = Value::instanceOf(effSelf);
            callEnv->vars["self"] = Value::instanceOf(effSelf);
            if (effOwner && effOwner->parent) {
                Value sp = Value::superOf(effSelf, effOwner->parent);
                callEnv->vars["induk"] = sp;
                callEnv->vars["super"] = sp;
            }
        }
        for (size_t k = 0; k < fn->params.size(); ++k) {
            const auto& ps = fn->params[k];
            Value v = (k < args.size()) ? args[k] : evalExpr(*ps.defaultExpr, callEnv);
            if (!ps.typeName.empty()) checkType(v, ps.typeName, fn->closure, line);
            callEnv->vars[ps.name] = v;
            if (!ps.typeName.empty()) callEnv->declaredTypes[ps.name] = ps.typeName;
        }
        if (fn->syarat) {
            if (!truthy(evalExpr(*fn->syarat, callEnv))) {
                throw RuntimeError2("Pra-kondisi (syarat) fungsi '" + fn->name + "' dilanggar", line);
            }
        }
        Value result = Value::null();
        if (!fn->bodyIsBlock) {
            result = evalExpr(*fn->exprBody, callEnv);
        } else {
            try {
                execStatements(fn->bodyStmts, callEnv);
            } catch (ReturnSig& r) {
                result = r.value;
            }
        }
        if (!fn->returnType.empty()) checkType(result, fn->returnType, fn->closure, line);
        if (fn->jamin) {
            callEnv->vars["hasil"] = result;
            if (!truthy(evalExpr(*fn->jamin, callEnv))) {
                throw RuntimeError2("Pasca-kondisi (jamin) fungsi '" + fn->name +
                                    "' dilanggar (hasil: " + stringifyFlat(result) + ")", line);
            }
        }
        return result;
    }

    Value callValue(Value callee, std::vector<Value>& args, int line) {
        if (callee.t == VT::Native) return callee.native(args, line);
        if (callee.t == VT::Class) return instantiateClass(callee.cls, args, line);
        if (callee.t == VT::Func && callee.ufn->asinkron) {
            auto fn = std::make_shared<UserFunction>(*callee.ufn);
            fn->closure.reset();
            fn->asinkron = false;
            auto jalan = fitur::asinkron<Value, RuntimeError2>([fn](auto& a,int ln) {
                Program kosong;
                VM vm(kosong);
                fn->closure = vm.globalEnv;
                activeVM() = &vm;
                return vm.callUserFunc(fn,a,ln);
            });
            return jalan(args,line);
        }
        if (callee.t == VT::Func) return callUserFunc(callee.ufn, args, line);
        throw RuntimeError2("Nilai bertipe " + typeName(callee) + " tidak dapat dipanggil", line);
    }

    Value evalMethodCall(Value obj, const std::string& mname,
                         std::vector<Value>& args, int line) {
        if (obj.panel) return ui::aksi<Value,RuntimeError2>(obj,mname,args,line,[this,line](Value fn){
            std::vector<Value> kosong;
            return callValue(fn,kosong,line);
        });
        if (obj.t == VT::Super) {
            if (!obj.cls) throw RuntimeError2("Kelas ini tidak memiliki induk", line);
            auto res = obj.cls->lookupMethod(mname, obj.cls);
            if (!res.first) throw RuntimeError2("Metode induk '" + mname + "' tidak ditemukan", line);
            return callUserFunc(res.first, args, line, obj.inst, res.second);
        }
        if (obj.t == VT::Module) {
            auto it = obj.mod->env->vars.find(mname);
            if (it == obj.mod->env->vars.end()) {
                // Cek fallback method parsial
                if ((obj.mod->name == "Kripto" && !detail::is_native_kripto_method(mname)) ||
                    (obj.mod->name == "Waktu" && !detail::is_native_waktu_method(mname)) ||
                    (obj.mod->name == "Berkas" && detail::is_python_only_berkas_method(mname))) {
                    throw NeedsPythonFallback("method '" + obj.mod->name + "." + mname + "' (runtime Python)");
                }
                throw RuntimeError2("Anggota '" + mname + "' tidak ditemukan pada modul '" + obj.mod->name + "'", line);
            }
            return callValue(it->second, args, line);
        }
        if (obj.t == VT::Instance) {
            if (Value* fv = obj.inst->findField(mname)) {
                return callValue(*fv, args, line);
            }
            auto res = obj.inst->cls->lookupMethod(mname, obj.inst->cls);
            if (res.first) return callUserFunc(res.first, args, line, obj.inst, res.second);
            throw RuntimeError2("Metode '" + mname + "' tidak ditemukan pada kelas '" + obj.inst->cls->name + "'", line);
        }
        if (obj.t == VT::List) {
            auto& vec = *obj.list;
            if (mname == "push") {
                if (args.empty()) throw RuntimeError2("push butuh minimal 1 argumen", line);
                for (const auto& a : args) vec.push_back(a);
                return obj;
            }
            if (mname == "pop") {
                if (vec.empty()) throw RuntimeError2("pop dari list kosong", line);
                long long idx = args.empty() ? -1 : toIntNum(args[0], line);
                long long sz = static_cast<long long>(vec.size());
                if (idx < 0) idx += sz;
                if (idx < 0 || idx >= sz) throw RuntimeError2("Indeks pop di luar batas", line);
                Value v = vec[static_cast<size_t>(idx)];
                vec.erase(vec.begin() + idx);
                return v;
            }
            if (mname == "len" || mname == "length" || mname == "panjang")
                return Value::integer(static_cast<long long>(vec.size()));
            if (mname == "contains" || mname == "includes") {
                if (args.empty()) throw RuntimeError2("contains butuh argumen", line);
                for (const auto& e : vec) if (valuesEqual(e, args[0])) return Value::boolean(true);
                return Value::boolean(false);
            }
            if (mname == "index") {
                if (args.empty()) throw RuntimeError2("index butuh argumen", line);
                for (size_t i = 0; i < vec.size(); ++i)
                    if (valuesEqual(vec[i], args[0])) return Value::integer(static_cast<long long>(i));
                return Value::integer(-1);
            }
            if (mname == "join") {
                std::string sep = args.empty() ? ", " : stringifyFlat(args[0]);
                std::string out;
                for (size_t i = 0; i < vec.size(); ++i) {
                    if (i) out += sep;
                    out += stringifyFlat(vec[i]);
                }
                return Value::str(out);
            }
            if (mname == "peta" || mname == "map") {
                if (args.size() != 1) throw RuntimeError2("peta butuh 1 argumen fungsi", line);
                ValueList out; out.reserve(vec.size());
                for (const auto& e : vec) {
                    std::vector<Value> a{e};
                    out.push_back(callValue(args[0], a, line));
                }
                return Value::listOf(std::move(out));
            }
            if (mname == "saring" || mname == "filter") {
                if (args.size() != 1) throw RuntimeError2("saring butuh 1 argumen fungsi", line);
                ValueList out;
                for (const auto& e : vec) {
                    std::vector<Value> a{e};
                    if (truthy(callValue(args[0], a, line))) out.push_back(e);
                }
                return Value::listOf(std::move(out));
            }
            if (mname == "lipat" || mname == "reduce") {
                if (args.empty() || args.size() > 2) throw RuntimeError2("lipat butuh 1 atau 2 argumen", line);
                Value acc; size_t start = 0;
                if (args.size() == 2) acc = args[1];
                else {
                    if (vec.empty()) throw RuntimeError2("lipat pada daftar kosong butuh nilai awal", line);
                    acc = vec[0]; start = 1;
                }
                for (size_t i = start; i < vec.size(); ++i) {
                    std::vector<Value> a{acc, vec[i]};
                    acc = callValue(args[0], a, line);
                }
                return acc;
            }
            if (mname == "urut" || mname == "sort") {
                ValueList out = vec;
                if (args.size() == 1) {
                    std::stable_sort(out.begin(), out.end(), [&](const Value& x, const Value& y) {
                        std::vector<Value> ax{x}, ay{y};
                        return compareValues(callValue(args[0], ax, line), callValue(args[0], ay, line), line) < 0;
                    });
                } else {
                    std::stable_sort(out.begin(), out.end(), [&](const Value& x, const Value& y) {
                        return compareValues(x, y, line) < 0;
                    });
                }
                return Value::listOf(std::move(out));
            }
            if (mname == "balik" || mname == "reverse") {
                ValueList out(vec.rbegin(), vec.rend());
                return Value::listOf(std::move(out));
            }
            if (mname == "irisan" || mname == "slice") {
                if (args.empty() || args.size() > 2) throw RuntimeError2("irisan butuh 1 atau 2 argumen", line);
                long long sz = static_cast<long long>(vec.size());
                long long a = toIntNum(args[0], line);
                long long b = args.size() == 2 ? toIntNum(args[1], line) : sz;
                if (a < 0) a = std::max(0LL, sz + a);
                if (b < 0) b = std::max(0LL, sz + b);
                a = std::min(sz, std::max(0LL, a));
                b = std::min(sz, std::max(0LL, b));
                ValueList out;
                for (long long i = a; i < b; ++i) out.push_back(vec[static_cast<size_t>(i)]);
                return Value::listOf(std::move(out));
            }
            if (mname == "jumlah" || mname == "sum") {
                Value tot = Value::integer(0);
                for (const auto& e : vec) {
                    if (!e.isNumber()) throw RuntimeError2("jumlah/sum butuh daftar angka", line);
                    tot = addValues(tot, e, line);
                }
                return tot;
            }
            throw RuntimeError2("Method daftar '" + mname + "' tidak dikenal", line);
        }
        if (obj.t == VT::Str) {
            const std::string& s = obj.s;
            if (mname == "upper") {
                std::string o = s;
                for (char& c : o) c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
                return Value::str(o);
            }
            if (mname == "lower") {
                std::string o = s;
                for (char& c : o) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
                return Value::str(o);
            }
            if (mname == "trim") return Value::str(trim_str(s));
            if (mname == "len" || mname == "length" || mname == "panjang")
                return Value::integer(static_cast<long long>(split_utf8_chars(s).size()));
            if (mname == "split") {
                ValueList out;
                if (args.empty()) {
                    std::istringstream iss(s); std::string tok;
                    while (iss >> tok) out.push_back(Value::str(tok));
                } else {
                    if (args[0].t != VT::Str) throw RuntimeError2("Pemisah split harus string", line);
                    const std::string& sep = args[0].s;
                    if (sep.empty()) {
                        for (const auto& ch : split_utf8_chars(s)) out.push_back(Value::str(ch));
                    } else {
                        size_t pos = 0;
                        while (true) {
                            auto p = s.find(sep, pos);
                            if (p == std::string::npos) { out.push_back(Value::str(s.substr(pos))); break; }
                            out.push_back(Value::str(s.substr(pos, p - pos)));
                            pos = p + sep.size();
                        }
                    }
                }
                return Value::listOf(std::move(out));
            }
            if (mname == "replace" || mname == "ganti") {
                if (args.size() != 2 || args[0].t != VT::Str || args[1].t != VT::Str)
                    throw RuntimeError2("replace/ganti butuh 2 string", line);
                const std::string& oldS = args[0].s;
                const std::string& newS = args[1].s;
                if (oldS.empty()) return Value::str(s);
                std::string out; size_t pos = 0;
                while (true) {
                    auto p = s.find(oldS, pos);
                    if (p == std::string::npos) { out += s.substr(pos); break; }
                    out += s.substr(pos, p - pos) + newS;
                    pos = p + oldS.size();
                }
                return Value::str(out);
            }
            if (mname == "potong" || mname == "slice") {
                auto cps = split_utf8_chars(s);
                long long sz = static_cast<long long>(cps.size());
                long long a = args.empty() ? 0 : toIntNum(args[0], line);
                long long b = args.size() >= 2 ? toIntNum(args[1], line) : sz;
                if (a < 0) a = std::max(0LL, sz + a);
                if (b < 0) b = std::max(0LL, sz + b);
                a = std::min(sz, std::max(0LL, a));
                b = std::min(sz, std::max(0LL, b));
                std::string out;
                for (long long i = a; i < b; ++i) out += cps[static_cast<size_t>(i)];
                return Value::str(out);
            }
            if (mname == "contains" || mname == "includes" || mname == "mengandung") {
                if (args.size() != 1 || args[0].t != VT::Str) throw RuntimeError2("contains butuh string", line);
                return Value::boolean(s.find(args[0].s) != std::string::npos);
            }
            if (mname == "startswith" || mname == "diawali") {
                if (args.size() != 1 || args[0].t != VT::Str) throw RuntimeError2("startswith butuh string", line);
                return Value::boolean(s.rfind(args[0].s, 0) == 0);
            }
            if (mname == "endswith" || mname == "diakhiri") {
                if (args.size() != 1 || args[0].t != VT::Str) throw RuntimeError2("endswith butuh string", line);
                const std::string& suf = args[0].s;
                return Value::boolean(s.size() >= suf.size() && s.compare(s.size() - suf.size(), suf.size(), suf) == 0);
            }
            throw RuntimeError2("Method string '" + mname + "' tidak dikenal", line);
        }
        if (obj.t == VT::Map) {
            if (const Value* mv = obj.map->findPtr(mname)) {
                if (mv->t == VT::Func || mv->t == VT::Native || mv->t == VT::Class) {
                    return callValue(*mv, args, line);
                }
            }
            if (mname == "keys") {
                ValueList out;
                out.reserve(obj.map->size());
                for (const auto& kv : *obj.map) out.push_back(Value::str(kv.first));
                return Value::listOf(std::move(out));
            }
            if (mname == "values") {
                ValueList out;
                out.reserve(obj.map->size());
                for (const auto& kv : *obj.map) out.push_back(kv.second);
                return Value::listOf(std::move(out));
            }
            if (mname == "get") {
                if (args.empty()) throw RuntimeError2("map.get butuh kunci", line);
                std::string k = args[0].t == VT::Str ? args[0].s : stringifyFlat(args[0]);
                if (const Value* found = obj.map->findPtr(k)) return *found;
                return args.size() >= 2 ? args[1] : Value::null();
            }
            if (mname == "len" || mname == "length" || mname == "panjang")
                return Value::integer(static_cast<long long>(obj.map->size()));
            if (mname == "contains" || mname == "includes") {
                if (args.empty()) throw RuntimeError2("contains butuh kunci", line);
                std::string k = args[0].t == VT::Str ? args[0].s : stringifyFlat(args[0]);
                return Value::boolean(obj.map->contains(k));
            }
            throw RuntimeError2("Method peta '" + mname + "' tidak dikenal", line);
        }
        throw RuntimeError2("Tipe " + typeName(obj) + " tidak memiliki method '" + mname + "'", line);
    }

    // -----------------------------------------------------------------
    // Expressions
    // -----------------------------------------------------------------
    Value addValues(const Value& l, const Value& r, int line) const {
        if (l.t == VT::Int && r.t == VT::Int) return Value::integer(l.i + r.i);
        if (l.isNumber() && r.isNumber()) return Value::floating(toDouble(l, line) + toDouble(r, line));
        if (l.t == VT::Str || r.t == VT::Str) return Value::str(stringifyFlat(l) + stringifyFlat(r));
        if (l.t == VT::List && r.t == VT::List) {
            ValueList out = *l.list;
            out.insert(out.end(), r.list->begin(), r.list->end());
            return Value::listOf(std::move(out));
        }
        throw RuntimeError2("Operator '+' tidak mendukung tipe " + typeName(l) + " dan " + typeName(r), line);
    }

    Value evalBinaryOp(const std::string& op, const Value& l, const Value& r,
                       int line, int col = 1) const {
        if (op == "&" || op == "|" || op == "^" || op == "<<" || op == ">>" ||
            op == "+%" || op == "-%" || op == "*%") {
            if (l.t != VT::Int || r.t != VT::Int) {
                throw RuntimeError2("Operator '" + op + "' membutuhkan bilangan bulat, mendapat " +
                                    typeName(l) + " dan " + typeName(r), line, col);
            }
            uint64_t a = static_cast<uint64_t>(l.i);
            uint64_t b = static_cast<uint64_t>(r.i);
            if (op == "&") return Value::integer(static_cast<long long>(a & b));
            if (op == "|") return Value::integer(static_cast<long long>(a | b));
            if (op == "^") return Value::integer(static_cast<long long>(a ^ b));
            if (op == "<<") {
                if (r.i < 0 || r.i >= 64) throw RuntimeError2("Jumlah geser bit '<<' harus di antara 0 dan 63", line, col);
                return Value::integer(static_cast<long long>(a << static_cast<unsigned>(r.i)));
            }
            if (op == ">>") {
                if (r.i < 0 || r.i >= 64) throw RuntimeError2("Jumlah geser bit '>>' harus di antara 0 dan 63", line, col);
                return Value::integer(l.i >> static_cast<unsigned>(r.i));
            }
            if (op == "+%") return Value::integer(static_cast<long long>(a + b));
            if (op == "-%") return Value::integer(static_cast<long long>(a - b));
            return Value::integer(static_cast<long long>(a * b));
        }
        if (op == "+") return addValues(l, r, line);
        if (op == "-") {
            if (!l.isNumber() || !r.isNumber()) throw RuntimeError2("Operator '-' membutuhkan angka", line, col);
            if (l.t == VT::Int && r.t == VT::Int) return Value::integer(l.i - r.i);
            return Value::floating(toDouble(l, line) - toDouble(r, line));
        }
        if (op == "*") {
            if (l.t == VT::Int && r.t == VT::Int) return Value::integer(l.i * r.i);
            if (l.isNumber() && r.isNumber()) return Value::floating(toDouble(l, line) * toDouble(r, line));
            if (l.t == VT::Str && r.t == VT::Int) {
                std::string out; long long n = std::max(0LL, r.i);
                for (long long k = 0; k < n; ++k) out += l.s;
                return Value::str(out);
            }
            if (l.t == VT::Int && r.t == VT::Str) return evalBinaryOp("*", r, l, line, col);
            if (l.t == VT::List && r.t == VT::Int) {
                ValueList out; long long n = std::max(0LL, r.i);
                for (long long k = 0; k < n; ++k) out.insert(out.end(), l.list->begin(), l.list->end());
                return Value::listOf(std::move(out));
            }
            if (l.t == VT::Int && r.t == VT::List) return evalBinaryOp("*", r, l, line, col);
            throw RuntimeError2("Operator '*' tidak mendukung tipe " + typeName(l) + " dan " + typeName(r), line, col);
        }
        if (op == "/") {
            if (!l.isNumber() || !r.isNumber()) throw RuntimeError2("Pembagian membutuhkan angka", line, col);
            double rd = toDouble(r, line);
            if (rd == 0.0) throw RuntimeError2("Pembagian dengan nol", line, col);
            return Value::floating(toDouble(l, line) / rd);
        }
        if (op == "%") {
            if (!l.isNumber() || !r.isNumber()) throw RuntimeError2("Modulo membutuhkan angka", line, col);
            if (l.t == VT::Int && r.t == VT::Int) {
                if (r.i == 0) throw RuntimeError2("Modulo dengan nol", line, col);
                long long m = r.i == -1 ? 0 : l.i % r.i;  // LLONG_MIN % -1
                if (m != 0 && ((m < 0) != (r.i < 0))) m += r.i;
                return Value::integer(m);
            }
            double x = toDouble(l, line), y = toDouble(r, line);
            if (y == 0.0) throw RuntimeError2("Modulo dengan nol", line, col);
            double m = std::fmod(x, y);
            if (m != 0.0 && ((m < 0.0) != (y < 0.0))) m += y;
            return Value::floating(m);
        }
        if (op == "**") {
            if (!l.isNumber() || !r.isNumber()) throw RuntimeError2("Pangkat membutuhkan angka", line, col);
            if (l.t == VT::Int && r.t == VT::Int && r.i >= 0) {
                uint64_t out = 1, base = static_cast<uint64_t>(l.i);
                long long exp = r.i;
                while (exp > 0) {
                    if (exp & 1) out *= base;
                    exp >>= 1;
                    if (exp > 0) base *= base;
                }
                return Value::integer(static_cast<long long>(out));
            }
            return Value::floating(std::pow(toDouble(l, line), toDouble(r, line)));
        }
        if (op == "==") return Value::boolean(valuesEqual(l, r));
        if (op == "!=") return Value::boolean(!valuesEqual(l, r));
        if (op == "<") return Value::boolean(compareValues(l, r, line) < 0);
        if (op == "<=") return Value::boolean(compareValues(l, r, line) <= 0);
        if (op == ">") return Value::boolean(compareValues(l, r, line) > 0);
        if (op == ">=") return Value::boolean(compareValues(l, r, line) >= 0);
        if (op == "in") {
            if (r.t == VT::List) {
                for (const auto& e : *r.list) if (valuesEqual(l, e)) return Value::boolean(true);
                return Value::boolean(false);
            }
            if (r.t == VT::Map) {
                std::string k = (l.t == VT::Str) ? l.s : stringifyFlat(l);
                return Value::boolean(r.map->contains(k));
            }
            if (r.t == VT::Str) {
                if (l.t != VT::Str) throw RuntimeError2("Pencarian di dalam string membutuhkan string", line);
                return Value::boolean(r.s.find(l.s) != std::string::npos);
            }
            throw RuntimeError2("Operator 'in' tidak mendukung tipe " + typeName(r), line);
        }
        throw RuntimeError2("Operator tidak dikenal: " + op, line);
    }

    Value evalMatch(const Expr& e, std::shared_ptr<Environment>& env) {
        Value subj = evalExpr(*e.left, env);
        for (const auto& arm : e.matchArms) {
            bool matched = false;
            std::vector<std::string> binds;
            if (arm.isDefault) {
                matched = true;
            } else {
                for (const auto& pat : arm.patterns) {
                    if (pat.kind == MatchPattern::Kind::Wildcard) {
                        matched = true;
                    } else if (pat.kind == MatchPattern::Kind::Bind) {
                        matched = true;
                        binds.push_back(pat.bindName);
                    } else if (pat.kind == MatchPattern::Kind::Literal) {
                        if (valuesEqual(subj, evalExpr(*pat.litExpr, env))) matched = true;
                    } else if (pat.kind == MatchPattern::Kind::Range) {
                        Value lo = evalExpr(*pat.rangeStart, env);
                        Value hi = evalExpr(*pat.rangeEnd, env);
                        if (subj.isNumber() && lo.isNumber() && hi.isNumber()) {
                            if (compareValues(subj, lo, pat.line) >= 0 &&
                                compareValues(subj, hi, pat.line) <= 0) {
                                matched = true;
                            }
                        }
                    }
                    if (matched) {
                        // Kumpulkan bind lainnya pada pola OR bila ada (match semantics)
                        for (const auto& p2 : arm.patterns) {
                            if (p2.kind == MatchPattern::Kind::Bind) binds.push_back(p2.bindName);
                        }
                        break;
                    }
                }
            }
            if (!matched) continue;
            auto armEnv = Environment::makeChild(env);
            for (const auto& bname : binds) armEnv->vars[bname] = subj;
            if (arm.guard && !truthy(evalExpr(*arm.guard, armEnv))) continue;
            if (!arm.bodyIsBlock) return evalExpr(*arm.bodyExpr, armEnv);
            Value last = Value::null();
            for (size_t k = 0; k < arm.bodyStmts.size(); ++k) {
                const auto& st = arm.bodyStmts[k];
                if (k + 1 == arm.bodyStmts.size() && st->kind == StmtKind::ExprStmt) {
                    last = evalExpr(*st->value, armEnv);
                } else {
                    execStmt(*st, armEnv);
                }
            }
            return last;
        }
        return Value::null();
    }

    Value evalExpr(const Expr& e, std::shared_ptr<Environment>& env) {
        switch (e.kind) {
            case ExprKind::NumInt:
                if (e.hasHighBit) {
                    throw NeedsPythonFallback(
                        "literal bulat unsigned > INT64_MAX (memerlukan interpreter Python atau profil inti)");
                }
                return Value::integer(e.i);
            case ExprKind::NumFloat: return Value::floating(e.d);
            case ExprKind::BoolLit: return Value::boolean(e.b);
            case ExprKind::NullLit: return Value::null();
            case ExprKind::StrLit: {
                std::string out;
                for (const auto& p : e.parts) {
                    if (!p.isExpr) out += p.text;
                    else out += stringifyFlat(evalExpr(*p.expr, env));
                }
                return Value::str(out);
            }
            case ExprKind::Var: {
                Environment* owner = findEnv(e.name, env);
                if (!owner) {
                    if (detail::is_python_only_global(e.name)) {
                        throw NeedsPythonFallback("modul/fungsi khusus Python '" + e.name + "'");
                    }
                    throw RuntimeError2("Variabel '" + e.name + "' belum didefinisikan", e.line, e.col);
                }
                return owner->vars[e.name];
            }
            case ExprKind::ListLit: {
                ValueList out;
                for (const auto& item : e.args) {
                    if (item->kind == ExprKind::Spread) {
                        Value sp = evalExpr(*item->left, env);
                        if (sp.t != VT::List) {
                            throw RuntimeError2("Operator '...' pada daftar membutuhkan daftar, mendapat " + typeName(sp), item->line);
                        }
                        out.insert(out.end(), sp.list->begin(), sp.list->end());
                    } else {
                        out.push_back(evalExpr(*item, env));
                    }
                }
                return Value::listOf(std::move(out));
            }
            case ExprKind::MapLit: {
                ValueMap out;
                for (const auto& me : e.mapEntries) {
                    if (me.isSpread) {
                        Value sp = evalExpr(*me.valExpr, env);
                        if (sp.t != VT::Map) throw RuntimeError2("Operator '...' pada peta membutuhkan peta", e.line);
                        for (const auto& kv : *sp.map) out.set(kv.first, kv.second);
                    } else {
                        Value kv = evalExpr(*me.keyExpr, env);
                        std::string k = (kv.t == VT::Str) ? kv.s : stringifyFlat(kv);
                        out.set(k, evalExpr(*me.valExpr, env));
                    }
                }
                return Value::mapOf(std::move(out));
            }
            case ExprKind::Unary: {
                Value v = evalExpr(*e.left, env);
                if (e.name == "tunggu") return fitur::tunggu<Value, RuntimeError2>(v,e.line);
                if (e.name == "~") {
                    if (v.t != VT::Int) throw RuntimeError2("Unary '~' membutuhkan bilangan bulat", e.line);
                    return Value::integer(static_cast<long long>(~static_cast<uint64_t>(v.i)));
                }
                if (e.name == "-") {
                    if (!v.isNumber()) throw RuntimeError2("Operator '-' membutuhkan angka", e.line);
                    return (v.t == VT::Int) ? Value::integer(static_cast<long long>(0ULL - static_cast<uint64_t>(v.i))) : Value::floating(-v.d);
                }
                if (e.name == "+") {
                    if (!v.isNumber()) throw RuntimeError2("Operator '+' membutuhkan angka", e.line);
                    return v;
                }
                return Value::boolean(!truthy(v));
            }
            case ExprKind::Logical: {
                Value l = evalExpr(*e.left, env);
                if (e.name == "??") return l.t == VT::Null ? evalExpr(*e.right, env) : l;
                if (e.name == "&&") return Value::boolean(truthy(l) && truthy(evalExpr(*e.right, env)));
                return Value::boolean(truthy(l) || truthy(evalExpr(*e.right, env)));
            }
            case ExprKind::Ternary:
                return truthy(evalExpr(*e.left, env)) ? evalExpr(*e.right, env) : evalExpr(*e.third, env);
            case ExprKind::Binary: {
                Value l = evalExpr(*e.left, env);
                Value r = evalExpr(*e.right, env);
                return evalBinaryOp(e.name, l, r, e.line, e.col);
            }
            case ExprKind::Call: {
                auto evalArgs = [&](const std::vector<ExprP>& rawArgs) {
                    std::vector<Value> args;
                    args.reserve(rawArgs.size());
                    for (const auto& a : rawArgs) {
                        if (a->kind == ExprKind::Spread) {
                            Value sp = evalExpr(*a->left, env);
                            if (sp.t != VT::List) throw RuntimeError2("Spread argumen ... membutuhkan daftar", a->line, a->col);
                            for (const auto& it : *sp.list) args.push_back(it);
                        } else {
                            args.push_back(evalExpr(*a, env));
                        }
                    }
                    return args;
                };
                if (e.left->kind == ExprKind::Member) {
                    Value obj = evalExpr(*e.left->left, env);
                    auto args = evalArgs(e.args);
                    return evalMethodCall(obj, e.left->name, args, e.line);
                }
                Value callee = evalExpr(*e.left, env);
                auto args = evalArgs(e.args);
                return callValue(callee, args, e.line);
            }
            case ExprKind::Index: {
                Value obj = evalExpr(*e.left, env);
                Value idx = evalExpr(*e.right, env);
                if (obj.t == VT::List) {
                    long long k = toIntNum(idx, e.line);
                    long long sz = static_cast<long long>(obj.list->size());
                    if (k < 0) k += sz;
                    if (k < 0 || k >= sz) throw RuntimeError2("Indeks daftar di luar batas", e.line);
                    return (*obj.list)[static_cast<size_t>(k)];
                }
                if (obj.t == VT::Str) {
                    auto cps = split_utf8_chars(obj.s);
                    long long k = toIntNum(idx, e.line);
                    long long sz = static_cast<long long>(cps.size());
                    if (k < 0) k += sz;
                    if (k < 0 || k >= sz) throw RuntimeError2("Indeks teks di luar batas", e.line);
                    return Value::str(cps[static_cast<size_t>(k)]);
                }
                if (obj.t == VT::Map) {
                    std::string k = (idx.t == VT::Str) ? idx.s : stringifyFlat(idx);
                    if (const Value* found = obj.map->findPtr(k)) return *found;
                    throw RuntimeError2("Kunci peta tidak ditemukan: '" + k + "'", e.line);
                }
                throw RuntimeError2("Tipe " + typeName(obj) + " tidak dapat diindeks", e.line);
            }
            case ExprKind::Member: {
                Value obj = evalExpr(*e.left, env);
                if (obj.t == VT::Map) {
                    if (const Value* found = obj.map->findPtr(e.name)) return *found;
                    throw RuntimeError2("Properti '" + e.name + "' tidak ditemukan", e.line);
                }
                if (obj.t == VT::Instance) {
                    if (Value* fv = obj.inst->findField(e.name)) return *fv;
                    auto res = obj.inst->cls->lookupMethod(e.name, obj.inst->cls);
                    if (res.first) {
                        auto bound = std::make_shared<UserFunction>(*res.first);
                        bound->boundSelf = obj.inst;
                        bound->ownerClass = res.second;
                        return Value::funcOf(bound);
                    }
                    throw RuntimeError2("Properti '" + e.name + "' tidak ditemukan pada kelas '" + obj.inst->cls->name + "'", e.line);
                }
                if (obj.t == VT::Super) {
                    if (!obj.cls) throw RuntimeError2("Kelas ini tidak memiliki induk", e.line, e.col);
                    auto res = obj.cls->lookupMethod(e.name, obj.cls);
                    if (res.first) {
                        auto bound = std::make_shared<UserFunction>(*res.first);
                        bound->boundSelf = obj.inst;
                        bound->ownerClass = res.second;
                        return Value::funcOf(bound);
                    }
                    throw RuntimeError2("Metode induk '" + e.name + "' tidak ditemukan", e.line, e.col);
                }
                if (obj.t == VT::Module) {
                    auto it = obj.mod->env->vars.find(e.name);
                    if (it != obj.mod->env->vars.end()) return it->second;
                    if ((obj.mod->name == "Kripto" && !detail::is_native_kripto_method(e.name)) ||
                        (obj.mod->name == "Waktu" && !detail::is_native_waktu_method(e.name)) ||
                        (obj.mod->name == "Berkas" && detail::is_python_only_berkas_method(e.name))) {
                        throw NeedsPythonFallback("method '" + obj.mod->name + "." + e.name + "' (runtime Python)");
                    }
                    throw RuntimeError2("Anggota '" + e.name + "' tidak ditemukan pada modul '" + obj.mod->name + "'", e.line);
                }
                throw RuntimeError2("Tipe " + typeName(obj) + " tidak memiliki properti '" + e.name + "'", e.line);
            }
            case ExprKind::Assign: return evalAssign(e, env);
            case ExprKind::Update: return evalUpdate(e, env);
            case ExprKind::Lambda: {
                auto uf = std::make_shared<UserFunction>();
                uf->name = e.name.empty() ? "<anonim>" : e.name;
                uf->params = e.params;
                uf->returnType = e.returnType;
                uf->bodyIsBlock = e.bodyIsBlock;
                uf->exprBody = e.lambdaBody;
                uf->bodyStmts = e.lambdaBlock;
                uf->closure = env;
                return Value::funcOf(uf);
            }
            case ExprKind::Match: return evalMatch(e, env);
            default: return Value::null();
        }
    }

    Value evalAssign(const Expr& e, std::shared_ptr<Environment>& env) {
        const std::string& op = e.name;
        const Expr& tgt = *e.left;
        auto computeNew = [&](const Value& curVal) -> Value {
            Value rhs = evalExpr(*e.right, env);
            if (op == "=") return rhs;
            return evalBinaryOp(op.substr(0, op.size() - 1), curVal, rhs, e.line);
        };
        if (tgt.kind == ExprKind::Var) {
            Environment* owner = findEnv(tgt.name, env);
            if (!owner) throw RuntimeError2("Variabel '" + tgt.name + "' belum didefinisikan", e.line);
            if (owner->consts.count(tgt.name))
                throw RuntimeError2("Tidak dapat mengubah konstanta '" + tgt.name + "'", e.line);
            Value nv = computeNew(owner->vars[tgt.name]);
            auto dt = owner->declaredTypes.find(tgt.name);
            if (dt != owner->declaredTypes.end()) checkType(nv, dt->second, env, e.line);
            owner->vars[tgt.name] = nv;
            return nv;
        }
        if (tgt.kind == ExprKind::Index) {
            Value obj = evalExpr(*tgt.left, env);
            Value idx = evalExpr(*tgt.right, env);
            if (obj.t == VT::List) {
                long long k = toIntNum(idx, e.line);
                long long sz = static_cast<long long>(obj.list->size());
                if (k < 0) k += sz;
                if (k < 0 || k >= sz) throw RuntimeError2("Indeks daftar di luar batas", e.line);
                Value nv = computeNew((*obj.list)[static_cast<size_t>(k)]);
                (*obj.list)[static_cast<size_t>(k)] = nv;
                return nv;
            }
            if (obj.t == VT::Map) {
                std::string k = (idx.t == VT::Str) ? idx.s : stringifyFlat(idx);
                Value curVal = Value::null();
                if (const Value* found = obj.map->findPtr(k)) curVal = *found;
                Value nv = computeNew(curVal);
                obj.map->set(k, nv);
                return nv;
            }
            throw RuntimeError2("Target indeks tidak dapat diubah", e.line);
        }
        if (tgt.kind == ExprKind::Member) {
            Value obj = evalExpr(*tgt.left, env);
            if (obj.t == VT::Map) {
                Value curVal = Value::null();
                if (const Value* found = obj.map->findPtr(tgt.name)) curVal = *found;
                Value nv = computeNew(curVal);
                obj.map->set(tgt.name, nv);
                return nv;
            }
            if (obj.t == VT::Instance) {
                Value curVal = Value::null();
                if (Value* fv = obj.inst->findField(tgt.name)) curVal = *fv;
                Value nv = computeNew(curVal);
                obj.inst->setField(tgt.name, nv);
                return nv;
            }
            throw RuntimeError2("Properti hanya dapat diubah pada peta atau instance kelas", e.line);
        }
        throw RuntimeError2("Target penugasan tidak valid", e.line);
    }

    Value evalUpdate(const Expr& e, std::shared_ptr<Environment>& env) {
        long long delta = (e.name == "++") ? 1 : -1;
        auto inc = [&](const Value& v) -> Value {
            if (!v.isNumber()) throw RuntimeError2("Operator '" + e.name + "' membutuhkan angka", e.line);
            return (v.t == VT::Int) ? Value::integer(v.i + delta) : Value::floating(v.d + static_cast<double>(delta));
        };
        const Expr& tgt = *e.left;
        if (tgt.kind == ExprKind::Var) {
            Environment* owner = findEnv(tgt.name, env);
            if (!owner) throw RuntimeError2("Variabel '" + tgt.name + "' belum didefinisikan", e.line);
            if (owner->consts.count(tgt.name)) throw RuntimeError2("Tidak dapat mengubah konstanta '" + tgt.name + "'", e.line);
            Value oldV = owner->vars[tgt.name];
            Value newV = inc(oldV);
            owner->vars[tgt.name] = newV;
            return e.prefix ? newV : oldV;
        }
        if (tgt.kind == ExprKind::Index) {
            Value obj = evalExpr(*tgt.left, env);
            Value idx = evalExpr(*tgt.right, env);
            if (obj.t == VT::List) {
                long long k = toIntNum(idx, e.line);
                long long sz = static_cast<long long>(obj.list->size());
                if (k < 0) k += sz;
                if (k < 0 || k >= sz) throw RuntimeError2("Indeks daftar di luar batas", e.line);
                Value oldV = (*obj.list)[static_cast<size_t>(k)];
                Value newV = inc(oldV);
                (*obj.list)[static_cast<size_t>(k)] = newV;
                return e.prefix ? newV : oldV;
            }
            throw RuntimeError2("Target '++'/'--' tidak valid", e.line);
        }
        if (tgt.kind == ExprKind::Member) {
            Value obj = evalExpr(*tgt.left, env);
            if (obj.t == VT::Instance) {
                Value* fv = obj.inst->findField(tgt.name);
                if (!fv) throw RuntimeError2("Properti '" + tgt.name + "' tidak ditemukan", e.line);
                Value oldV = *fv;
                Value newV = inc(oldV);
                *fv = newV;
                return e.prefix ? newV : oldV;
            }
            if (obj.t == VT::Map) {
                if (Value* found = obj.map->findPtr(tgt.name)) {
                    Value oldV = *found;
                    Value newV = inc(oldV);
                    *found = newV;
                    return e.prefix ? newV : oldV;
                }
                throw RuntimeError2("Properti '" + tgt.name + "' tidak ditemukan", e.line);
            }
        }
        throw RuntimeError2("Target '++'/'--' tidak valid", e.line);
    }

    // -----------------------------------------------------------------
    // Builtins & Stdlib Modules
    // -----------------------------------------------------------------
    void installBuiltins() {
        auto addFn = [&](std::initializer_list<const char*> names, NativeFn fn) {
            for (const char* n : names) globalEnv->vars[n] = Value::nativeFn(n, fn);
        };

        globalEnv->vars["PI"] = Value::floating(3.14159265358979323846);
        globalEnv->consts["PI"] = true;
        globalEnv->vars["E"] = Value::floating(2.71828182845904523536);
        globalEnv->consts["E"] = true;

        addFn({"cetak", "print", "tampilkan", "tulis", "ucapkan", "bilang"},
              [](std::vector<Value>& args, int) -> Value {
                  for (size_t i = 0; i < args.size(); ++i) {
                      if (i) std::cout << ' ';
                      std::cout << activeVM()->stringifyFlat(args[i]);
                  }
                  std::cout << '\n';
                  return Value::null();
              });
        addFn({"masukan", "input", "tanya"}, [](std::vector<Value>& args, int) -> Value {
            if (!args.empty()) {
                std::cout << activeVM()->stringifyFlat(args[0]) << std::flush;
            }
            std::string line;
            if (!std::getline(std::cin, line)) return Value::str("");
            if (!line.empty() && line.back() == '\r') line.pop_back();
            return Value::str(line);
        });
        addFn({"panjang", "len"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeError2("panjang() butuh 1 argumen", ln);
            const auto& v = args[0];
            if (v.t == VT::Str) return Value::integer(static_cast<long long>(split_utf8_chars(v.s).size()));
            if (v.t == VT::List) return Value::integer(static_cast<long long>(v.list->size()));
            if (v.t == VT::Map) return Value::integer(static_cast<long long>(v.map->size()));
            throw RuntimeError2("panjang() tidak mendukung tipe " + typeName(v), ln);
        });
        addFn({"tipe", "type", "tip"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeError2("tipe() butuh 1 argumen", ln);
            return Value::str(typeName(args[0]));
        });
        addFn({"teks", "str"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeError2("teks() butuh 1 argumen", ln);
            return Value::str(activeVM()->stringifyFlat(args[0]));
        });
        addFn({"int", "bulat"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeError2("int() butuh 1 argumen", ln);
            const auto& v = args[0];
            if (v.t == VT::Int) return v;
            if (v.t == VT::Float) return Value::integer(static_cast<long long>(v.d));
            if (v.t == VT::Str) {
                std::string raw = trim_str(v.s);
                std::string cleaned;
                for (char c : raw) if (c != '_') cleaned += c;
                if (cleaned.empty()) throw RuntimeError2("Tidak dapat mengubah string '" + v.s + "' menjadi int", ln);
                try {
                    size_t pos = 0;
                    if (cleaned.find('.') == std::string::npos &&
                        cleaned.find('e') == std::string::npos &&
                        cleaned.find('E') == std::string::npos) {
                        long long iv = std::stoll(cleaned, &pos);
                        if (pos == cleaned.size()) return Value::integer(iv);
                    }
                    pos = 0;
                    double dv = std::stod(cleaned, &pos);
                    if (pos == cleaned.size() && std::isfinite(dv)) {
                        return Value::integer(static_cast<long long>(dv));
                    }
                } catch (...) {}
                throw RuntimeError2("Tidak dapat mengubah string '" + v.s + "' menjadi int", ln);
            }
            throw RuntimeError2("int tidak dapat mengubah " + typeName(v), ln);
        });
        addFn({"float"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeError2("float() butuh 1 argumen", ln);
            const auto& v = args[0];
            if (v.t == VT::Float) return v;
            if (v.t == VT::Int) return Value::floating(static_cast<double>(v.i));
            if (v.t == VT::Str) {
                std::string raw = trim_str(v.s);
                std::string cleaned;
                for (char c : raw) if (c != '_') cleaned += c;
                if (cleaned.empty()) throw RuntimeError2("Tidak dapat mengubah string '" + v.s + "' menjadi float", ln);
                try {
                    size_t pos = 0;
                    double dv = std::stod(cleaned, &pos);
                    if (pos == cleaned.size()) return Value::floating(dv);
                } catch (...) {}
                throw RuntimeError2("Tidak dapat mengubah string '" + v.s + "' menjadi float", ln);
            }
            throw RuntimeError2("float tidak dapat mengubah " + typeName(v), ln);
        });
        addFn({"bool"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeError2("bool() butuh 1 argumen", ln);
            return Value::boolean(truthy(args[0]));
        });
        addFn({"range", "rentang"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.empty() || args.size() > 3) throw RuntimeError2("range() butuh 1..3 argumen", ln);
            long long start = 0, stop = 0, step = 1;
            if (args.size() == 1) stop = toIntNum(args[0], ln);
            else if (args.size() == 2) { start = toIntNum(args[0], ln); stop = toIntNum(args[1], ln); }
            else { start = toIntNum(args[0], ln); stop = toIntNum(args[1], ln); step = toIntNum(args[2], ln); }
            if (step == 0) throw RuntimeError2("Langkah range tidak boleh 0", ln);
            ValueList out;
            for (long long k = start; (step > 0 ? k < stop : k > stop); k += step)
                out.push_back(Value::integer(k));
            return Value::listOf(std::move(out));
        });
        addFn({"abs"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1 || !args[0].isNumber()) throw RuntimeError2("abs() butuh angka", ln);
            return args[0].t == VT::Int ? Value::integer(args[0].i < 0 ? -args[0].i : args[0].i)
                                        : Value::floating(std::fabs(args[0].d));
        });
        addFn({"min", "minimum"}, [](std::vector<Value>& args, int ln) -> Value {
            ValueList items;
            if (args.size() == 1 && args[0].t == VT::List) items = *args[0].list;
            else items = args;
            if (items.empty()) throw RuntimeError2("min() membutuhkan minimal 1 elemen", ln);
            Value best = items[0];
            for (size_t i = 1; i < items.size(); ++i)
                if (compareValues(items[i], best, ln) < 0) best = items[i];
            return best;
        });
        addFn({"max", "maksimum"}, [](std::vector<Value>& args, int ln) -> Value {
            ValueList items;
            if (args.size() == 1 && args[0].t == VT::List) items = *args[0].list;
            else items = args;
            if (items.empty()) throw RuntimeError2("max() membutuhkan minimal 1 elemen", ln);
            Value best = items[0];
            for (size_t i = 1; i < items.size(); ++i)
                if (compareValues(items[i], best, ln) > 0) best = items[i];
            return best;
        });
        addFn({"sqrt", "akar"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeError2("akar() butuh 1 angka", ln);
            double d = toDouble(args[0], ln);
            if (d < 0) throw RuntimeError2("akar() tidak menerima angka negatif", ln);
            return Value::floating(std::sqrt(d));
        });
        addFn({"floor"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeError2("floor() butuh 1 angka", ln);
            return Value::integer(static_cast<long long>(std::floor(toDouble(args[0], ln))));
        });
        addFn({"ceil"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeError2("ceil() butuh 1 angka", ln);
            return Value::integer(static_cast<long long>(std::ceil(toDouble(args[0], ln))));
        });
        addFn({"round", "bulatkan"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.empty() || args.size() > 2) throw RuntimeError2("round() butuh 1 atau 2 argumen", ln);
            double d = toDouble(args[0], ln);
            if (args.size() == 1) return Value::integer(static_cast<long long>(std::llround(d)));
            long long digits = toIntNum(args[1], ln);
            double f = std::pow(10.0, static_cast<double>(digits));
            return Value::floating(std::round(d * f) / f);
        });
        addFn({"pow", "pangkat"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 2) throw RuntimeError2("pangkat() butuh 2 angka", ln);
            return activeVM()->evalBinaryOp("**", args[0], args[1], ln);
        });
        addFn({"push"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() < 2 || args[0].t != VT::List) throw RuntimeError2("push() butuh daftar + nilai", ln);
            for (size_t i = 1; i < args.size(); ++i) args[0].list->push_back(args[i]);
            return args[0];
        });
        addFn({"pop"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.empty() || args[0].t != VT::List) throw RuntimeError2("pop() butuh daftar", ln);
            std::vector<Value> sub(args.begin() + 1, args.end());
            return activeVM()->evalMethodCall(args[0], "pop", sub, ln);
        });
        addFn({"keys"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1 || args[0].t != VT::Map) throw RuntimeError2("keys() butuh peta", ln);
            std::vector<Value> empty;
            return activeVM()->evalMethodCall(args[0], "keys", empty, ln);
        });
        addFn({"values"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1 || args[0].t != VT::Map) throw RuntimeError2("values() butuh peta", ln);
            std::vector<Value> empty;
            return activeVM()->evalMethodCall(args[0], "values", empty, ln);
        });
        addFn({"contains"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 2) throw RuntimeError2("contains() butuh 2 argumen", ln);
            return activeVM()->evalBinaryOp("in", args[1], args[0], ln);
        });
        addFn({"upper"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1 || args[0].t != VT::Str) throw RuntimeError2("upper() butuh teks", ln);
            std::vector<Value> empty;
            return activeVM()->evalMethodCall(args[0], "upper", empty, ln);
        });
        addFn({"lower"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1 || args[0].t != VT::Str) throw RuntimeError2("lower() butuh teks", ln);
            std::vector<Value> empty;
            return activeVM()->evalMethodCall(args[0], "lower", empty, ln);
        });
        addFn({"trim"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1 || args[0].t != VT::Str) throw RuntimeError2("trim() butuh teks", ln);
            std::vector<Value> empty;
            return activeVM()->evalMethodCall(args[0], "trim", empty, ln);
        });
        addFn({"split"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.empty() || args[0].t != VT::Str) throw RuntimeError2("split() butuh teks", ln);
            std::vector<Value> sub(args.begin() + 1, args.end());
            return activeVM()->evalMethodCall(args[0], "split", sub, ln);
        });
        addFn({"join"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.empty() || args[0].t != VT::List) throw RuntimeError2("join() butuh daftar", ln);
            std::vector<Value> sub(args.begin() + 1, args.end());
            if (sub.empty()) sub.push_back(Value::str(""));
            return activeVM()->evalMethodCall(args[0], "join", sub, ln);
        });
        addFn({"randint", "acakInt"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 2) throw RuntimeError2("acakInt() butuh 2 angka bulat", ln);
            long long a = toIntNum(args[0], ln), b = toIntNum(args[1], ln);
            if (a > b) throw RuntimeError2("Batas acakInt terbalik", ln);
            std::uniform_int_distribution<long long> dist(a, b);
            return Value::integer(dist(activeVM()->rng_));
        });
        addFn({"random", "acak"}, [](std::vector<Value>&, int) -> Value {
            std::uniform_real_distribution<double> dist(0.0, 1.0);
            return Value::floating(dist(activeVM()->rng_));
        });
        addFn({"assert"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.empty()) throw RuntimeError2("assert() butuh kondisi", ln);
            if (!truthy(args[0])) {
                std::string msg = args.size() > 1 ? activeVM()->stringifyFlat(args[1]) : "Asersi gagal";
                throw RuntimeError2(msg, ln);
            }
            return Value::boolean(true);
        });
        addFn({"adalah", "isinstance"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 2) throw RuntimeError2("adalah() butuh 2 argumen (objek, kelas)", ln);
            if (args[1].t != VT::Class) throw RuntimeError2("Argumen kedua adalah() harus berupa kelas", ln);
            if (args[0].t != VT::Instance) return Value::boolean(false);
            return Value::boolean(args[0].inst->cls->isSubclassOf(args[1].cls.get()));
        });
        addFn({"peta", "map"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 2 || args[0].t != VT::List) throw RuntimeError2("peta() butuh daftar dan fungsi", ln);
            std::vector<Value> sub{args[1]};
            return activeVM()->evalMethodCall(args[0], "peta", sub, ln);
        });
        addFn({"saring", "filter"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 2 || args[0].t != VT::List) throw RuntimeError2("saring() butuh daftar dan fungsi", ln);
            std::vector<Value> sub{args[1]};
            return activeVM()->evalMethodCall(args[0], "saring", sub, ln);
        });
        addFn({"lipat", "reduce"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() < 2 || args[0].t != VT::List) throw RuntimeError2("lipat() butuh daftar dan fungsi", ln);
            std::vector<Value> sub(args.begin() + 1, args.end());
            return activeVM()->evalMethodCall(args[0], "lipat", sub, ln);
        });
        addFn({"intiCPU", "cpuCount"}, [](std::vector<Value>&, int) -> Value {
            unsigned int n = std::thread::hardware_concurrency();
            return Value::integer(n > 0 ? static_cast<long long>(n) : 1);
        });
        addFn({"memoriMB", "memoryMB"}, [](std::vector<Value>&, int) -> Value {
            return Value::floating(peak_memory_mb());
        });
        addFn({"kumpulMemori", "gc"}, [](std::vector<Value>&, int) -> Value {
            return Value::integer(0);
        });
        addFn({"cekTabrakan", "tabrakan"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 2 || args[0].t != VT::Map || args[1].t != VT::Map)
                throw RuntimeError2("cekTabrakan() butuh 2 peta objek", ln);
            auto getF = [&](const Value& m, const char* k, double def) {
                if (const Value* found = m.map->findPtr(k); found && found->isNumber()) return toDouble(*found, ln);
                return def;
            };
            double ax = getF(args[0], "x", 0), ay = getF(args[0], "y", 0);
            double aw = getF(args[0], "w", 0), ah = getF(args[0], "h", 0), ar = getF(args[0], "r", -1);
            double bx = getF(args[1], "x", 0), by = getF(args[1], "y", 0);
            double bw = getF(args[1], "w", 0), bh = getF(args[1], "h", 0), br = getF(args[1], "r", -1);
            if (ar >= 0 && br >= 0) {
                double dx = ax - bx, dy = ay - by;
                return Value::boolean(dx * dx + dy * dy <= (ar + br) * (ar + br));
            }
            return Value::boolean(ax < bx + bw && ax + aw > bx && ay < by + bh && ay + ah > by);
        });

        // Modul Berkas / File
        auto berkasEnv = std::make_shared<Environment>();
        auto addM = [](const std::shared_ptr<Environment>& menv, std::initializer_list<const char*> names, NativeFn fn) {
            for (const char* n : names) menv->vars[n] = Value::nativeFn(n, fn);
        };
        {
            auto m = std::make_shared<Environment>();
            addM(m, {"teksAman"}, fitur::panggil<0, Value, RuntimeError2>);
            addM(m, {"elemen","tag"}, fitur::web<0,Value,RuntimeError2>);
            addM(m, {"tautan"}, fitur::web<1,Value,RuntimeError2>);
            addM(m, {"gambar"}, fitur::web<2,Value,RuntimeError2>);
            addM(m, {"dokumen"}, fitur::panggil<1, Value, RuntimeError2>);
            addM(m, {"gaya"}, fitur::panggil<7, Value, RuntimeError2>);
            addM(m, {"skrip"}, fitur::panggil<8, Value, RuntimeError2>);
            globalEnv->vars["Tampilan"] = Value::moduleOf(std::make_shared<ModuleObj>(ModuleObj{"Tampilan", "", m, nullptr}));
        }
        {
            auto m = std::make_shared<Environment>();
            addM(m, {"klasifikasi"}, fitur::panggil<2, Value, RuntimeError2>);
            addM(m, {"tanyaAI","tanya","askAI"}, [](std::vector<Value>& a,int ln) {
                return akal::panggil<0,Value,RuntimeError2>(a,ln,
                    [](const std::string& s){return json_parse(s);},
                    [](const Value& v){return json_stringify(v);});
            });
            addM(m, {"validasi","validate"}, [](std::vector<Value>& a,int ln) {
                return akal::panggil<1,Value,RuntimeError2>(a,ln,
                    [](const std::string& s){return json_parse(s);},
                    [](const Value& v){return json_stringify(v);});
            });
            addM(m, {"status"}, [](std::vector<Value>& a,int ln) {
                return akal::panggil<2,Value,RuntimeError2>(a,ln,
                    [](const std::string& s){return json_parse(s);},
                    [](const Value& v){return json_stringify(v);});
            });
            addM(m, {"ringkas","summarize"}, [](std::vector<Value>& a,int ln) {
                return akal::panggil<3,Value,RuntimeError2>(a,ln,
                    [](const std::string& s){return json_parse(s);},
                    [](const Value& v){return json_stringify(v);});
            });
            globalEnv->vars["Akal"] = Value::moduleOf(std::make_shared<ModuleObj>(ModuleObj{"Akal", "", m, nullptr}));
        }
        {
            auto m = std::make_shared<Environment>();
            addM(m, {"pesan"}, fitur::panggil<3, Value, RuntimeError2>);
            addM(m, {"buat","baru","create","window"}, ui::buat<Value,RuntimeError2>);
            globalEnv->vars["Jendela"] = Value::moduleOf(std::make_shared<ModuleObj>(ModuleObj{"Jendela", "", m, nullptr}));
        }
        {
            auto m = std::make_shared<Environment>();
            addM(m, {"tampilkan"}, fitur::panggil<6, Value, RuntimeError2>);
            addM(m, {"simulasikan"}, fitur::panggil<9, Value, RuntimeError2>);
            globalEnv->vars["Dunia3D"] = Value::moduleOf(std::make_shared<ModuleObj>(ModuleObj{"Dunia3D", "", m, nullptr}));
        }
        addM(berkasEnv, {"bacaTeksAsinkron"}, fitur::panggil<5, Value, RuntimeError2>);
        auto layanan = std::make_shared<Environment>();
        addM(layanan, {"sajikan"}, jaringan::sajikan<Value, RuntimeError2>);
        globalEnv->vars["Layanan"] = Value::moduleOf(std::make_shared<ModuleObj>(
            ModuleObj{"Layanan", "", layanan, nullptr}));
        auto inti = std::make_shared<Environment>();
        addM(inti, {"tombol", "bersihkan", "henti", "perintah"}, [](std::vector<Value>&, int ln) -> Value {
            throw RuntimeError2("Inti khusus target BIOS. Gunakan mohede inti sumber.mhd -o demo.img", ln);
        });
        globalEnv->vars["Inti"] = Value::moduleOf(std::make_shared<ModuleObj>(
            ModuleObj{"Inti", "", inti, nullptr}));
        auto db = std::make_shared<Environment>();
        addM(db, {"simpan"}, lumbung::native<0, Value, RuntimeError2>);
        addM(db, {"baca"}, lumbung::native<1, Value, RuntimeError2>);
        addM(db, {"ada"}, lumbung::native<2, Value, RuntimeError2>);
        addM(db, {"hapus"}, lumbung::native<3, Value, RuntimeError2>);
        addM(db, {"jumlah"}, lumbung::native<4, Value, RuntimeError2>);
        addM(db, {"transaksi"}, lumbung::native<5, Value, RuntimeError2>);
        addM(db, {"awalan"}, lumbung::native<6, Value, RuntimeError2>);
        globalEnv->vars["Lumbung"] = Value::moduleOf(std::make_shared<ModuleObj>(
            ModuleObj{"Lumbung", "", db, nullptr}));
        addM(berkasEnv, {"bacaTeks", "readText", "baca"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeError2("Berkas.bacaTeks() butuh path", ln);
            return Value::str(read_text_file(u8path_mohede(activeVM()->stringifyFlat(args[0]))));
        });
        addM(berkasEnv, {"tulisTeks", "writeText", "tulis"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 2) throw RuntimeError2("Berkas.tulisTeks() butuh path dan isi", ln);
            fs::path p = u8path_mohede(activeVM()->stringifyFlat(args[0]));
            if (p.has_parent_path()) fs::create_directories(p.parent_path());
            std::ofstream f(p, std::ios::binary);
            if (!f) throw RuntimeError2("Gagal menulis berkas: " + path_to_u8(p), ln);
            f << activeVM()->stringifyFlat(args[1]);
            return Value::boolean(true);
        });
        addM(berkasEnv, {"tambahTeks", "appendText"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 2) throw RuntimeError2("Berkas.tambahTeks() butuh path dan isi", ln);
            fs::path p = u8path_mohede(activeVM()->stringifyFlat(args[0]));
            std::error_code ec;
            if (p.has_parent_path()) fs::create_directories(p.parent_path(), ec);
            std::ofstream f(p, std::ios::binary | std::ios::app);
            if (!f) throw RuntimeError2("Gagal membuka berkas: " + path_to_u8(p), ln);
            f << activeVM()->stringifyFlat(args[1]);
            return Value::boolean(true);
        });
        addM(berkasEnv, {"bacaJSON", "bacaJson", "readJSON"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeError2("Berkas.bacaJSON() butuh path", ln);
            return json_parse(read_text_file(u8path_mohede(activeVM()->stringifyFlat(args[0]))));
        });
        addM(berkasEnv, {"tulisJSON", "tulisJson", "writeJSON"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 2) throw RuntimeError2("Berkas.tulisJSON() butuh path dan data", ln);
            fs::path p = u8path_mohede(activeVM()->stringifyFlat(args[0]));
            if (p.has_parent_path()) fs::create_directories(p.parent_path());
            std::ofstream f(p, std::ios::binary);
            if (!f) throw RuntimeError2("Gagal menulis berkas JSON: " + path_to_u8(p), ln);
            f << json_stringify(args[1], 2);
            return Value::boolean(true);
        });
        addM(berkasEnv, {"ada", "exists"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeError2("Berkas.ada() butuh path", ln);
            std::error_code ec;
            return Value::boolean(fs::exists(u8path_mohede(activeVM()->stringifyFlat(args[0])), ec));
        });
        addM(berkasEnv, {"hapus", "remove", "delete"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeError2("Berkas.hapus() butuh path", ln);
            fs::path p = u8path_mohede(activeVM()->stringifyFlat(args[0]));
            std::error_code ec;
            if (!fs::exists(p, ec)) throw RuntimeError2("File tidak ditemukan: '" + path_to_u8(p) + "'", ln);
            if (!fs::remove(p, ec) || ec) throw RuntimeError2("Gagal menghapus '" + path_to_u8(p) + "'", ln);
            return Value::boolean(true);
        });
        addM(berkasEnv, {"daftarFile", "listFiles", "daftar"}, [](std::vector<Value>& args, int ln) -> Value {
            fs::path dir = args.empty() ? fs::current_path() : u8path_mohede(activeVM()->stringifyFlat(args[0]));
            std::error_code ec;
            if (!fs::is_directory(dir, ec)) throw RuntimeError2("Direktori tidak ditemukan: " + path_to_u8(dir), ln);
            std::vector<std::string> names;
            for (const auto& entry : fs::directory_iterator(dir, ec)) names.push_back(path_to_u8(entry.path().filename()));
            std::sort(names.begin(), names.end());
            ValueList out;
            for (const auto& nm : names) out.push_back(Value::str(nm));
            return Value::listOf(std::move(out));
        });
        addM(berkasEnv, {"gabungPath", "joinPath"}, [](std::vector<Value>& args, int) -> Value {
            fs::path p;
            for (const auto& a : args) p /= u8path_mohede(activeVM()->stringifyFlat(a));
            return Value::str(path_to_u8(p));
        });
        addM(berkasEnv, {"env", "ambilEnv", "getEnv"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.empty()) throw RuntimeError2("Berkas.env() butuh nama variabel", ln);
            const char* v = std::getenv(activeVM()->stringifyFlat(args[0]).c_str());
            if (v) return Value::str(v);
            return args.size() >= 2 ? Value::str(activeVM()->stringifyFlat(args[1])) : Value::str("");
        });
        addM(berkasEnv, {"direktoriKerja", "currentDir"}, [](std::vector<Value>&, int) -> Value {
            return Value::str(path_to_u8(fs::current_path()));
        });
        auto berkasMod = std::make_shared<ModuleObj>(ModuleObj{"Berkas", "", berkasEnv, nullptr});
        globalEnv->vars["Berkas"] = Value::moduleOf(berkasMod);
        globalEnv->vars["File"] = Value::moduleOf(berkasMod);

        // Modul Waktu / Time
        auto waktuEnv = std::make_shared<Environment>();
        addM(waktuEnv, {"tidurAsinkron"}, fitur::panggil<4, Value, RuntimeError2>);
        addM(waktuEnv, {"sekarang", "now"}, [](std::vector<Value>&, int) -> Value {
            auto dur = std::chrono::system_clock::now().time_since_epoch();
            return Value::floating(std::chrono::duration<double>(dur).count());
        });
        addM(waktuEnv, {"ms"}, [](std::vector<Value>&, int) -> Value {
            auto dur = std::chrono::steady_clock::now().time_since_epoch();
            return Value::floating(std::chrono::duration<double, std::milli>(dur).count());
        });
        addM(waktuEnv, {"tidur", "sleep"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeError2("Waktu.tidur() butuh durasi detik", ln);
            double sec = toDouble(args[0], ln);
            if (sec > 0) std::this_thread::sleep_for(std::chrono::duration<double>(sec));
            return Value::null();
        });
        addM(waktuEnv, {"ukur", "measure"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeError2("Waktu.ukur() butuh 1 fungsi", ln);
            auto t0 = std::chrono::steady_clock::now();
            std::vector<Value> empty;
            Value res = activeVM()->callValue(args[0], empty, ln);
            auto t1 = std::chrono::steady_clock::now();
            double ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
            ValueMap m{{"hasil", res}, {"ms", Value::floating(ms)}, {"detik", Value::floating(ms / 1000.0)}};
            return Value::mapOf(std::move(m));
        });
        auto waktuMod = std::make_shared<ModuleObj>(ModuleObj{"Waktu", "", waktuEnv, nullptr});
        globalEnv->vars["Waktu"] = Value::moduleOf(waktuMod);
        globalEnv->vars["Time"] = Value::moduleOf(waktuMod);

        // Modul JSON
        auto jsonEnv = std::make_shared<Environment>();
        addM(jsonEnv, {"urai", "parse"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1 || args[0].t != VT::Str) throw RuntimeError2("JSON.urai() butuh string", ln);
            return json_parse(args[0].s);
        });
        addM(jsonEnv, {"teks", "stringify"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.empty() || args.size() > 2) throw RuntimeError2("JSON.teks() butuh 1 atau 2 argumen", ln);
            int ind = (args.size() == 2 && truthy(args[1])) ? 2 : 0;
            return Value::str(json_stringify(args[0], ind));
        });
        auto jsonMod = std::make_shared<ModuleObj>(ModuleObj{"JSON", "", jsonEnv, nullptr});
        globalEnv->vars["JSON"] = Value::moduleOf(jsonMod);

        // Modul Kripto / Crypto
        auto kriptoEnv = std::make_shared<Environment>();
        addM(kriptoEnv, {"sha256"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeError2("Kripto.sha256() butuh 1 argumen", ln);
            return Value::str(sha256_hex(activeVM()->stringifyFlat(args[0])));
        });
        addM(kriptoEnv, {"base64Enkode", "base64Encode"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeError2("Kripto.base64Enkode() butuh 1 argumen", ln);
            return Value::str(base64_encode(activeVM()->stringifyFlat(args[0])));
        });
        addM(kriptoEnv, {"base64Dekode", "base64Decode"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeError2("Kripto.base64Dekode() butuh 1 argumen", ln);
            return Value::str(base64_decode(activeVM()->stringifyFlat(args[0])));
        });
        auto kriptoMod = std::make_shared<ModuleObj>(ModuleObj{"Kripto", "", kriptoEnv, nullptr});
        globalEnv->vars["Kripto"] = Value::moduleOf(kriptoMod);
        globalEnv->vars["Crypto"] = Value::moduleOf(kriptoMod);
    }
};

} // namespace mohede
