#pragma once
// =====================================================================
// mohede_build.hpp — Transpiler AST -> C++23 Mandiri (`mohede build`)
// Menghasilkan binary `.exe` native bebas Python & bebas DLL eksternal
// (`g++ -O3 -std=c++23 -static -pthread -lpsapi`) dengan paritas penuh
// v2.6.0: Gaya Kertas, fast `long long` ForRange, cocokkan, OOP
// kelas/warisi/ini/induk/adalah, syarat/jamin, multi-file impor,
// runtime type check, Berkas, Waktu, JSON (RFC 8259), & Kripto.sha256.
// =====================================================================

#include <algorithm>
#include <atomic>
#include <cctype>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#else
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#endif

#include "mohede_ast.hpp"
#include "mohede_lexer.hpp"
#include "mohede_parser.hpp"
#include "mohede_vm.hpp"
#include "mohede_skalar.hpp"

namespace mohede {

// ---------------------------------------------------------------------
// Subprocess Runner Aman (Zero Shell Injection, UTF-8 Windows & POSIX)
// ---------------------------------------------------------------------
namespace proc_detail {

#ifdef _WIN32
inline std::wstring utf8_to_wide(const std::string& s) {
    if (s.empty()) return L"";
    int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), nullptr, 0);
    std::wstring w(static_cast<size_t>(n), L'\0');
    MultiByteToWideChar(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), w.data(), n);
    return w;
}

inline std::wstring quote_win_arg(const std::wstring& arg) {
    bool needQuote = arg.empty();
    for (wchar_t c : arg) {
        if (c == L' ' || c == L'\t' || c == L'\n' || c == L'\v' || c == L'"') {
            needQuote = true;
            break;
        }
    }
    if (!needQuote) return arg;
    std::wstring out = L"\"";
    size_t bs = 0;
    for (wchar_t c : arg) {
        if (c == L'\\') {
            ++bs;
        } else if (c == L'"') {
            out.append(bs * 2 + 1, L'\\');
            out += L'"';
            bs = 0;
        } else {
            out.append(bs, L'\\');
            out += c;
            bs = 0;
        }
    }
    out.append(bs * 2, L'\\');
    out += L'"';
    return out;
}
#endif

inline int run_subprocess(const std::vector<std::string>& args) {
    if (args.empty()) return 1;
#ifdef _WIN32
    std::wstring cmdLine;
    for (size_t i = 0; i < args.size(); ++i) {
        if (i) cmdLine += L' ';
        cmdLine += quote_win_arg(utf8_to_wide(args[i]));
    }
    STARTUPINFOW si{};
    si.cb = sizeof(si);
    PROCESS_INFORMATION pi{};
    std::vector<wchar_t> buf(cmdLine.begin(), cmdLine.end());
    buf.push_back(L'\0');
    BOOL ok = CreateProcessW(
        nullptr, buf.data(), nullptr, nullptr, TRUE, 0, nullptr, nullptr, &si, &pi);
    if (!ok) return -1;
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD exitCode = 1;
    GetExitCodeProcess(pi.hProcess, &exitCode);
    CloseHandle(pi.hProcess);
    CloseHandle(pi.hThread);
    return static_cast<int>(exitCode);
#else
    pid_t pid = fork();
    if (pid < 0) return -1;
    if (pid == 0) {
        std::vector<char*> argv;
        argv.reserve(args.size() + 1);
        for (const auto& a : args) argv.push_back(const_cast<char*>(a.c_str()));
        argv.push_back(nullptr);
        execvp(argv[0], argv.data());
        _exit(127);
    }
    int status = 0;
    if (waitpid(pid, &status, 0) < 0) return -1;
    if (WIFEXITED(status)) return WEXITSTATUS(status);
    return 1;
#endif
}

inline unsigned long current_pid() {
#ifdef _WIN32
    return static_cast<unsigned long>(GetCurrentProcessId());
#else
    return static_cast<unsigned long>(getpid());
#endif
}

} // namespace proc_detail

namespace build_detail {

inline std::string cpp_str_lit(const std::string& s) {
    std::string out = "\"";
    for (unsigned char c : s) {
        switch (c) {
            case '\\': out += "\\\\"; break;
            case '"':  out += "\\\""; break;
            case '\n': out += "\\n"; break;
            case '\r': out += "\\r"; break;
            case '\t': out += "\\t"; break;
            case '\0': out += "\\000"; break;
            default:
                if (c < 0x20 || c >= 0x7F) {
                    char buf[8];
                    std::snprintf(buf, sizeof(buf), "\\%03o", c);
                    out += buf;
                } else {
                    out += static_cast<char>(c);
                }
        }
    }
    out += "\"";
    return out;
}

inline std::string cpp_double_lit(double d) {
    std::ostringstream ss;
    ss << std::setprecision(17) << d;
    std::string s = ss.str();
    if (s.find('.') == std::string::npos && s.find('e') == std::string::npos &&
        s.find('E') == std::string::npos) {
        s += ".0";
    }
    return s;
}

inline bool is_builtin_type_name(const std::string& raw) {
    std::string lo = raw;
    for (char& c : lo) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    static const std::unordered_set<std::string> kBuiltins = {
        "any", "semua", "bulat", "int", "integer", "pecahan", "float",
        "angka", "number", "teks", "string", "str", "logika", "bool", "boolean",
        "daftar", "list", "array", "objek", "map", "dict", "kosong", "null", "nil",
        "tugas", "fn", "fungsi", "function"
    };
    return kBuiltins.count(lo) > 0;
}

// ---------------------------------------------------------------------
// Embedded Self-Contained C++23 Runtime Header untuk binary hasil `build`
// ---------------------------------------------------------------------
inline const char* emitted_runtime_header() {
    return R"MHD_RT_EOF(// Dihasilkan oleh Mohede v2.6.0 Native Standalone Compiler (C++23)
#include <algorithm>
#include <cctype>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iomanip>
#include <iostream>
#include <memory>
#include <random>
#include <sstream>
#include <stdexcept>
#include <string>
#include <thread>
#include <unordered_map>
#include <utility>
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

namespace mhd_rt {

namespace fs = std::filesystem;

struct RuntimeErr : std::runtime_error {
    int line;
    int col;
    std::string message;
    RuntimeErr(const std::string& msg, int ln = 1, int cl = 1)
        : std::runtime_error(msg), line(ln), col(cl), message(msg) {}
};

struct DepthGuard {
    static constexpr int MAX_DEPTH = 1024;
    static inline thread_local int depth = 0;
    explicit DepthGuard(int line = 1) {
        if (++depth > MAX_DEPTH) {
            --depth;
            throw RuntimeErr("Kedalaman rekursi maksimum terlampaui (batas 1024)", line);
        }
    }
    ~DepthGuard() { --depth; }
};

enum class VT {
    Null, Int, Float, Bool, Str, List, Map, Func, Class, Inst, Mod, Super
};

struct Value;
struct OrderedValueMap;
struct Cls;
struct Inst;
struct Mod;

using ValueList = std::vector<Value>;
using ValueMap = OrderedValueMap;
using FnBody = std::function<Value(std::vector<Value>&, int)>;

struct FuncObj {
    std::string name;
    FnBody fn;
};

struct Value {
    VT t = VT::Null;
    long long i = 0;
    double d = 0.0;
    bool b = false;
    std::string s;
    std::shared_ptr<ValueList> list;
    std::shared_ptr<ValueMap> map;
    std::shared_ptr<FuncObj> fn;
    std::shared_ptr<Cls> cls;
    std::shared_ptr<Inst> inst;
    std::shared_ptr<Mod> mod;

    std::shared_ptr<void> panel;
    int widget = -1;
    std::function<Value()> tunda;
    Value() = default;
    static Value null() { return Value(); }
    static Value integer(long long v) { Value x; x.t = VT::Int; x.i = v; return x; }
    static Value floating(double v) { Value x; x.t = VT::Float; x.d = v; return x; }
    static Value boolean(bool v) { Value x; x.t = VT::Bool; x.b = v; return x; }
    static Value str(const std::string& v) { Value x; x.t = VT::Str; x.s = v; return x; }
    static Value listOf(ValueList v) {
        Value x; x.t = VT::List; x.list = std::make_shared<ValueList>(std::move(v)); return x;
    }
    static Value mapOf(ValueMap v);
    static Value funcOf(const std::string& nm, FnBody body) {
        Value x; x.t = VT::Func; x.fn = std::make_shared<FuncObj>(FuncObj{nm, std::move(body)}); return x;
    }
    static Value classOf(std::shared_ptr<Cls> c) { Value x; x.t = VT::Class; x.cls = std::move(c); return x; }
    static Value instOf(std::shared_ptr<Inst> o) { Value x; x.t = VT::Inst; x.inst = std::move(o); return x; }
    static Value modOf(std::shared_ptr<Mod> m) { Value x; x.t = VT::Mod; x.mod = std::move(m); return x; }
    static Value superOf(std::shared_ptr<Inst> o, std::shared_ptr<Cls> parentCls) {
        Value x; x.t = VT::Super; x.inst = std::move(o); x.cls = std::move(parentCls); return x;
    }
    bool isNumber() const { return t == VT::Int || t == VT::Float; }
};

struct OrderedValueMap {
    using Pair = std::pair<std::string, Value>;
    std::vector<Pair> entries;
    std::unordered_map<std::string, size_t> index;

    OrderedValueMap() = default;
    OrderedValueMap(std::initializer_list<Pair> init) {
        entries.reserve(init.size());
        index.reserve(init.size());
        for (const auto& kv : init) set(kv.first, kv.second);
    }
    OrderedValueMap(std::vector<Pair> vec) {
        entries.reserve(vec.size());
        index.reserve(vec.size());
        for (auto& kv : vec) set(kv.first, std::move(kv.second));
    }

    size_t size() const noexcept { return entries.size(); }
    bool empty() const noexcept { return entries.empty(); }
    void reserve(size_t n) { entries.reserve(n); index.reserve(n); }

    auto begin() noexcept { return entries.begin(); }
    auto end() noexcept { return entries.end(); }
    auto begin() const noexcept { return entries.begin(); }
    auto end() const noexcept { return entries.end(); }
    const Pair& operator[](size_t i) const noexcept { return entries[i]; }
    Pair& operator[](size_t i) noexcept { return entries[i]; }

    Value* findPtr(const std::string& k) {
        auto it = index.find(k);
        return (it != index.end()) ? &entries[it->second].second : nullptr;
    }
    const Value* findPtr(const std::string& k) const {
        auto it = index.find(k);
        return (it != index.end()) ? &entries[it->second].second : nullptr;
    }
    bool contains(const std::string& k) const {
        return index.find(k) != index.end();
    }
    void set(const std::string& k, Value v) {
        auto it = index.find(k);
        if (it != index.end()) {
            entries[it->second].second = std::move(v);
        } else {
            size_t pos = entries.size();
            entries.emplace_back(k, std::move(v));
            try {
                index.emplace(k, pos);
            } catch (...) {
                entries.pop_back();
                throw;
            }
        }
    }
    void push_back(Pair kv) { set(kv.first, std::move(kv.second)); }
    void emplace_back(std::string k, Value v) { set(k, std::move(v)); }
    bool eraseKey(const std::string& k) {
        auto it = index.find(k);
        if (it == index.end()) return false;
        size_t pos = it->second;
        index.erase(it);
        entries.erase(entries.begin() + static_cast<ptrdiff_t>(pos));
        for (size_t i = pos; i < entries.size(); ++i) {
            index[entries[i].first] = i;
        }
        return true;
    }
    auto erase(std::vector<Pair>::iterator it) {
        size_t pos = static_cast<size_t>(it - entries.begin());
        index.erase(it->first);
        auto next = entries.erase(it);
        for (size_t i = pos; i < entries.size(); ++i) {
            index[entries[i].first] = i;
        }
        return next;
    }
};

inline Value Value::mapOf(ValueMap v) {
    Value x; x.t = VT::Map; x.map = std::make_shared<ValueMap>(std::move(v)); return x;
}

struct Cell {
    bool defined = false;
    bool isConst = false;
    std::string declaredType;
    std::shared_ptr<Cls> declaredCls;
    Value v;
};
using CellP = std::shared_ptr<Cell>;

inline CellP mk_uninit() { return std::make_shared<Cell>(); }
inline CellP mk_cell(Value val, bool isConst = false,
                     std::string declType = "", std::shared_ptr<Cls> declCls = nullptr) {
    auto c = std::make_shared<Cell>();
    c->defined = true;
    c->isConst = isConst;
    c->declaredType = std::move(declType);
    c->declaredCls = std::move(declCls);
    c->v = std::move(val);
    return c;
}
inline void decl_cell(const CellP& c, Value val, bool isConst,
                      const char* name = "", int line = 1,
                      std::string declType = "", std::shared_ptr<Cls> declCls = nullptr) {
    if (c->defined && c->isConst) {
        throw RuntimeErr(std::string("Tidak dapat mengubah konstanta '") + name + "'", line);
    }
    c->v = std::move(val);
    c->defined = true;
    c->isConst = isConst;
    c->declaredType = std::move(declType);
    c->declaredCls = std::move(declCls);
}
inline Value get_cell(const CellP& c, const char* name, int line, int col = 1) {
    if (!c || !c->defined) throw RuntimeErr(std::string("Variabel '") + name + "' belum didefinisikan", line, col);
    return c->v;
}

struct RetSig { Value v; };
struct BrkSig {};
struct ContSig {};

using MethodFn = std::function<Value(std::shared_ptr<Inst>, std::vector<Value>&, int)>;

struct Cls {
    std::string name;
    std::shared_ptr<Cls> parent;
    std::function<void(std::shared_ptr<Inst>)> initFields;
    std::unordered_map<std::string, MethodFn> methods;

    bool isSubclassOf(const Cls* target) const {
        const Cls* cur = this;
        while (cur) {
            if (cur == target) return true;
            cur = cur->parent.get();
        }
        return false;
    }

    std::pair<MethodFn, std::shared_ptr<Cls>> lookupMethod(const std::string& mname,
                                                           const std::shared_ptr<Cls>& selfPtr) const {
        auto it = methods.find(mname);
        if (it != methods.end()) return {it->second, selfPtr};
        if (parent) return parent->lookupMethod(mname, parent);
        return {nullptr, nullptr};
    }
};

struct Inst {
    std::shared_ptr<Cls> cls;
    ValueMap fields;
    Value* findField(const std::string& k) { return fields.findPtr(k); }
    void setField(const std::string& k, Value val) { fields.set(k, std::move(val)); }
};

struct Mod {
    std::string name;
    std::unordered_map<std::string, Value> members;
    std::unordered_map<std::string, CellP> fields;
};

inline fs::path u8p(const std::string& s) { return fs::path(std::u8string(s.begin(), s.end())); }
inline std::string p2u8(const fs::path& p) { auto u = p.u8string(); return std::string(u.begin(), u.end()); }

inline void strip_bom(std::string& d) {
    if (d.size() >= 3 &&
        static_cast<unsigned char>(d[0]) == 0xEF &&
        static_cast<unsigned char>(d[1]) == 0xBB &&
        static_cast<unsigned char>(d[2]) == 0xBF) {
        d.erase(0, 3);
    }
}

inline std::string trim_s(const std::string& s) {
    size_t a = 0; while (a < s.size() && std::isspace(static_cast<unsigned char>(s[a]))) ++a;
    size_t b = s.size(); while (b > a && std::isspace(static_cast<unsigned char>(s[b - 1]))) --b;
    return s.substr(a, b - a);
}

inline std::vector<std::string> split_utf8(const std::string& s) {
    std::vector<std::string> out;
    for (size_t i = 0; i < s.size();) {
        unsigned char c = static_cast<unsigned char>(s[i]);
        size_t len = (c >= 0xF0) ? 4 : (c >= 0xE0) ? 3 : (c >= 0xC0) ? 2 : 1;
        if (i + len > s.size()) len = s.size() - i;
        out.push_back(s.substr(i, len));
        i += len;
    }
    return out;
}

inline void append_utf8_cp(std::string& out, unsigned int cp) {
    if (cp <= 0x7F) {
        out += static_cast<char>(cp);
    } else if (cp <= 0x7FF) {
        out += static_cast<char>(0xC0 | ((cp >> 6) & 0x1F));
        out += static_cast<char>(0x80 | (cp & 0x3F));
    } else if (cp <= 0xFFFF) {
        out += static_cast<char>(0xE0 | ((cp >> 12) & 0x0F));
        out += static_cast<char>(0x80 | ((cp >> 6) & 0x3F));
        out += static_cast<char>(0x80 | (cp & 0x3F));
    } else if (cp <= 0x10FFFF) {
        out += static_cast<char>(0xF0 | ((cp >> 18) & 0x07));
        out += static_cast<char>(0x80 | ((cp >> 12) & 0x3F));
        out += static_cast<char>(0x80 | ((cp >> 6) & 0x3F));
        out += static_cast<char>(0x80 | (cp & 0x3F));
    }
}

inline std::string type_name(const Value& v) {
    switch (v.t) {
        case VT::Null: return "null";
        case VT::Bool: return "bool";
        case VT::Int: return "int";
        case VT::Float: return "float";
        case VT::Str: return "string";
        case VT::List: return "list";
        case VT::Map: return "map";
        case VT::Func: return "function";
        case VT::Class: return "class";
        case VT::Inst: return v.inst->cls->name;
        case VT::Mod: return "module";
        case VT::Super: return "super";
    }
    return "unknown";
}

inline bool is_truthy(const Value& v) {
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

inline std::string format_float(double v) {
    if (std::isnan(v)) return "nan";
    if (std::isinf(v)) return v > 0 ? "inf" : "-inf";
    char buf[64];
    std::snprintf(buf, sizeof(buf), "%.15g", v);
    return std::string(buf);
}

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
                    char buf[8]; std::snprintf(buf, sizeof(buf), "\\u%04x", c); out += buf;
                } else out += static_cast<char>(c);
        }
    }
    return out + "\"";
}

inline bool is_simple_ident(const std::string& s) {
    if (s.empty()) return false;
    unsigned char c0 = static_cast<unsigned char>(s[0]);
    if (!(std::isalpha(c0) || c0 == '_')) return false;
    for (unsigned char c : s) if (!(std::isalnum(c) || c == '_')) return false;
    return true;
}

inline std::string to_str(const Value& v, bool nested = false) {
    switch (v.t) {
        case VT::Null: return "null";
        case VT::Bool: return v.b ? "true" : "false";
        case VT::Int: return std::to_string(v.i);
        case VT::Float: return format_float(v.d);
        case VT::Str: return nested ? json_quote(v.s) : v.s;
        case VT::List: {
            std::string out = "[";
            for (size_t k = 0; k < v.list->size(); ++k) {
                if (k) out += ", ";
                out += to_str((*v.list)[k], true);
            }
            return out + "]";
        }
        case VT::Map: {
            std::string out = "{";
            for (size_t k = 0; k < v.map->size(); ++k) {
                if (k) out += ", ";
                const auto& key = (*v.map)[k].first;
                out += (is_simple_ident(key) ? key : json_quote(key)) + ": " + to_str((*v.map)[k].second, true);
            }
            return out + "}";
        }
        case VT::Func: return "<fungsi " + v.fn->name + ">";
        case VT::Class: return "<kelas " + v.cls->name + ">";
        case VT::Inst: return "<" + v.inst->cls->name + ">";
        case VT::Mod: return "<modul " + v.mod->name + ">";
        case VT::Super: return "<induk>";
    }
    return "";
}

inline void check_type(const Value& val, const std::string& rawType,
                       const std::shared_ptr<Cls>& clsTarget, int line) {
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
    else if (lo == "tugas" || lo == "fn" || lo == "fungsi" || lo == "function") ok = (val.t == VT::Func);
    else if (clsTarget) ok = (val.t == VT::Inst && val.inst->cls->isSubclassOf(clsTarget.get()));
    else throw RuntimeErr("Tipe anotasi tidak dikenal: '" + rawType + "'", line);
    if (!ok) {
        throw RuntimeErr("Tipe tidak cocok: diharapkan " + rawType +
                         ", mendapat " + type_name(val) +
                         " (nilai: " + to_str(val, true) + ")", line);
    }
}

inline Value set_cell(const CellP& c, Value val, const char* name, int line, int col = 1) {
    if (!c || !c->defined) throw RuntimeErr(std::string("Variabel '") + name + "' belum didefinisikan", line, col);
    if (c->isConst) throw RuntimeErr(std::string("Tidak dapat mengubah konstanta '") + name + "'", line, col);
    if (!c->declaredType.empty()) check_type(val, c->declaredType, c->declaredCls, line);
    c->v = val;
    return val;
}

inline double to_double(const Value& v, int line) {
    if (v.t == VT::Int) return static_cast<double>(v.i);
    if (v.t == VT::Float) return v.d;
    throw RuntimeErr("Diharapkan angka, mendapat " + type_name(v), line);
}

inline long long to_int_num(const Value& v, int line) {
    if (v.t == VT::Int) return v.i;
    if (v.t == VT::Float) return static_cast<long long>(v.d);
    throw RuntimeErr("Diharapkan angka bulat, mendapat " + type_name(v), line);
}

inline bool val_eq(const Value& a, const Value& b) {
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
                if (!val_eq((*a.list)[k], (*b.list)[k])) return false;
            return true;
        case VT::Map:
            if (a.map == b.map) return true;
            if (a.map->size() != b.map->size()) return false;
            for (const auto& kv : *a.map) {
                const Value* other = b.map->findPtr(kv.first);
                if (!other || !val_eq(kv.second, *other)) return false;
            }
            return true;
        case VT::Class: return a.cls == b.cls;
        case VT::Inst: return a.inst == b.inst;
        case VT::Mod: return a.mod == b.mod;
        case VT::Func: return a.fn == b.fn;
        default: return false;
    }
}

inline int val_cmp(const Value& a, const Value& b, int line) {
    if (a.isNumber() && b.isNumber()) {
        long double x = (a.t == VT::Int) ? static_cast<long double>(a.i) : static_cast<long double>(a.d);
        long double y = (b.t == VT::Int) ? static_cast<long double>(b.i) : static_cast<long double>(b.d);
        return (x < y) ? -1 : (x > y ? 1 : 0);
    }
    if (a.t == VT::Str && b.t == VT::Str) return (a.s < b.s) ? -1 : (a.s > b.s ? 1 : 0);
    throw RuntimeErr("Tidak dapat membandingkan tipe " + type_name(a) + " dan " + type_name(b), line);
}

inline Value val_add(const Value& l, const Value& r, int line) {
    if (l.t == VT::Int && r.t == VT::Int) return Value::integer(l.i + r.i);
    if (l.isNumber() && r.isNumber()) return Value::floating(to_double(l, line) + to_double(r, line));
    if (l.t == VT::Str || r.t == VT::Str) return Value::str(to_str(l) + to_str(r));
    if (l.t == VT::List && r.t == VT::List) {
        ValueList out = *l.list;
        out.insert(out.end(), r.list->begin(), r.list->end());
        return Value::listOf(std::move(out));
    }
    throw RuntimeErr("Operator '+' tidak mendukung tipe " + type_name(l) + " dan " + type_name(r), line);
}

inline Value val_inc_dec(const Value& v, long long delta, const char* op, int line, int col = 1) {
    if (!v.isNumber()) throw RuntimeErr(std::string("Operator '") + op + "' membutuhkan angka", line, col);
    return (v.t == VT::Int) ? Value::integer(v.i + delta) : Value::floating(v.d + static_cast<double>(delta));
}

inline Value val_bin(const std::string& op, const Value& l, const Value& r, int line, int col = 1) {
    if (op == "&" || op == "|" || op == "^" || op == "<<" || op == ">>" ||
        op == "+%" || op == "-%" || op == "*%") {
        if (l.t != VT::Int || r.t != VT::Int) {
            throw RuntimeErr("Operator '" + op + "' membutuhkan bilangan bulat, mendapat " +
                             type_name(l) + " dan " + type_name(r), line, col);
        }
        uint64_t a = static_cast<uint64_t>(l.i);
        uint64_t b = static_cast<uint64_t>(r.i);
        if (op == "&") return Value::integer(static_cast<long long>(a & b));
        if (op == "|") return Value::integer(static_cast<long long>(a | b));
        if (op == "^") return Value::integer(static_cast<long long>(a ^ b));
        if (op == "<<") {
            if (r.i < 0 || r.i >= 64) throw RuntimeErr("Jumlah geser bit '<<' harus di antara 0 dan 63", line, col);
            return Value::integer(static_cast<long long>(a << static_cast<unsigned>(r.i)));
        }
        if (op == ">>") {
            if (r.i < 0 || r.i >= 64) throw RuntimeErr("Jumlah geser bit '>>' harus di antara 0 dan 63", line, col);
            return Value::integer(l.i >> static_cast<unsigned>(r.i));
        }
        if (op == "+%") return Value::integer(static_cast<long long>(a + b));
        if (op == "-%") return Value::integer(static_cast<long long>(a - b));
        return Value::integer(static_cast<long long>(a * b));
    }
    if (op == "+") return val_add(l, r, line);
    if (op == "-") {
        if (!l.isNumber() || !r.isNumber()) throw RuntimeErr("Operator '-' membutuhkan angka", line, col);
        if (l.t == VT::Int && r.t == VT::Int) return Value::integer(l.i - r.i);
        return Value::floating(to_double(l, line) - to_double(r, line));
    }
    if (op == "*") {
        if (l.t == VT::Int && r.t == VT::Int) return Value::integer(l.i * r.i);
        if (l.isNumber() && r.isNumber()) return Value::floating(to_double(l, line) * to_double(r, line));
        if (l.t == VT::Str && r.t == VT::Int) {
            std::string out; long long n = std::max(0LL, r.i);
            for (long long k = 0; k < n; ++k) out += l.s;
            return Value::str(out);
        }
        if (l.t == VT::Int && r.t == VT::Str) return val_bin("*", r, l, line, col);
        if (l.t == VT::List && r.t == VT::Int) {
            ValueList out; long long n = std::max(0LL, r.i);
            for (long long k = 0; k < n; ++k) out.insert(out.end(), l.list->begin(), l.list->end());
            return Value::listOf(std::move(out));
        }
        if (l.t == VT::Int && r.t == VT::List) return val_bin("*", r, l, line, col);
        throw RuntimeErr("Operator '*' tidak mendukung tipe " + type_name(l) + " dan " + type_name(r), line, col);
    }
    if (op == "/") {
        if (!l.isNumber() || !r.isNumber()) throw RuntimeErr("Pembagian membutuhkan angka", line, col);
        double rd = to_double(r, line);
        if (rd == 0.0) throw RuntimeErr("Pembagian dengan nol", line, col);
        return Value::floating(to_double(l, line) / rd);
    }
    if (op == "%") {
        if (!l.isNumber() || !r.isNumber()) throw RuntimeErr("Modulo membutuhkan angka", line, col);
        if (l.t == VT::Int && r.t == VT::Int) {
            if (r.i == 0) throw RuntimeErr("Modulo dengan nol", line, col);
            long long m = r.i == -1 ? 0 : l.i % r.i;  // LLONG_MIN % -1
            if (m != 0 && ((m < 0) != (r.i < 0))) m += r.i;
            return Value::integer(m);
        }
        double x = to_double(l, line), y = to_double(r, line);
        if (y == 0.0) throw RuntimeErr("Modulo dengan nol", line, col);
        double m = std::fmod(x, y);
        if (m != 0.0 && ((m < 0.0) != (y < 0.0))) m += y;
        return Value::floating(m);
    }
    if (op == "**") {
        if (!l.isNumber() || !r.isNumber()) throw RuntimeErr("Pangkat membutuhkan angka", line, col);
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
        return Value::floating(std::pow(to_double(l, line), to_double(r, line)));
    }
    if (op == "==") return Value::boolean(val_eq(l, r));
    if (op == "!=") return Value::boolean(!val_eq(l, r));
    if (op == "<")  return Value::boolean(val_cmp(l, r, line) < 0);
    if (op == "<=") return Value::boolean(val_cmp(l, r, line) <= 0);
    if (op == ">")  return Value::boolean(val_cmp(l, r, line) > 0);
    if (op == ">=") return Value::boolean(val_cmp(l, r, line) >= 0);
    if (op == "in") {
        if (r.t == VT::List) {
            for (const auto& e : *r.list) if (val_eq(l, e)) return Value::boolean(true);
            return Value::boolean(false);
        }
        if (r.t == VT::Map) {
            std::string k = (l.t == VT::Str) ? l.s : to_str(l);
            return Value::boolean(r.map->contains(k));
        }
        if (r.t == VT::Str) {
            if (l.t != VT::Str) throw RuntimeErr("Pencarian di dalam string membutuhkan string", line, col);
            return Value::boolean(r.s.find(l.s) != std::string::npos);
        }
        throw RuntimeErr("Operator 'in' tidak mendukung tipe " + type_name(r), line, col);
    }
    throw RuntimeErr("Operator tidak dikenal: " + op, line, col);
}

inline Value val_neg(const Value& v, int line) {
    if (v.t == VT::Int) return Value::integer(static_cast<long long>(0ULL - static_cast<uint64_t>(v.i)));
    if (v.t == VT::Float) return Value::floating(-v.d);
    throw RuntimeErr("Operator '-' membutuhkan angka", line);
}

inline Value val_bitnot(const Value& v, int line) {
    if (v.t == VT::Int) return Value::integer(static_cast<long long>(~static_cast<uint64_t>(v.i)));
    throw RuntimeErr("Unary '~' membutuhkan bilangan bulat", line);
}

inline Value val_call(const Value& callee, std::vector<Value> args, int line);

inline Value val_call(const Value& callee, std::vector<Value> args, int line) {
    if (callee.t == VT::Func) return callee.fn->fn(args, line);
    if (callee.t == VT::Class) {
        DepthGuard _dg(line);
        auto inst = std::make_shared<Inst>();
        inst->cls = callee.cls;
        std::vector<std::shared_ptr<Cls>> chain;
        for (auto cur = callee.cls; cur; cur = cur->parent) chain.push_back(cur);
        std::reverse(chain.begin(), chain.end());
        for (const auto& c : chain) if (c->initFields) c->initFields(inst);
        MethodFn ctor = nullptr;
        for (const char* cname : {"baru", "init", "constructor"}) {
            auto r = callee.cls->lookupMethod(cname, callee.cls);
            if (r.first) { ctor = r.first; break; }
        }
        if (ctor) ctor(inst, args, line);
        else if (!args.empty()) {
            throw RuntimeErr("Kelas '" + callee.cls->name + "' tidak memiliki konstruktor baru(...) tetapi diberi " +
                             std::to_string(args.size()) + " argumen", line);
        }
        return Value::instOf(inst);
    }
    throw RuntimeErr("Nilai bertipe " + type_name(callee) + " tidak dapat dipanggil", line);
}

inline Value val_member_get(const Value& obj, const std::string& prop, int line) {
    if (obj.t == VT::Map) {
        if (const Value* found = obj.map->findPtr(prop)) return *found;
        throw RuntimeErr("Properti '" + prop + "' tidak ditemukan", line);
    }
    if (obj.t == VT::Mod) {
        auto field = obj.mod->fields.find(prop);
        if (field != obj.mod->fields.end()) return get_cell(field->second, prop.c_str(), line);
        auto it = obj.mod->members.find(prop);
        if (it != obj.mod->members.end()) return it->second;
        throw RuntimeErr("Modul '" + obj.mod->name + "' tidak memiliki anggota '" + prop + "'", line);
    }
    if (obj.t == VT::Inst) {
        if (Value* fv = obj.inst->findField(prop)) return *fv;
        auto m = obj.inst->cls->lookupMethod(prop, obj.inst->cls);
        if (m.first) {
            auto selfPtr = obj.inst;
            auto mfn = m.first;
            return Value::funcOf(prop, [selfPtr, mfn](std::vector<Value>& a, int ln) { return mfn(selfPtr, a, ln); });
        }
        throw RuntimeErr("Properti '" + prop + "' tidak ditemukan pada kelas '" + obj.inst->cls->name + "'", line);
    }
    if (obj.t == VT::Super) {
        if (!obj.cls) throw RuntimeErr("Kelas ini tidak memiliki induk", line);
        auto m = obj.cls->lookupMethod(prop, obj.cls);
        if (!m.first) throw RuntimeErr("Metode induk '" + prop + "' tidak ditemukan", line);
        auto selfPtr = obj.inst;
        auto mfn = m.first;
        return Value::funcOf(prop, [selfPtr, mfn](std::vector<Value>& a, int ln) { return mfn(selfPtr, a, ln); });
    }
    if (obj.t == VT::List && (prop == "length" || prop == "panjang" || prop == "len")) {
        return Value::integer(static_cast<long long>(obj.list->size()));
    }
    if (obj.t == VT::Str && (prop == "length" || prop == "panjang" || prop == "len")) {
        return Value::integer(static_cast<long long>(split_utf8(obj.s).size()));
    }
    throw RuntimeErr("Tidak dapat membaca properti '" + prop + "' pada tipe " + type_name(obj), line);
}

inline Value val_member_set(const Value& obj, const std::string& prop, Value val, int line) {
    if (obj.t == VT::Map) {
        obj.map->set(prop, val);
        return val;
    }
    if (obj.t == VT::Inst) {
        obj.inst->setField(prop, val);
        return val;
    }
    throw RuntimeErr("Properti hanya dapat diubah pada peta atau instance kelas", line);
}

inline Value val_index_get(const Value& obj, const Value& idx, int line) {
    if (obj.t == VT::List) {
        long long k = to_int_num(idx, line);
        long long sz = static_cast<long long>(obj.list->size());
        if (k < 0) k += sz;
        if (k < 0 || k >= sz) throw RuntimeErr("Indeks daftar di luar batas", line);
        return (*obj.list)[static_cast<size_t>(k)];
    }
    if (obj.t == VT::Str) {
        auto chars = split_utf8(obj.s);
        long long k = to_int_num(idx, line);
        long long sz = static_cast<long long>(chars.size());
        if (k < 0) k += sz;
        if (k < 0 || k >= sz) throw RuntimeErr("Indeks string di luar batas", line);
        return Value::str(chars[static_cast<size_t>(k)]);
    }
    if (obj.t == VT::Map) {
        std::string key = (idx.t == VT::Str) ? idx.s : to_str(idx);
        if (const Value* found = obj.map->findPtr(key)) return *found;
        throw RuntimeErr("Kunci peta tidak ditemukan: '" + key + "'", line);
    }
    throw RuntimeErr("Tipe " + type_name(obj) + " tidak dapat diindeks", line);
}

inline Value val_index_set(const Value& obj, const Value& idx, Value val, int line) {
    if (obj.t == VT::List) {
        long long k = to_int_num(idx, line);
        long long sz = static_cast<long long>(obj.list->size());
        if (k < 0) k += sz;
        if (k < 0 || k >= sz) throw RuntimeErr("Indeks daftar di luar batas", line);
        (*obj.list)[static_cast<size_t>(k)] = val;
        return val;
    }
    if (obj.t == VT::Map) {
        std::string key = (idx.t == VT::Str) ? idx.s : to_str(idx);
        obj.map->set(key, val);
        return val;
    }
    throw RuntimeErr("Target indeks tidak dapat diubah", line);
}

inline Value val_method_call(const Value& obj, const std::string& prop, std::vector<Value> args, int line) {
#ifdef MHD_HAS_GUI
    if (obj.panel) return ui::aksi<Value,RuntimeErr>(obj,prop,args,line,
        [line](Value fn){return val_call(fn,{},line);});
#endif
    if (obj.t == VT::Inst) {
        if (Value* fv = obj.inst->findField(prop)) return val_call(*fv, std::move(args), line);
        auto m = obj.inst->cls->lookupMethod(prop, obj.inst->cls);
        if (m.first) return m.first(obj.inst, args, line);
        throw RuntimeErr("Objek '" + obj.inst->cls->name + "' tidak memiliki metode '" + prop + "'", line);
    }
    if (obj.t == VT::Super) {
        if (!obj.cls) throw RuntimeErr("Kelas ini tidak memiliki induk", line);
        auto m = obj.cls->lookupMethod(prop, obj.cls);
        if (!m.first) throw RuntimeErr("Metode induk '" + prop + "' tidak ditemukan", line);
        return m.first(obj.inst, args, line);
    }
    if (obj.t == VT::Mod) {
        auto field = obj.mod->fields.find(prop);
        if (field != obj.mod->fields.end()) return val_call(get_cell(field->second, prop.c_str(), line), std::move(args), line);
        auto it = obj.mod->members.find(prop);
        if (it == obj.mod->members.end())
            throw RuntimeErr("Modul '" + obj.mod->name + "' tidak memiliki metode '" + prop + "'", line);
        return val_call(it->second, std::move(args), line);
    }
    if (obj.t == VT::List) {
        auto& vec = *obj.list;
        if (prop == "push" || prop == "tambah" || prop == "append") {
            if (args.empty()) throw RuntimeErr("push() butuh minimal 1 argumen", line);
            for (const auto& a : args) vec.push_back(a);
            return obj;
        }
        if (prop == "pop" || prop == "hapusTerakhir") {
            if (args.size() > 1) throw RuntimeErr("pop() butuh 0 atau 1 argumen", line);
            if (vec.empty()) throw RuntimeErr("pop dari list kosong", line);
            long long sz = static_cast<long long>(vec.size());
            long long idx = args.empty() ? (sz - 1) : to_int_num(args[0], line);
            if (idx < 0) idx += sz;
            if (idx < 0 || idx >= sz) throw RuntimeErr("Indeks pop di luar jangkauan", line);
            Value item = vec[static_cast<size_t>(idx)];
            vec.erase(vec.begin() + static_cast<ptrdiff_t>(idx));
            return item;
        }
        if (prop == "len" || prop == "panjang" || prop == "length") {
            if (!args.empty()) throw RuntimeErr("len() tidak butuh argumen", line);
            return Value::integer(static_cast<long long>(vec.size()));
        }
        if (prop == "join" || prop == "gabung") {
            if (args.size() > 1) throw RuntimeErr("join() butuh 0 atau 1 argumen", line);
            std::string sep = args.empty() ? ", " : to_str(args[0]);
            std::string out;
            for (size_t k = 0; k < vec.size(); ++k) { if (k) out += sep; out += to_str(vec[k]); }
            return Value::str(out);
        }
        if (prop == "contains" || prop == "includes" || prop == "mengandung" || prop == "ada") {
            if (args.size() != 1) throw RuntimeErr("contains() butuh 1 argumen", line);
            for (const auto& it : vec) if (val_eq(it, args[0])) return Value::boolean(true);
            return Value::boolean(false);
        }
        if (prop == "index" || prop == "indexOf" || prop == "indeks") {
            if (args.size() != 1) throw RuntimeErr("index() butuh 1 argumen", line);
            for (size_t k = 0; k < vec.size(); ++k) if (val_eq(vec[k], args[0])) return Value::integer(static_cast<long long>(k));
            return Value::integer(-1);
        }
        if (prop == "irisan" || prop == "slice" || prop == "potong") {
            if (args.empty() || args.size() > 2) throw RuntimeErr("irisan() butuh 1 atau 2 argumen", line);
            long long sz = static_cast<long long>(vec.size());
            long long st = to_int_num(args[0], line);
            long long en = (args.size() >= 2) ? to_int_num(args[1], line) : sz;
            if (st < 0) st = std::max(0LL, sz + st);
            if (en < 0) en = std::max(0LL, sz + en);
            st = std::min(sz, std::max(0LL, st));
            en = std::min(sz, std::max(0LL, en));
            ValueList out;
            for (long long k = st; k < en; ++k) out.push_back(vec[static_cast<size_t>(k)]);
            return Value::listOf(std::move(out));
        }
        if (prop == "jumlah" || prop == "sum") {
            if (!args.empty()) throw RuntimeErr("jumlah() tidak butuh argumen", line);
            Value tot = Value::integer(0);
            for (const auto& it : vec) {
                if (!it.isNumber()) throw RuntimeErr("jumlah/sum membutuhkan daftar angka", line);
                tot = val_add(tot, it, line);
            }
            return tot;
        }
        if (prop == "map" || prop == "peta") {
            if (args.size() != 1) throw RuntimeErr("peta() butuh 1 fungsi", line);
            ValueList out;
            for (const auto& it : vec) out.push_back(val_call(args[0], {it}, line));
            return Value::listOf(std::move(out));
        }
        if (prop == "filter" || prop == "saring") {
            if (args.size() != 1) throw RuntimeErr("saring() butuh 1 fungsi", line);
            ValueList out;
            for (const auto& it : vec) if (is_truthy(val_call(args[0], {it}, line))) out.push_back(it);
            return Value::listOf(std::move(out));
        }
        if (prop == "reduce" || prop == "lipat") {
            if (args.empty() || args.size() > 2) throw RuntimeErr("lipat() butuh 1 atau 2 argumen", line);
            size_t startIdx = 0; Value acc;
            if (args.size() == 2) acc = args[1];
            else { if (vec.empty()) throw RuntimeErr("lipat() pada daftar kosong butuh nilai awal", line); acc = vec[0]; startIdx = 1; }
            for (size_t k = startIdx; k < vec.size(); ++k) acc = val_call(args[0], {acc, vec[k]}, line);
            return acc;
        }
        if (prop == "forEach" || prop == "setiap") {
            if (args.size() != 1) throw RuntimeErr("setiap() butuh 1 fungsi", line);
            for (const auto& it : vec) val_call(args[0], {it}, line);
            return Value::null();
        }
        if (prop == "reverse" || prop == "balik") {
            ValueList out = vec; std::reverse(out.begin(), out.end()); return Value::listOf(std::move(out));
        }
        if (prop == "sort" || prop == "urut") {
            if (args.size() > 1) throw RuntimeErr("urut() butuh 0 atau 1 argumen fungsi kunci", line);
            ValueList out = vec;
            if (args.size() == 1) {
                std::stable_sort(out.begin(), out.end(), [&](const Value& a, const Value& b) {
                    return val_cmp(val_call(args[0], {a}, line), val_call(args[0], {b}, line), line) < 0;
                });
            } else {
                std::stable_sort(out.begin(), out.end(), [&](const Value& a, const Value& b) {
                    return val_cmp(a, b, line) < 0;
                });
            }
            return Value::listOf(std::move(out));
        }
        if (prop == "flat" || prop == "ratakan") {
            ValueList out;
            for (const auto& it : vec) {
                if (it.t == VT::List) out.insert(out.end(), it.list->begin(), it.list->end());
                else out.push_back(it);
            }
            return Value::listOf(std::move(out));
        }
        throw RuntimeErr("Daftar tidak memiliki metode '" + prop + "'", line);
    }
    if (obj.t == VT::Str) {
        const std::string& s = obj.s;
        if (prop == "upper" || prop == "hurufBesar") {
            std::string out = s;
            for (char& c : out) c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
            return Value::str(out);
        }
        if (prop == "lower" || prop == "hurufKecil") {
            std::string out = s;
            for (char& c : out) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
            return Value::str(out);
        }
        if (prop == "trim" || prop == "rapikan") return Value::str(trim_s(s));
        if (prop == "len" || prop == "length" || prop == "panjang") {
            return Value::integer(static_cast<long long>(split_utf8(s).size()));
        }
        if (prop == "split" || prop == "pisah") {
            if (args.size() > 1) throw RuntimeErr("split() butuh 0 atau 1 argumen", line);
            ValueList out;
            if (args.empty()) {
                std::istringstream iss(s);
                std::string tok;
                while (iss >> tok) out.push_back(Value::str(tok));
            } else {
                if (args[0].t != VT::Str) throw RuntimeErr("Pemisah split harus string", line);
                const std::string& sep = args[0].s;
                if (sep.empty()) {
                    for (const auto& ch : split_utf8(s)) out.push_back(Value::str(ch));
                } else {
                    size_t pos = 0;
                    while (true) {
                        size_t f = s.find(sep, pos);
                        if (f == std::string::npos) { out.push_back(Value::str(s.substr(pos))); break; }
                        out.push_back(Value::str(s.substr(pos, f - pos)));
                        pos = f + sep.size();
                    }
                }
            }
            return Value::listOf(std::move(out));
        }
        if (prop == "replace" || prop == "ganti") {
            if (args.size() != 2) throw RuntimeErr("ganti() butuh 2 argumen", line);
            std::string from = to_str(args[0]), to = to_str(args[1]);
            if (from.empty()) return Value::str(s);
            std::string out; size_t pos = 0;
            while (true) {
                size_t f = s.find(from, pos);
                if (f == std::string::npos) { out += s.substr(pos); break; }
                out += s.substr(pos, f - pos) + to;
                pos = f + from.size();
            }
            return Value::str(out);
        }
        if (prop == "contains" || prop == "includes" || prop == "mengandung") {
            if (args.size() != 1) throw RuntimeErr("contains() butuh 1 argumen", line);
            if (args[0].t != VT::Str) throw RuntimeErr("Pencarian string membutuhkan string", line);
            return Value::boolean(s.find(args[0].s) != std::string::npos);
        }
        if (prop == "startswith" || prop == "startsWith" || prop == "diawali") {
            if (args.size() != 1) throw RuntimeErr("startswith() butuh 1 argumen", line);
            std::string pfx = to_str(args[0]);
            return Value::boolean(s.size() >= pfx.size() && s.compare(0, pfx.size(), pfx) == 0);
        }
        if (prop == "endswith" || prop == "endsWith" || prop == "diakhiri") {
            if (args.size() != 1) throw RuntimeErr("endswith() butuh 1 argumen", line);
            std::string sfx = to_str(args[0]);
            return Value::boolean(s.size() >= sfx.size() && s.compare(s.size() - sfx.size(), sfx.size(), sfx) == 0);
        }
        if (prop == "indexOf" || prop == "indeks" || prop == "index") {
            if (args.size() != 1) throw RuntimeErr("indeks() butuh 1 argumen", line);
            size_t f = s.find(to_str(args[0]));
            return Value::integer(f == std::string::npos ? -1 : static_cast<long long>(f));
        }
        if (prop == "slice" || prop == "potong") {
            if (args.empty() || args.size() > 2) throw RuntimeErr("potong() butuh 1 atau 2 argumen", line);
            auto chars = split_utf8(s);
            long long sz = static_cast<long long>(chars.size());
            long long st = to_int_num(args[0], line);
            long long en = (args.size() >= 2) ? to_int_num(args[1], line) : sz;
            if (st < 0) st = std::max(0LL, sz + st);
            if (en < 0) en = std::max(0LL, sz + en);
            st = std::min(sz, std::max(0LL, st));
            en = std::min(sz, std::max(0LL, en));
            std::string out;
            for (long long k = st; k < en; ++k) out += chars[static_cast<size_t>(k)];
            return Value::str(out);
        }
        if (prop == "repeat" || prop == "ulangi") {
            if (args.size() != 1) throw RuntimeErr("ulangi() butuh 1 angka", line);
            long long n = std::max(0LL, to_int_num(args[0], line));
            std::string out; for (long long k = 0; k < n; ++k) out += s;
            return Value::str(out);
        }
        if (prop == "chars" || prop == "karakter") {
            ValueList out; for (const auto& c : split_utf8(s)) out.push_back(Value::str(c));
            return Value::listOf(std::move(out));
        }
        throw RuntimeErr("String tidak memiliki metode '" + prop + "'", line);
    }
    if (obj.t == VT::Map) {
        if (const Value* mv = obj.map->findPtr(prop)) {
            if (mv->t == VT::Func || mv->t == VT::Class)
                return val_call(*mv, std::move(args), line);
        }
        if (prop == "get") {
            if (args.empty() || args.size() > 2) throw RuntimeErr("get() butuh 1 atau 2 argumen", line);
            std::string k = (args[0].t == VT::Str) ? args[0].s : to_str(args[0]);
            if (const Value* found = obj.map->findPtr(k)) return *found;
            return args.size() == 2 ? args[1] : Value::null();
        }
        if (prop == "keys" || prop == "kunci") {
            ValueList out; out.reserve(obj.map->size());
            for (const auto& kv : *obj.map) out.push_back(Value::str(kv.first));
            return Value::listOf(std::move(out));
        }
        if (prop == "values" || prop == "nilai") {
            ValueList out; out.reserve(obj.map->size());
            for (const auto& kv : *obj.map) out.push_back(kv.second);
            return Value::listOf(std::move(out));
        }
        if (prop == "entries" || prop == "entri") {
            ValueList out; out.reserve(obj.map->size());
            for (const auto& kv : *obj.map) out.push_back(Value::listOf({Value::str(kv.first), kv.second}));
            return Value::listOf(std::move(out));
        }
        if (prop == "contains" || prop == "includes" || prop == "has" || prop == "punya") {
            if (args.size() != 1) throw RuntimeErr("contains() butuh 1 kunci", line);
            std::string k = (args[0].t == VT::Str) ? args[0].s : to_str(args[0]);
            return Value::boolean(obj.map->contains(k));
        }
        if (prop == "delete" || prop == "hapus") {
            if (args.size() != 1) throw RuntimeErr("hapus() butuh 1 kunci", line);
            std::string k = to_str(args[0]);
            return Value::boolean(obj.map->eraseKey(k));
        }
        if (prop == "len" || prop == "length" || prop == "size" || prop == "ukuran") {
            return Value::integer(static_cast<long long>(obj.map->size()));
        }
        throw RuntimeErr("Peta tidak memiliki metode '" + prop + "'", line);
    }
    throw RuntimeErr("Tipe " + type_name(obj) + " tidak memiliki metode '" + prop + "'", line);
}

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
        0x6a09e667u,0xbb67ae85u,0x3c6ef372u,0xa54ff53au,
        0x510e527fu,0x9b05688cu,0x1f83d9abu,0x5be0cd19u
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
            h = g; g = f; f = e; e = d + t1; d = c; c = b; b = a; a = t1 + t2;
        }
        H[0] += a; H[1] += b; H[2] += c; H[3] += d;
        H[4] += e; H[5] += f; H[6] += g; H[7] += h;
    }
    char out[65];
    for (int i = 0; i < 8; ++i) std::snprintf(out + i * 8, 9, "%08x", H[i]);
    return std::string(out, 64);
}

inline std::string base64_encode(const std::string& in) {
    static const char* T = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    std::string out;
    int val = 0, valb = -6;
    for (unsigned char c : in) {
        val = (val << 8) + c; valb += 8;
        while (valb >= 0) { out.push_back(T[(val >> valb) & 0x3F]); valb -= 6; }
    }
    if (valb > -6) out.push_back(T[((val << 8) >> (valb + 8)) & 0x3F]);
    while (out.size() % 4) out.push_back('=');
    return out;
}

inline std::string base64_decode(const std::string& in) {
    static const std::vector<int> T = [] {
        std::vector<int> t(256, -1);
        const char* A = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
        for (int i = 0; i < 64; ++i) t[static_cast<unsigned char>(A[i])] = i;
        return t;
    }();
    std::string out; int val = 0, valb = -8;
    for (unsigned char c : in) {
        if (std::isspace(c)) continue;
        if (c == '=') break;
        if (T[c] == -1) throw RuntimeErr("Input Base64 tidak valid", 0);
        val = (val << 6) + T[c]; valb += 6;
        if (valb >= 0) { out.push_back(static_cast<char>((val >> valb) & 0xFF)); valb -= 8; }
    }
    return out;
}

inline std::string json_stringify(const Value& v, int indent = 0, int depth = 0) {
    if (v.t == VT::Null) return "null";
    if (v.t == VT::Bool) return v.b ? "true" : "false";
    if (v.t == VT::Int) return std::to_string(v.i);
    if (v.t == VT::Float) {
        if (!std::isfinite(v.d)) throw RuntimeErr("Float non-finite tidak valid di JSON", 0);
        char buf[64]; std::snprintf(buf, sizeof(buf), "%.15g", v.d);
        std::string s(buf);
        if (s.find('.') == std::string::npos && s.find('e') == std::string::npos && s.find('E') == std::string::npos)
            s += ".0";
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
            out += json_quote((*v.map)[i].first) + ": " + json_stringify((*v.map)[i].second, indent, depth + 1);
        }
        if (indent > 0) out += "\n" + std::string(depth * indent, ' ');
        return out + "}";
    }
    throw RuntimeErr("Nilai tidak dapat diserialisasi ke JSON", 0);
}

struct JsonParser {
    const std::string& s; size_t i = 0;
    explicit JsonParser(const std::string& str) : s(str) {}
    void ws() { while (i < s.size() && std::isspace(static_cast<unsigned char>(s[i]))) ++i; }
    char peek() { ws(); return i < s.size() ? s[i] : '\0'; }
    void expect(char c) { ws(); if (i >= s.size() || s[i] != c) throw RuntimeErr("JSON tidak valid", 0); ++i; }
    unsigned int hex4() {
        if (i + 4 > s.size()) throw RuntimeErr("JSON \\u tidak lengkap", 0);
        unsigned int v = 0;
        for (int k = 0; k < 4; ++k) {
            char c = s[i++]; v <<= 4;
            if (c >= '0' && c <= '9') v |= static_cast<unsigned int>(c - '0');
            else if (c >= 'a' && c <= 'f') v |= static_cast<unsigned int>(c - 'a' + 10);
            else if (c >= 'A' && c <= 'F') v |= static_cast<unsigned int>(c - 'A' + 10);
            else throw RuntimeErr("JSON hex buruk", 0);
        }
        return v;
    }
    std::string parseStr() {
        expect('"'); std::string out;
        while (i < s.size()) {
            char c = s[i++];
            if (c == '"') return out;
            if (static_cast<unsigned char>(c) < 0x20) throw RuntimeErr("JSON: karakter kontrol tanpa escape", 0);
            if (c == '\\') {
                if (i >= s.size()) break;
                char e = s[i++];
                switch (e) {
                    case '"': out += '"'; break; case '\\': out += '\\'; break; case '/': out += '/'; break;
                    case 'b': out += '\b'; break; case 'f': out += '\f'; break; case 'n': out += '\n'; break;
                    case 'r': out += '\r'; break; case 't': out += '\t'; break;
                    case 'u': {
                        unsigned int cp = hex4();
                        if (cp >= 0xD800 && cp <= 0xDBFF && i + 1 < s.size() && s[i] == '\\' && s[i + 1] == 'u') {
                            size_t save = i; i += 2;
                            unsigned int lo = hex4();
                            if (lo >= 0xDC00 && lo <= 0xDFFF) cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00);
                            else i = save;
                        }
                        append_utf8_cp(out, cp);
                        break;
                    }
                    default: throw RuntimeErr(std::string("JSON: escape tidak valid \\") + e, 0);
                }
            } else out += c;
        }
        throw RuntimeErr("JSON: string tidak ditutup", 0);
    }
    Value parseVal() {
        char c = peek();
        if (c == '"') return Value::str(parseStr());
        if (c == '[') {
            ++i; ValueList arr;
            if (peek() != ']') {
                while (true) {
                    arr.push_back(parseVal());
                    char nxt = peek();
                    if (nxt == ',') { ++i; continue; }
                    if (nxt == ']') break;
                    throw RuntimeErr("JSON: diharapkan ',' atau ']'", 0);
                }
            }
            expect(']'); return Value::listOf(std::move(arr));
        }
        if (c == '{') {
            ++i; ValueMap obj;
            if (peek() != '}') {
                while (true) {
                    std::string k = parseStr(); expect(':'); Value v = parseVal();
                    obj.set(k, std::move(v));
                    char nxt = peek();
                    if (nxt == ',') { ++i; continue; }
                    if (nxt == '}') break;
                    throw RuntimeErr("JSON: diharapkan ',' atau '}'", 0);
                }
            }
            expect('}'); return Value::mapOf(std::move(obj));
        }
        if (s.compare(i, 4, "true") == 0) { i += 4; return Value::boolean(true); }
        if (s.compare(i, 5, "false") == 0) { i += 5; return Value::boolean(false); }
        if (s.compare(i, 4, "null") == 0) { i += 4; return Value::null(); }
        size_t st = i; bool isF = false;
        if (i < s.size() && s[i] == '-') ++i;
        if (i >= s.size() || !std::isdigit(static_cast<unsigned char>(s[i])))
            throw RuntimeErr("JSON tidak valid", 0);
        if (s[i] == '0') {
            ++i;
            if (i < s.size() && std::isdigit(static_cast<unsigned char>(s[i])))
                throw RuntimeErr("JSON: angka tidak boleh diawali 0 berlebih", 0);
        } else {
            while (i < s.size() && std::isdigit(static_cast<unsigned char>(s[i]))) ++i;
        }
        if (i < s.size() && s[i] == '.') {
            isF = true; ++i;
            if (i >= s.size() || !std::isdigit(static_cast<unsigned char>(s[i])))
                throw RuntimeErr("JSON: pecahan tanpa digit", 0);
            while (i < s.size() && std::isdigit(static_cast<unsigned char>(s[i]))) ++i;
        }
        if (i < s.size() && (s[i] == 'e' || s[i] == 'E')) {
            isF = true; ++i;
            if (i < s.size() && (s[i] == '+' || s[i] == '-')) ++i;
            if (i >= s.size() || !std::isdigit(static_cast<unsigned char>(s[i])))
                throw RuntimeErr("JSON: eksponen tanpa digit", 0);
            while (i < s.size() && std::isdigit(static_cast<unsigned char>(s[i]))) ++i;
        }
        std::string num = s.substr(st, i - st);
        try {
            if (!isF) {
                size_t p = 0;
                long long iv = std::stoll(num, &p);
                if (p == num.size()) return Value::integer(iv);
            }
            size_t p = 0;
            double dv = std::stod(num, &p);
            if (p != num.size() || !std::isfinite(dv)) throw RuntimeErr("JSON angka buruk", 0);
            return Value::floating(dv);
        } catch (const RuntimeErr&) {
            throw;
        } catch (...) {
            throw RuntimeErr("JSON tidak valid: angka '" + num + "'", 0);
        }
    }
};

inline Value json_parse(const std::string& text) {
    JsonParser p(text);
    Value v = p.parseVal();
    p.ws();
    if (p.i != text.size()) throw RuntimeErr("JSON tidak valid: sisa karakter", 0);
    return v;
}

inline double peak_memory_mb() {
#ifdef _WIN32
    PROCESS_MEMORY_COUNTERS pmc{};
    if (GetProcessMemoryInfo(GetCurrentProcess(), &pmc, sizeof(pmc)))
        return static_cast<double>(pmc.PeakWorkingSetSize) / (1024.0 * 1024.0);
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

inline std::mt19937_64& rng_engine() {
    static std::mt19937_64 r{std::random_device{}()};
    return r;
}

inline double opt_field_double(const Value& o, const char* k, double defVal, int ln) {
    if (o.t == VT::Map) {
        if (const Value* found = o.map->findPtr(k)) return to_double(*found, ln);
        return defVal;
    }
    if (o.t == VT::Inst) {
        if (Value* fv = o.inst->findField(k)) return to_double(*fv, ln);
        return defVal;
    }
    throw RuntimeErr("cekTabrakan() membutuhkan objek peta/instance", ln);
}

inline bool has_field(const Value& o, const char* k) {
    if (o.t == VT::Map) {
        return o.map->contains(k);
    } else if (o.t == VT::Inst) {
        return o.inst->findField(k) != nullptr;
    }
    return false;
}

struct Globals {
    std::unordered_map<std::string, CellP> map;

    CellP get(const std::string& name) {
        auto it = map.find(name);
        if (it != map.end()) return it->second;
        return nullptr;
    }

    Globals() {
        auto reg = [&](std::initializer_list<const char*> names, FnBody fn) {
            for (const char* n : names) map[n] = mk_cell(Value::funcOf(n, fn), false);
        };
        map["PI"] = mk_cell(Value::floating(3.14159265358979323846), true);
        map["E"]  = mk_cell(Value::floating(2.71828182845904523536), true);

        reg({"cetak", "print", "tampilkan", "tulis", "ucapkan", "bilang"},
            [](std::vector<Value>& args, int) -> Value {
                for (size_t i = 0; i < args.size(); ++i) { if (i) std::cout << ' '; std::cout << to_str(args[i]); }
                std::cout << '\n';
                return Value::null();
            });
        reg({"masukan", "input", "tanya"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() > 1) throw RuntimeErr("tanya() butuh 0 atau 1 argumen", ln);
            if (!args.empty()) std::cout << to_str(args[0]) << std::flush;
            std::string line;
            if (!std::getline(std::cin, line)) return Value::str("");
            if (!line.empty() && line.back() == '\r') line.pop_back();
            return Value::str(line);
        });
        reg({"panjang", "len"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("panjang() butuh 1 argumen", ln);
            if (args[0].t == VT::Str) return Value::integer(static_cast<long long>(split_utf8(args[0].s).size()));
            if (args[0].t == VT::List) return Value::integer(static_cast<long long>(args[0].list->size()));
            if (args[0].t == VT::Map) return Value::integer(static_cast<long long>(args[0].map->size()));
            throw RuntimeErr("panjang() tidak mendukung tipe " + type_name(args[0]), ln);
        });
        reg({"tipe", "type", "tip"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("tipe() butuh 1 argumen", ln);
            return Value::str(type_name(args[0]));
        });
        reg({"teks", "str"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("teks() butuh 1 argumen", ln);
            return Value::str(to_str(args[0]));
        });
        reg({"int", "bulat"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("int() butuh 1 argumen", ln);
            const auto& v = args[0];
            if (v.t == VT::Int) return v;
            if (v.t == VT::Float) return Value::integer(static_cast<long long>(v.d));
            if (v.t == VT::Str) {
                std::string raw = trim_s(v.s), cleaned;
                for (char c : raw) if (c != '_') cleaned += c;
                if (cleaned.empty()) throw RuntimeErr("Tidak dapat mengubah string '" + v.s + "' menjadi int", ln);
                try {
                    size_t p = 0;
                    if (cleaned.find('.') == std::string::npos &&
                        cleaned.find('e') == std::string::npos &&
                        cleaned.find('E') == std::string::npos) {
                        long long iv = std::stoll(cleaned, &p);
                        if (p == cleaned.size()) return Value::integer(iv);
                    }
                    p = 0;
                    double dv = std::stod(cleaned, &p);
                    if (p == cleaned.size() && std::isfinite(dv)) return Value::integer(static_cast<long long>(dv));
                } catch (...) {}
                throw RuntimeErr("Tidak dapat mengubah string '" + v.s + "' menjadi int", ln);
            }
            throw RuntimeErr("int tidak dapat mengubah " + type_name(v), ln);
        });
        reg({"float", "desimal", "angka", "num"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("float() butuh 1 argumen", ln);
            const auto& v = args[0];
            if (v.t == VT::Float) return v;
            if (v.t == VT::Int) return Value::floating(static_cast<double>(v.i));
            if (v.t == VT::Str) {
                std::string raw = trim_s(v.s), cleaned;
                for (char c : raw) if (c != '_') cleaned += c;
                if (cleaned.empty()) throw RuntimeErr("Tidak dapat mengubah string '" + v.s + "' menjadi float", ln);
                try {
                    size_t p = 0;
                    double dv = std::stod(cleaned, &p);
                    if (p == cleaned.size()) return Value::floating(dv);
                } catch (...) {}
                throw RuntimeErr("Tidak dapat mengubah string '" + v.s + "' menjadi float", ln);
            }
            throw RuntimeErr("float tidak dapat mengubah " + type_name(v), ln);
        });
        reg({"bool", "logika"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("bool() butuh 1 argumen", ln);
            return Value::boolean(is_truthy(args[0]));
        });
        reg({"rentang", "range"}, [](std::vector<Value>& args, int ln) -> Value {
            long long s = 0, e = 0, st = 1;
            if (args.size() == 1) e = to_int_num(args[0], ln);
            else if (args.size() == 2) { s = to_int_num(args[0], ln); e = to_int_num(args[1], ln); }
            else if (args.size() == 3) { s = to_int_num(args[0], ln); e = to_int_num(args[1], ln); st = to_int_num(args[2], ln); }
            else throw RuntimeErr("rentang() butuh 1..3 argumen", ln);
            if (st == 0) throw RuntimeErr("Langkah rentang() tidak boleh 0", ln);
            ValueList out;
            for (long long k = s; st > 0 ? k < e : k > e; k += st) out.push_back(Value::integer(k));
            return Value::listOf(std::move(out));
        });
        reg({"assert"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.empty() || args.size() > 2) throw RuntimeErr("assert() butuh 1 atau 2 argumen", ln);
            if (!is_truthy(args[0])) {
                throw RuntimeErr(args.size() == 2 ? to_str(args[1]) : "Assertion gagal", ln);
            }
            return Value::boolean(true);
        });
        reg({"push"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() < 2 || args[0].t != VT::List) throw RuntimeErr("push(daftar, elemen...)", ln);
            for (size_t k = 1; k < args.size(); ++k) args[0].list->push_back(args[k]);
            return args[0];
        });
        reg({"pop"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.empty() || args.size() > 2 || args[0].t != VT::List) throw RuntimeErr("pop(daftar[, idx])", ln);
            return val_method_call(args[0], "pop", args.size() == 2 ? std::vector<Value>{args[1]} : std::vector<Value>{}, ln);
        });
        reg({"contains"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 2) throw RuntimeErr("contains(koleksi, item)", ln);
            return val_method_call(args[0], "contains", {args[1]}, ln);
        });
        reg({"upper"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1 || args[0].t != VT::Str) throw RuntimeErr("upper() butuh 1 string", ln);
            return val_method_call(args[0], "upper", {}, ln);
        });
        reg({"lower"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1 || args[0].t != VT::Str) throw RuntimeErr("lower() butuh 1 string", ln);
            return val_method_call(args[0], "lower", {}, ln);
        });
        reg({"trim"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1 || args[0].t != VT::Str) throw RuntimeErr("trim() butuh 1 string", ln);
            return val_method_call(args[0], "trim", {}, ln);
        });
        reg({"split"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.empty() || args.size() > 2 || args[0].t != VT::Str) throw RuntimeErr("split(teks[, pemisah])", ln);
            return val_method_call(args[0], "split", args.size() == 2 ? std::vector<Value>{args[1]} : std::vector<Value>{}, ln);
        });
        reg({"join", "gabung"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.empty() || args.size() > 2 || args[0].t != VT::List) throw RuntimeErr("join(daftar[, pemisah])", ln);
            return val_method_call(args[0], "join", args.size() == 2 ? std::vector<Value>{args[1]} : std::vector<Value>{}, ln);
        });
        reg({"peta", "map"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 2 || args[0].t != VT::List) throw RuntimeErr("peta(daftar, fn)", ln);
            ValueList out; for (const auto& it : *args[0].list) out.push_back(val_call(args[1], {it}, ln));
            return Value::listOf(std::move(out));
        });
        reg({"saring", "filter"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 2 || args[0].t != VT::List) throw RuntimeErr("saring(daftar, fn)", ln);
            ValueList out; for (const auto& it : *args[0].list) if (is_truthy(val_call(args[1], {it}, ln))) out.push_back(it);
            return Value::listOf(std::move(out));
        });
        reg({"lipat", "reduce"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() < 2 || args.size() > 3 || args[0].t != VT::List) throw RuntimeErr("lipat(daftar, fn[, awal])", ln);
            const auto& vec = *args[0].list;
            size_t st = 0; Value acc;
            if (args.size() == 3) acc = args[2];
            else { if (vec.empty()) throw RuntimeErr("lipat() daftar kosong", ln); acc = vec[0]; st = 1; }
            for (size_t k = st; k < vec.size(); ++k) acc = val_call(args[1], {acc, vec[k]}, ln);
            return acc;
        });
        reg({"abs", "mutlak"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("abs() butuh 1 angka", ln);
            if (args[0].t == VT::Int) return Value::integer(std::llabs(args[0].i));
            return Value::floating(std::fabs(to_double(args[0], ln)));
        });
        reg({"akar", "sqrt"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("akar() butuh 1 angka", ln);
            double v = to_double(args[0], ln);
            if (v < 0.0) throw RuntimeErr("akar() tidak menerima angka negatif", ln);
            return Value::floating(std::sqrt(v));
        });
        reg({"pangkat", "pow"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 2) throw RuntimeErr("pangkat() butuh 2 angka", ln);
            return val_bin("**", args[0], args[1], ln);
        });
        reg({"min", "minimum"}, [](std::vector<Value>& args, int ln) -> Value {
            const ValueList* src = &args;
            if (args.size() == 1 && args[0].t == VT::List) src = args[0].list.get();
            if (src->empty()) throw RuntimeErr("min() membutuhkan minimal 1 elemen", ln);
            Value best = (*src)[0];
            for (size_t k = 1; k < src->size(); ++k) if (val_cmp((*src)[k], best, ln) < 0) best = (*src)[k];
            return best;
        });
        reg({"max", "maks", "maksimum"}, [](std::vector<Value>& args, int ln) -> Value {
            const ValueList* src = &args;
            if (args.size() == 1 && args[0].t == VT::List) src = args[0].list.get();
            if (src->empty()) throw RuntimeErr("max() membutuhkan minimal 1 elemen", ln);
            Value best = (*src)[0];
            for (size_t k = 1; k < src->size(); ++k) if (val_cmp((*src)[k], best, ln) > 0) best = (*src)[k];
            return best;
        });
        reg({"bulatkan", "round"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.empty() || args.size() > 2) throw RuntimeErr("round() butuh 1 atau 2 argumen", ln);
            double v = to_double(args[0], ln);
            if (args.size() == 2) {
                double f = std::pow(10.0, to_int_num(args[1], ln));
                return Value::floating(std::round(v * f) / f);
            }
            return Value::integer(static_cast<long long>(std::llround(v)));
        });
        reg({"floor", "lantai"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("floor() butuh 1 angka", ln);
            return Value::integer(static_cast<long long>(std::floor(to_double(args[0], ln))));
        });
        reg({"ceil", "langit"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("ceil() butuh 1 angka", ln);
            return Value::integer(static_cast<long long>(std::ceil(to_double(args[0], ln))));
        });
        reg({"sin"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("sin() butuh 1 angka", ln);
            return Value::floating(std::sin(to_double(args[0], ln)));
        });
        reg({"cos"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("cos() butuh 1 angka", ln);
            return Value::floating(std::cos(to_double(args[0], ln)));
        });
        reg({"tan"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("tan() butuh 1 angka", ln);
            return Value::floating(std::tan(to_double(args[0], ln)));
        });
        reg({"log"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("log() butuh 1 angka", ln);
            return Value::floating(std::log(to_double(args[0], ln)));
        });
        reg({"acak", "random"}, [](std::vector<Value>& args, int ln) -> Value {
            if (!args.empty()) throw RuntimeErr("acak() tidak butuh argumen", ln);
            std::uniform_real_distribution<double> dist(0.0, 1.0);
            return Value::floating(dist(rng_engine()));
        });
        reg({"randint", "acakInt", "acakBulat", "randInt"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 2) throw RuntimeErr("randint() butuh 2 angka", ln);
            long long a = to_int_num(args[0], ln), b = to_int_num(args[1], ln);
            if (a > b) throw RuntimeErr("randint(): batas bawah > batas atas", ln);
            std::uniform_int_distribution<long long> dist(a, b);
            return Value::integer(dist(rng_engine()));
        });
        reg({"urut", "sort", "sorted"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.empty() || args.size() > 2 || args[0].t != VT::List) throw RuntimeErr("urut() butuh daftar", ln);
            return val_method_call(args[0], "urut", args.size() == 2 ? std::vector<Value>{args[1]} : std::vector<Value>{}, ln);
        });
        reg({"balik", "reverse"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("balik() butuh 1 argumen", ln);
            if (args[0].t == VT::List) return val_method_call(args[0], "balik", {}, ln);
            if (args[0].t == VT::Str) {
                auto ch = split_utf8(args[0].s); std::reverse(ch.begin(), ch.end());
                std::string out; for (const auto& c : ch) out += c; return Value::str(out);
            }
            throw RuntimeErr("balik() butuh daftar atau string", ln);
        });
        reg({"jumlah", "sum"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1 || args[0].t != VT::List) throw RuntimeErr("jumlah() butuh daftar", ln);
            return val_method_call(args[0], "jumlah", {}, ln);
        });
        reg({"kunci", "keys"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1 || args[0].t != VT::Map) throw RuntimeErr("keys() butuh peta", ln);
            return val_method_call(args[0], "kunci", {}, ln);
        });
        reg({"nilai", "values"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1 || args[0].t != VT::Map) throw RuntimeErr("values() butuh peta", ln);
            return val_method_call(args[0], "nilai", {}, ln);
        });
        reg({"adalah", "isinstance"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 2) throw RuntimeErr("adalah(obj, Kelas) butuh 2 argumen", ln);
            if (args[1].t != VT::Class) throw RuntimeErr("Argumen kedua adalah() harus berupa kelas", ln);
            return Value::boolean(args[0].t == VT::Inst && args[0].inst->cls->isSubclassOf(args[1].cls.get()));
        });
        reg({"intiCPU", "cpuCount"}, [](std::vector<Value>&, int) -> Value {
            unsigned hc = std::thread::hardware_concurrency();
            return Value::integer(hc ? static_cast<long long>(hc) : 1LL);
        });
        reg({"memoriMB", "memoryMB"}, [](std::vector<Value>&, int) -> Value {
            return Value::floating(peak_memory_mb());
        });
        reg({"cekTabrakan", "tabrakan"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() == 8) {
                double ax = to_double(args[0], ln), ay = to_double(args[1], ln), aw = to_double(args[2], ln), ah = to_double(args[3], ln);
                double bx = to_double(args[4], ln), by = to_double(args[5], ln), bw = to_double(args[6], ln), bh = to_double(args[7], ln);
                return Value::boolean(ax < bx + bw && ax + aw > bx && ay < by + bh && ay + ah > by);
            }
            if (args.size() == 2) {
                if (has_field(args[0], "r") && has_field(args[1], "r")) {
                    double dx = opt_field_double(args[0], "x", 0, ln) - opt_field_double(args[1], "x", 0, ln);
                    double dy = opt_field_double(args[0], "y", 0, ln) - opt_field_double(args[1], "y", 0, ln);
                    double rr = opt_field_double(args[0], "r", 0, ln) + opt_field_double(args[1], "r", 0, ln);
                    return Value::boolean(dx * dx + dy * dy <= rr * rr);
                }
                double ax = opt_field_double(args[0], "x", 0, ln), ay = opt_field_double(args[0], "y", 0, ln);
                double aw = opt_field_double(args[0], "w", 0, ln), ah = opt_field_double(args[0], "h", 0, ln);
                double bx = opt_field_double(args[1], "x", 0, ln), by = opt_field_double(args[1], "y", 0, ln);
                double bw = opt_field_double(args[1], "w", 0, ln), bh = opt_field_double(args[1], "h", 0, ln);
                return Value::boolean(ax < bx + bw && ax + aw > bx && ay < by + bh && ay + ah > by);
            }
            throw RuntimeErr("cekTabrakan() butuh 2 objek atau 8 angka", ln);
        });
        reg({"keluar", "exit"}, [](std::vector<Value>& args, int ln) -> Value {
            int code = args.empty() ? 0 : static_cast<int>(to_int_num(args[0], ln));
            std::exit(code);
        });

        // Modul Berkas / File
        auto berkas = std::make_shared<Mod>();
        berkas->name = "Berkas";
        auto addM = [](const std::shared_ptr<Mod>& m, std::initializer_list<const char*> names, FnBody fn) {
            for (const char* n : names) m->members[n] = Value::funcOf(n, fn);
        };
        {
            auto m = std::make_shared<Mod>();
            m->name = "Tampilan";
            addM(m, {"teksAman"}, fitur::panggil<0, Value, RuntimeErr>);
            addM(m, {"elemen","tag"}, fitur::web<0,Value,RuntimeErr>);
            addM(m, {"tautan"}, fitur::web<1,Value,RuntimeErr>);
            addM(m, {"gambar"}, fitur::web<2,Value,RuntimeErr>);
            addM(m, {"dokumen"}, fitur::panggil<1, Value, RuntimeErr>);
            addM(m, {"gaya"}, fitur::panggil<7, Value, RuntimeErr>);
            addM(m, {"skrip"}, fitur::panggil<8, Value, RuntimeErr>);
            map["Tampilan"] = mk_cell(Value::modOf(m), false);
        }
        {
            auto m = std::make_shared<Mod>();
            m->name = "Akal";
            addM(m, {"klasifikasi"}, fitur::panggil<2, Value, RuntimeErr>);
#ifdef MHD_HAS_JARINGAN
            addM(m, {"tanyaAI","tanya","askAI"}, [](std::vector<Value>& a,int ln) {
                return akal::panggil<0,Value,RuntimeErr>(a,ln,
                    [](const std::string& s){return json_parse(s);},
                    [](const Value& v){return json_stringify(v);});
            });
            addM(m, {"validasi","validate"}, [](std::vector<Value>& a,int ln) {
                return akal::panggil<1,Value,RuntimeErr>(a,ln,
                    [](const std::string& s){return json_parse(s);},
                    [](const Value& v){return json_stringify(v);});
            });
            addM(m, {"status"}, [](std::vector<Value>& a,int ln) {
                return akal::panggil<2,Value,RuntimeErr>(a,ln,
                    [](const std::string& s){return json_parse(s);},
                    [](const Value& v){return json_stringify(v);});
            });
            addM(m, {"ringkas","summarize"}, [](std::vector<Value>& a,int ln) {
                return akal::panggil<3,Value,RuntimeErr>(a,ln,
                    [](const std::string& s){return json_parse(s);},
                    [](const Value& v){return json_stringify(v);});
            });
#endif
            map["Akal"] = mk_cell(Value::modOf(m), false);
        }
        {
            auto m = std::make_shared<Mod>();
            m->name = "Jendela";
#ifdef MHD_HAS_GUI
            addM(m, {"buat","baru","create","window"}, ui::buat<Value,RuntimeErr>);
#endif
            addM(m, {"pesan"}, fitur::panggil<3, Value, RuntimeErr>);
            map["Jendela"] = mk_cell(Value::modOf(m), false);
        }
        {
            auto m = std::make_shared<Mod>();
            m->name = "Dunia3D";
            addM(m, {"tampilkan"}, fitur::panggil<6, Value, RuntimeErr>);
            addM(m, {"simulasikan"}, fitur::panggil<9, Value, RuntimeErr>);
            map["Dunia3D"] = mk_cell(Value::modOf(m), false);
        }
        addM(berkas, {"bacaTeksAsinkron"}, fitur::panggil<5, Value, RuntimeErr>);
#ifdef MHD_HAS_JARINGAN
        auto layanan = std::make_shared<Mod>();
        layanan->name = "Layanan";
        addM(layanan, {"sajikan"}, jaringan::sajikan<Value, RuntimeErr>);
        map["Layanan"] = mk_cell(Value::modOf(layanan), false);
#endif
        auto inti = std::make_shared<Mod>();
        inti->name = "Inti";
        addM(inti, {"tombol", "bersihkan", "henti", "perintah"}, [](std::vector<Value>&, int ln) -> Value {
            throw RuntimeErr("Inti khusus target BIOS. Gunakan mohede inti sumber.mhd -o demo.img", ln);
        });
        map["Inti"] = mk_cell(Value::modOf(inti), false);
        auto db = std::make_shared<Mod>();
        db->name = "Lumbung";
        addM(db, {"simpan"}, lumbung::native<0, Value, RuntimeErr>);
        addM(db, {"baca"}, lumbung::native<1, Value, RuntimeErr>);
        addM(db, {"ada"}, lumbung::native<2, Value, RuntimeErr>);
        addM(db, {"hapus"}, lumbung::native<3, Value, RuntimeErr>);
        addM(db, {"jumlah"}, lumbung::native<4, Value, RuntimeErr>);
        addM(db, {"transaksi"}, lumbung::native<5, Value, RuntimeErr>);
        addM(db, {"awalan"}, lumbung::native<6, Value, RuntimeErr>);
        map["Lumbung"] = mk_cell(Value::modOf(db), false);
        addM(berkas, {"bacaTeks", "readText", "baca"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("Berkas.bacaTeks() butuh path", ln);
            std::ifstream f(u8p(to_str(args[0])), std::ios::binary);
            if (!f) throw RuntimeErr("Gagal membaca berkas: " + to_str(args[0]), ln);
            std::ostringstream ss; ss << f.rdbuf();
            std::string d = ss.str();
            strip_bom(d);
            return Value::str(d);
        });
        addM(berkas, {"tulisTeks", "writeText", "tulis"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 2) throw RuntimeErr("Berkas.tulisTeks() butuh path dan isi", ln);
            fs::path p = u8p(to_str(args[0]));
            std::error_code ec; if (p.has_parent_path()) fs::create_directories(p.parent_path(), ec);
            std::ofstream f(p, std::ios::binary);
            if (!f) throw RuntimeErr("Gagal menulis berkas: " + to_str(args[0]), ln);
            f << to_str(args[1]);
            return Value::boolean(true);
        });
        addM(berkas, {"tambahTeks", "appendText"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 2) throw RuntimeErr("Berkas.tambahTeks() butuh path dan isi", ln);
            fs::path p = u8p(to_str(args[0]));
            std::error_code ec; if (p.has_parent_path()) fs::create_directories(p.parent_path(), ec);
            std::ofstream f(p, std::ios::binary | std::ios::app);
            if (!f) throw RuntimeErr("Gagal menambah berkas: " + to_str(args[0]), ln);
            f << to_str(args[1]);
            return Value::boolean(true);
        });
        addM(berkas, {"bacaJSON", "bacaJson", "readJSON"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("Berkas.bacaJSON() butuh path", ln);
            std::ifstream f(u8p(to_str(args[0])), std::ios::binary);
            if (!f) throw RuntimeErr("Gagal membaca berkas JSON: " + to_str(args[0]), ln);
            std::ostringstream ss; ss << f.rdbuf();
            std::string d = ss.str();
            strip_bom(d);
            return json_parse(d);
        });
        addM(berkas, {"tulisJSON", "tulisJson", "writeJSON"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 2) throw RuntimeErr("Berkas.tulisJSON() butuh path dan data", ln);
            fs::path p = u8p(to_str(args[0]));
            std::error_code ec; if (p.has_parent_path()) fs::create_directories(p.parent_path(), ec);
            std::ofstream f(p, std::ios::binary);
            if (!f) throw RuntimeErr("Gagal menulis berkas JSON: " + to_str(args[0]), ln);
            f << json_stringify(args[1], 2);
            return Value::boolean(true);
        });
        addM(berkas, {"ada", "exists"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("Berkas.ada() butuh path", ln);
            std::error_code ec; return Value::boolean(fs::exists(u8p(to_str(args[0])), ec));
        });
        addM(berkas, {"hapus", "remove", "delete"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("Berkas.hapus() butuh path", ln);
            fs::path p = u8p(to_str(args[0]));
            std::error_code ec;
            if (!fs::exists(p, ec)) throw RuntimeErr("File tidak ditemukan: '" + to_str(args[0]) + "'", ln);
            if (!fs::remove(p, ec) || ec) throw RuntimeErr("Gagal menghapus '" + to_str(args[0]) + "'", ln);
            return Value::boolean(true);
        });
        addM(berkas, {"daftarFile", "listFiles", "daftar"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() > 1) throw RuntimeErr("Berkas.daftarFile() butuh 0 atau 1 argumen", ln);
            fs::path dir = args.empty() ? fs::current_path() : u8p(to_str(args[0]));
            std::error_code ec; if (!fs::is_directory(dir, ec)) throw RuntimeErr("Direktori tidak ditemukan", ln);
            std::vector<std::string> nm;
            for (const auto& e : fs::directory_iterator(dir, ec)) nm.push_back(p2u8(e.path().filename()));
            std::sort(nm.begin(), nm.end());
            ValueList out; for (const auto& x : nm) out.push_back(Value::str(x));
            return Value::listOf(std::move(out));
        });
        addM(berkas, {"gabungPath", "joinPath"}, [](std::vector<Value>& args, int) -> Value {
            fs::path p; for (const auto& a : args) p /= u8p(to_str(a));
            return Value::str(p2u8(p));
        });
        addM(berkas, {"env", "ambilEnv", "getEnv"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.empty() || args.size() > 2) throw RuntimeErr("Berkas.env() butuh 1 atau 2 argumen", ln);
            const char* v = std::getenv(to_str(args[0]).c_str());
            if (v) return Value::str(v);
            return args.size() >= 2 ? Value::str(to_str(args[1])) : Value::str("");
        });
        addM(berkas, {"direktoriKerja", "currentDir"}, [](std::vector<Value>&, int) -> Value {
            return Value::str(p2u8(fs::current_path()));
        });
        map["Berkas"] = mk_cell(Value::modOf(berkas), false);
        map["File"]   = mk_cell(Value::modOf(berkas), false);

        // Modul Waktu / Time
        auto waktu = std::make_shared<Mod>();
        waktu->name = "Waktu";
        addM(waktu, {"tidurAsinkron"}, fitur::panggil<4, Value, RuntimeErr>);
        addM(waktu, {"sekarang", "now"}, [](std::vector<Value>&, int) -> Value {
            return Value::floating(std::chrono::duration<double>(std::chrono::system_clock::now().time_since_epoch()).count());
        });
        addM(waktu, {"ms"}, [](std::vector<Value>&, int) -> Value {
            return Value::floating(std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now().time_since_epoch()).count());
        });
        addM(waktu, {"tidur", "sleep"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("Waktu.tidur() butuh 1 angka detik", ln);
            double s = to_double(args[0], ln);
            if (s < 0.0) throw RuntimeErr("Waktu.tidur() tidak menerima durasi negatif", ln);
            if (s > 0.0) std::this_thread::sleep_for(std::chrono::duration<double>(s));
            return Value::null();
        });
        addM(waktu, {"ukur", "measure"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("Waktu.ukur() butuh 1 fungsi", ln);
            auto t0 = std::chrono::steady_clock::now();
            Value r = val_call(args[0], {}, ln);
            double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
            return Value::mapOf({{"hasil", r}, {"ms", Value::floating(ms)}, {"detik", Value::floating(ms / 1000.0)}});
        });
        map["Waktu"] = mk_cell(Value::modOf(waktu), false);
        map["Time"]  = mk_cell(Value::modOf(waktu), false);

        // Modul JSON
        auto jmod = std::make_shared<Mod>();
        jmod->name = "JSON";
        addM(jmod, {"urai", "parse"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1 || args[0].t != VT::Str) throw RuntimeErr("JSON.urai() butuh string", ln);
            return json_parse(args[0].s);
        });
        addM(jmod, {"teks", "stringify"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.empty() || args.size() > 2) throw RuntimeErr("JSON.teks() butuh 1 atau 2 argumen", ln);
            int ind = (args.size() >= 2 && is_truthy(args[1])) ? 2 : 0;
            return Value::str(json_stringify(args[0], ind));
        });
        map["JSON"] = mk_cell(Value::modOf(jmod), false);

        // Modul Kripto / Crypto
        auto kmod = std::make_shared<Mod>();
        kmod->name = "Kripto";
        addM(kmod, {"sha256"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("Kripto.sha256() butuh 1 argumen", ln);
            return Value::str(sha256_hex(to_str(args[0])));
        });
        addM(kmod, {"base64Enkode", "base64Encode"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("Kripto.base64Enkode() butuh 1 argumen", ln);
            return Value::str(base64_encode(to_str(args[0])));
        });
        addM(kmod, {"base64Dekode", "base64Decode"}, [](std::vector<Value>& args, int ln) -> Value {
            if (args.size() != 1) throw RuntimeErr("Kripto.base64Dekode() butuh 1 argumen", ln);
            return Value::str(base64_decode(to_str(args[0])));
        });
        map["Kripto"] = mk_cell(Value::modOf(kmod), false);
        map["Crypto"] = mk_cell(Value::modOf(kmod), false);
    }
};

inline Globals& G() {
    static Globals inst;
    return inst;
}

} // namespace mhd_rt
)MHD_RT_EOF";
}

// ---------------------------------------------------------------------
// AST -> C++23 Emitter
// ---------------------------------------------------------------------
class CppEmitter {
    struct Scope {
        std::unordered_map<std::string, std::string> vars;
    };

    std::vector<Scope> scopes_;
    std::ostringstream modDecls_;
    std::ostringstream modDefs_;
    std::ostringstream out_;
    std::unordered_map<std::string, std::string> compiledMods_; // canonPath -> fnName
    std::unordered_set<std::string> activeMods_;
    std::vector<fs::path> dirStack_;
    int nextId_ = 0;
    int indent_ = 1;
    int matchDepth_ = 0;
    bool inMethod_ = false;
    bool butuhJaringan_ = false;
    bool butuhGUI_ = false;

    std::string fresh(const std::string& pfx) { return pfx + std::to_string(++nextId_); }
    std::string ind() const { return std::string(static_cast<size_t>(indent_ * 4), ' '); }

    std::string lookupVar(const std::string& name) const {
        for (int i = static_cast<int>(scopes_.size()) - 1; i >= 0; --i) {
            auto it = scopes_[static_cast<size_t>(i)].vars.find(name);
            if (it != scopes_[static_cast<size_t>(i)].vars.end()) return it->second;
        }
        return "";
    }

    std::string lookupInTop(const std::string& name) const {
        auto it = scopes_.back().vars.find(name);
        return (it != scopes_.back().vars.end()) ? it->second : "";
    }

    std::string defineVar(const std::string& name) {
        auto& top = scopes_.back().vars;
        auto it = top.find(name);
        if (it != top.end()) return it->second;
        std::string cpp = fresh("v_");
        top[name] = cpp;
        return cpp;
    }

    std::string varCellExpr(const std::string& name) {
        std::string loc = lookupVar(name);
        if (!loc.empty()) return loc;
        return "mhd_rt::G().get(" + cpp_str_lit(name) + ")";
    }

    std::string emitClassTargetExpr(const std::string& rawType, int line) {
        if (rawType.empty() || is_builtin_type_name(rawType)) return "nullptr";
        auto dot = rawType.find('.');
        if (dot != std::string::npos) {
            std::string m = rawType.substr(0, dot);
            std::string c = rawType.substr(dot + 1);
            return "[&]() -> std::shared_ptr<mhd_rt::Cls> { "
                   "mhd_rt::Value _mv = mhd_rt::get_cell(" + varCellExpr(m) + ", " + cpp_str_lit(m) + ", " + std::to_string(line) + "); "
                   "mhd_rt::Value _cv = mhd_rt::val_member_get(_mv, " + cpp_str_lit(c) + ", " + std::to_string(line) + "); "
                   "return (_cv.t == mhd_rt::VT::Class) ? _cv.cls : nullptr; }()";
        }
        std::string loc = lookupVar(rawType);
        if (loc.empty()) return "nullptr";
        return "[&]() -> std::shared_ptr<mhd_rt::Cls> { "
               "if (" + loc + " && " + loc + "->defined && " + loc + "->v.t == mhd_rt::VT::Class) return " + loc + "->v.cls; "
               "return nullptr; }()";
    }

    static std::string importAliasOf(const Stmt& st) {
        if (!st.name.empty()) return st.name;
        return path_to_u8(u8path_mohede(st.importPath).stem());
    }

    std::string ensureModuleCompiled(const Stmt& st) {
        fs::path baseDir = dirStack_.empty() ? fs::current_path() : dirStack_.back();
        auto resolved = resolve_import_path(st.importPath, baseDir);
        if (!resolved) {
            throw RuntimeError2("File/paket impor tidak ditemukan saat build: '" + st.importPath + "'", st.line);
        }
        std::string canon = path_to_u8(*resolved);
        if (auto it = compiledMods_.find(canon); it != compiledMods_.end()) {
            return it->second;
        }
        if (activeMods_.count(canon)) {
            throw RuntimeError2("Impor melingkar terdeteksi saat build: " + canon, st.line);
        }
        std::string fnName = fresh("mhd_mod_");
        compiledMods_[canon] = fnName;
        activeMods_.insert(canon);

        modDecls_ << "static mhd_rt::Value " << fnName << "(const std::string& defName);\n";

        std::string src = read_text_file(*resolved);
        Lexer lx(src, canon);
        auto subProg = Parser(lx.tokenize(), canon, lx.normalizedSource()).parse();

        std::ostringstream savedOut = std::move(out_);
        out_ = std::ostringstream();
        auto savedScopes = std::move(scopes_);
        scopes_.clear();
        int savedIndent = indent_;
        int savedMatch = matchDepth_;
        bool savedMethod = inMethod_;
        indent_ = 1;
        matchDepth_ = 0;
        inMethod_ = false;
        dirStack_.push_back(resolved->parent_path());

        out_ << "static mhd_rt::Value " << fnName << "(const std::string& defName) {\n";
        out_ << "    static std::shared_ptr<mhd_rt::Mod> _cached;\n";
        out_ << "    if (!_cached) {\n";
        out_ << "        _cached = std::make_shared<mhd_rt::Mod>();\n";
        indent_ = 2;
        scopes_.push_back({});
        emitBlockBody(subProg->body, /*isModuleExport=*/true);
        scopes_.pop_back();
        out_ << "    }\n";
        out_ << "    auto copy = std::make_shared<mhd_rt::Mod>(*_cached);\n";
        out_ << "    copy->name = defName;\n";
        out_ << "    return mhd_rt::Value::modOf(copy);\n";
        out_ << "}\n\n";

        modDefs_ << out_.str();

        dirStack_.pop_back();
        activeMods_.erase(canon);
        out_ = std::move(savedOut);
        scopes_ = std::move(savedScopes);
        indent_ = savedIndent;
        matchDepth_ = savedMatch;
        inMethod_ = savedMethod;
        return fnName;
    }

    // Hanya hoist FnDecl (identik dengan mohede_vm.hpp & mohede/interpreter.py),
    // sehingga Let/Const di dalam blok TIDAK memicu shadow premature!
    void predeclareHoistedFns(const std::vector<StmtP>& stmts) {
        std::unordered_set<std::string> seen;
        for (const auto& st : stmts) {
            if (!st || st->kind != StmtKind::FnDecl) continue;
            if (!seen.count(st->name)) {
                seen.insert(st->name);
                std::string cpp = defineVar(st->name);
                out_ << ind() << "mhd_rt::CellP " << cpp << " = mhd_rt::mk_uninit();\n";
            }
        }
    }

    void emitBlockBody(const std::vector<StmtP>& stmts, bool isModuleExport = false) {
        predeclareHoistedFns(stmts);
        for (const auto& st : stmts) {
            if (st) emitStmt(*st);
        }
        if (isModuleExport) {
            for (const auto& kv : scopes_.back().vars) {
                out_ << ind() << "if (" << kv.second << "->defined) _cached->members["
                     << cpp_str_lit(kv.first) << "] = " << kv.second << "->v;\n";
            }
        }
    }

    void emitFunctionBodyLambda(const std::string& fnName,
                                const std::vector<ParamSpec>& params,
                                const std::string& returnType,
                                const ExprP& syarat,
                                const ExprP& jamin,
                                bool bodyIsBlock,
                                const ExprP& exprBody,
                                const std::vector<StmtP>& bodyStmts,
                                bool isMethod,
                                const std::string& parentClsVar,
                                int line) {
        size_t req = 0;
        for (const auto& p : params) if (!p.defaultExpr) ++req;

        if (isMethod) {
            out_ << "[=](std::shared_ptr<mhd_rt::Inst> _self, std::vector<mhd_rt::Value>& _args, int _ln) -> mhd_rt::Value {\n";
        } else {
            out_ << "[=](std::vector<mhd_rt::Value>& _args, int _ln) -> mhd_rt::Value {\n";
        }
        ++indent_;
        out_ << ind() << "(void)_ln;\n";
        out_ << ind() << "mhd_rt::DepthGuard _dg(_ln);\n";
        out_ << ind() << "if (_args.size() < " << req << " || _args.size() > " << params.size() << ") "
             << "throw mhd_rt::RuntimeErr(" << cpp_str_lit("Fungsi '" + fnName + "' butuh " +
                std::to_string(req) + ".." + std::to_string(params.size()) + " argumen")
             << ", _ln);\n";

        scopes_.push_back({});
        int savedMatch = matchDepth_;
        bool savedMethod = inMethod_;
        matchDepth_ = 0;
        inMethod_ = isMethod;

        if (isMethod) {
            std::string iniVar = defineVar("ini");
            scopes_.back().vars["this"] = iniVar;
            scopes_.back().vars["self"] = iniVar;
            out_ << ind() << "mhd_rt::CellP " << iniVar << " = mhd_rt::mk_cell(mhd_rt::Value::instOf(_self), false);\n";
            std::string indukVar = defineVar("induk");
            scopes_.back().vars["super"] = indukVar;
            out_ << ind() << "mhd_rt::CellP " << indukVar << " = mhd_rt::mk_cell(mhd_rt::Value::superOf(_self, "
                 << parentClsVar << "), false);\n";
        }

        for (size_t k = 0; k < params.size(); ++k) {
            std::string pv = defineVar(params[k].name);
            std::string valExpr = "(_args.size() > " + std::to_string(k) + ") ? _args[" + std::to_string(k) + "] : " +
                                  (params[k].defaultExpr ? emitExpr(*params[k].defaultExpr) : "mhd_rt::Value::null()");
            if (!params[k].typeName.empty()) {
                std::string clsExpr = emitClassTargetExpr(params[k].typeName, line);
                out_ << ind() << "mhd_rt::Value _pv" << k << " = " << valExpr << ";\n";
                out_ << ind() << "auto _pcls" << k << " = " << clsExpr << ";\n";
                out_ << ind() << "mhd_rt::check_type(_pv" << k << ", " << cpp_str_lit(params[k].typeName)
                     << ", _pcls" << k << ", _ln);\n";
                out_ << ind() << "mhd_rt::CellP " << pv << " = mhd_rt::mk_cell(_pv" << k << ", false, "
                     << cpp_str_lit(params[k].typeName) << ", _pcls" << k << ");\n";
            } else {
                out_ << ind() << "mhd_rt::CellP " << pv << " = mhd_rt::mk_cell(" << valExpr << ", false);\n";
            }
        }

        if (syarat) {
            out_ << ind() << "if (!mhd_rt::is_truthy(" << emitExpr(*syarat) << ")) "
                 << "throw mhd_rt::RuntimeErr(" << cpp_str_lit("Pra-kondisi (syarat) fungsi '" + fnName + "' dilanggar")
                 << ", " << line << ");\n";
        }

        if (!bodyIsBlock && exprBody) {
            out_ << ind() << "mhd_rt::Value _retVal = " << emitExpr(*exprBody) << ";\n";
        } else {
            out_ << ind() << "mhd_rt::Value _retVal = [&]() -> mhd_rt::Value {\n";
            ++indent_;
            out_ << ind() << "try {\n";
            ++indent_;
            scopes_.push_back({});
            emitBlockBody(bodyStmts, false);
            scopes_.pop_back();
            out_ << ind() << "return mhd_rt::Value::null();\n";
            --indent_;
            out_ << ind() << "} catch (const mhd_rt::RetSig& _rs) { return _rs.v; }\n";
            --indent_;
            out_ << ind() << "}();\n";
        }

        if (!returnType.empty()) {
            out_ << ind() << "mhd_rt::check_type(_retVal, " << cpp_str_lit(returnType) << ", "
                 << emitClassTargetExpr(returnType, line) << ", " << line << ");\n";
        }

        if (jamin) {
            scopes_.push_back({});
            std::string hv = defineVar("hasil");
            out_ << ind() << "{\n";
            ++indent_;
            out_ << ind() << "mhd_rt::CellP " << hv << " = mhd_rt::mk_cell(_retVal, true);\n";
            out_ << ind() << "if (!mhd_rt::is_truthy(" << emitExpr(*jamin) << ")) "
                 << "throw mhd_rt::RuntimeErr(" << cpp_str_lit("Pasca-kondisi (jamin) fungsi '" + fnName + "' dilanggar")
                 << ", " << line << ");\n";
            --indent_;
            out_ << ind() << "}\n";
            scopes_.pop_back();
        }
        out_ << ind() << "return _retVal;\n";

        matchDepth_ = savedMatch;
        inMethod_ = savedMethod;
        scopes_.pop_back();
        --indent_;
        out_ << ind() << "}";
    }

    void emitFnDecl(const Stmt& st) {
        std::string cpp = lookupInTop(st.name);
        if (cpp.empty()) {
            cpp = defineVar(st.name);
            out_ << ind() << "mhd_rt::CellP " << cpp << " = mhd_rt::mk_uninit();\n";
        }
        out_ << ind() << "mhd_rt::decl_cell(" << cpp << ", mhd_rt::Value::funcOf("
             << cpp_str_lit(st.name) << ", ";
        if (st.asinkron) out_ << "fitur::asinkron<mhd_rt::Value,mhd_rt::RuntimeErr>(";
        emitFunctionBodyLambda(st.name, st.params, st.typeName, st.syarat, st.jamin,
                               true, nullptr, st.body, false, "", st.line);
        if (st.asinkron) out_ << ")";
        out_ << "), false, " << cpp_str_lit(st.name) << ", " << st.line << ");\n";
    }

    void emitClassDecl(const Stmt& st) {
        std::string cpp = lookupInTop(st.name);
        if (cpp.empty()) {
            cpp = defineVar(st.name);
            out_ << ind() << "mhd_rt::CellP " << cpp << " = mhd_rt::mk_uninit();\n";
        }
        std::string clsPtr = fresh("_cls_");
        std::string parentVar = fresh("_pcls_");
        out_ << ind() << "{\n";
        ++indent_;
        out_ << ind() << "auto " << clsPtr << " = std::make_shared<mhd_rt::Cls>();\n";
        out_ << ind() << clsPtr << "->name = " << cpp_str_lit(st.name) << ";\n";
        out_ << ind() << "std::shared_ptr<mhd_rt::Cls> " << parentVar << ";\n";
        if (!st.parentName.empty()) {
            std::string parentValExpr;
            auto dot = st.parentName.find('.');
            if (dot != std::string::npos) {
                std::string m = st.parentName.substr(0, dot);
                std::string c = st.parentName.substr(dot + 1);
                parentValExpr = "mhd_rt::val_member_get(mhd_rt::get_cell(" + varCellExpr(m) + ", " +
                                cpp_str_lit(m) + ", " + std::to_string(st.line) + "), " +
                                cpp_str_lit(c) + ", " + std::to_string(st.line) + ")";
            } else {
                parentValExpr = "mhd_rt::get_cell(" + varCellExpr(st.parentName) + ", " +
                                cpp_str_lit(st.parentName) + ", " + std::to_string(st.line) + ")";
            }
            out_ << ind() << "mhd_rt::Value _pv = " << parentValExpr << ";\n";
            out_ << ind() << "if (_pv.t != mhd_rt::VT::Class) throw mhd_rt::RuntimeErr("
                 << cpp_str_lit("Induk kelas '" + st.parentName + "' bukan kelas") << ", " << st.line << ");\n";
            out_ << ind() << parentVar << " = _pv.cls;\n";
            out_ << ind() << clsPtr << "->parent = " << parentVar << ";\n";
        }
        // Daftarkan kelas ke cell sebelum metode agar metode bisa merujuk kelas sendiri tanpa cycle
        out_ << ind() << "mhd_rt::decl_cell(" << cpp << ", mhd_rt::Value::classOf(" << clsPtr
             << "), false, " << cpp_str_lit(st.name) << ", " << st.line << ");\n";
        // Field defaults (capture by copy hanya variabel outer, bukan clsPtr)
        out_ << ind() << clsPtr << "->initFields = [=](std::shared_ptr<mhd_rt::Inst> _inst) {\n";
        ++indent_;
        out_ << ind() << "(void)_inst;\n";
        for (const auto& f : st.fields) {
            std::string fVal = f->value ? emitExpr(*f->value) : "mhd_rt::Value::null()";
            if (!f->typeName.empty()) {
                out_ << ind() << "{ mhd_rt::Value _fv = " << fVal << "; mhd_rt::check_type(_fv, "
                     << cpp_str_lit(f->typeName) << ", " << emitClassTargetExpr(f->typeName, f->line)
                     << ", " << f->line << "); _inst->setField(" << cpp_str_lit(f->name) << ", _fv); }\n";
            } else {
                out_ << ind() << "_inst->setField(" << cpp_str_lit(f->name) << ", " << fVal << ");\n";
            }
        }
        --indent_;
        out_ << ind() << "};\n";
        // Methods: capture parentVar (bukan clsPtr!) agar bebas reference cycle
        for (const auto& m : st.methods) {
            out_ << ind() << clsPtr << "->methods[" << cpp_str_lit(m->name) << "] = ";
            emitFunctionBodyLambda(m->name, m->params, m->typeName, m->syarat, m->jamin,
                                   true, nullptr, m->body, true, parentVar, m->line);
            out_ << ";\n";
        }
        --indent_;
        out_ << ind() << "}\n";
    }

    // Hanya nama lokal, literal bulat, dan operasi murni. Jika jenis atau
    // mutabilitas berubah, jalur Value biasa tetap menjalankan seluruh loop.
    struct LoopBulat {
        std::map<std::string, std::string> locals;
        std::unordered_set<std::string> writes;
    };

    std::string aritmetikaBulat(const std::string& a, const std::string& op,
                               const std::string& b) {
        if (a.empty() || b.empty() || (op != "+" && op != "-" && op != "*")) return "";
        return "static_cast<long long>(static_cast<uint64_t>(" + a + ") " + op +
               " static_cast<uint64_t>(" + b + "))";
    }

    std::string ekspresiBulat(const Expr& e, LoopBulat& loop) {
        if (e.kind == ExprKind::NumInt) {
            if (e.hasHighBit) return "";
            if (e.i == std::numeric_limits<long long>::min()) return "(-9223372036854775807LL - 1LL)";
            return std::to_string(e.i) + "LL";
        }
        if (e.kind == ExprKind::Var) {
            auto cell = lookupVar(e.name);
            if (cell.empty()) return "";
            auto& local = loop.locals[cell];
            if (local.empty()) local = fresh("angka_");
            return local;
        }
        if (e.kind != ExprKind::Binary) return "";
        auto kiri = ekspresiBulat(*e.left, loop);
        auto kanan = ekspresiBulat(*e.right, loop);
        if (kiri.empty() || kanan.empty()) return "";
        if (e.name == "%" && e.right->kind == ExprKind::NumInt && e.right->i > 0)
            return "([](long long v){auto r = v % " + kanan +
                   "; return r < 0 ? r + " + kanan + " : r;}(" + kiri + "))";
        return aritmetikaBulat(kiri, e.name, kanan);
    }

    void cobaLoopBulat(const Stmt& st) {
        const auto& cond = *st.value;
        if (cond.kind != ExprKind::Binary || st.body.empty() ||
            (cond.name != "<" && cond.name != "<=" && cond.name != ">" && cond.name != ">=")) return;
        LoopBulat loop;
        auto kiri = ekspresiBulat(*cond.left, loop);
        auto kanan = ekspresiBulat(*cond.right, loop);
        if (kiri.empty() || kanan.empty()) return;
        std::ostringstream body;
        for (const auto& s : st.body) {
            if (s->kind != StmtKind::ExprStmt || !s->value) return;
            const auto& e = *s->value;
            if (e.kind != ExprKind::Assign || e.left->kind != ExprKind::Var) return;
            auto dst = ekspresiBulat(*e.left, loop);
            auto src = ekspresiBulat(*e.right, loop);
            if (e.name != "=" && e.name != "+=" && e.name != "-=" && e.name != "*=") return;
            if (e.name != "=") src = aritmetikaBulat(dst, e.name.substr(0, 1), src);
            if (dst.empty() || src.empty()) return;
            loop.writes.insert(lookupVar(e.left->name));
            body << ind() << "        " << dst << " = " << src << ";\n";
        }
        out_ << ind() << "if (true";
        for (const auto& [cell, local] : loop.locals) {
            out_ << " && " << cell << "->defined && " << cell << "->v.t == mhd_rt::VT::Int";
            if (loop.writes.count(cell)) out_ << " && !" << cell << "->isConst";
        }
        out_ << ") {\n";
        for (const auto& [cell, local] : loop.locals)
            out_ << ind() << "    long long " << local << " = " << cell << "->v.i;\n";
        out_ << ind() << "    while (" << kiri << " " << cond.name << " " << kanan << ") {\n"
             << body.str() << ind() << "    }\n";
        for (const auto& cell : loop.writes)
            out_ << ind() << "    " << cell << "->v.i = " << loop.locals.at(cell) << ";\n";
        out_ << ind() << "} else ";
    }

    // Parser telah membatasi isi blok ini ke ekspresi literal. Gunakan
    // evaluator yang sama dengan run, lalu tanam hasilnya ke program.
    Program programKonstan_;
    std::unique_ptr<VM> vmKonstan_;
    std::string emitKonstan(const Expr& e) {
        if (e.kind == ExprKind::ListLit) {
            std::string s = "mhd_rt::Value::listOf({";
            for (const auto& item : e.args) s += emitKonstan(*item) + ",";
            return s + "})";
        }
        if (e.kind == ExprKind::StrLit) return emitExpr(e);
        if (!vmKonstan_) vmKonstan_ = std::make_unique<VM>(programKonstan_);
        auto v = vmKonstan_->evalExpr(e, vmKonstan_->globalEnv);
        Expr hasil;
        switch (v.t) {
            case VT::Int: hasil.kind = ExprKind::NumInt; hasil.i = v.i; break;
            case VT::Float:
                if (!std::isfinite(v.d)) throw RuntimeError2("Angka kompilasi tidak hingga", e.line);
                hasil.kind = ExprKind::NumFloat; hasil.d = v.d; break;
            case VT::Bool: hasil.kind = ExprKind::BoolLit; hasil.b = v.b; break;
            case VT::Null: hasil.kind = ExprKind::NullLit; break;
            default: throw NeedsPythonFallback("tipe nilai blok kompilasi");
        }
        return emitExpr(hasil);
    }

    void emitStmt(const Stmt& st) {
        switch (st.kind) {
            case StmtKind::Let:
            case StmtKind::Const: {
                // Evaluasi RHS DULU sebelum menambah variabel ke scope blok saat ini
                // sehingga `buat x = 10; jika benar { tulis x; buat x = 20 }` bekerja 100%!
                std::string valExpr = st.compileTime ? emitKonstan(*st.value) :
                    st.value ? emitExpr(*st.value) : "mhd_rt::Value::null()";
                std::string tmpVal = fresh("_lv_");
                out_ << ind() << "mhd_rt::Value " << tmpVal << " = " << valExpr << ";\n";
                std::string declClsVar;
                if (!st.typeName.empty()) {
                    declClsVar = fresh("_tcls_");
                    out_ << ind() << "auto " << declClsVar << " = "
                         << emitClassTargetExpr(st.typeName, st.line) << ";\n";
                    out_ << ind() << "mhd_rt::check_type(" << tmpVal << ", "
                         << cpp_str_lit(st.typeName) << ", " << declClsVar << ", " << st.line << ");\n";
                }
                std::string existing = lookupInTop(st.name);
                if (!existing.empty()) {
                    out_ << ind() << "mhd_rt::decl_cell(" << existing << ", " << tmpVal << ", "
                         << (st.isConst ? "true" : "false") << ", " << cpp_str_lit(st.name)
                         << ", " << st.line << ", " << cpp_str_lit(st.typeName) << ", "
                         << (declClsVar.empty() ? "nullptr" : declClsVar) << ");\n";
                } else {
                    std::string cpp = defineVar(st.name);
                    out_ << ind() << "mhd_rt::CellP " << cpp << " = mhd_rt::mk_cell(" << tmpVal << ", "
                         << (st.isConst ? "true" : "false") << ", " << cpp_str_lit(st.typeName) << ", "
                         << (declClsVar.empty() ? "nullptr" : declClsVar) << ");\n";
                }
                break;
            }
            case StmtKind::ExprStmt:
                if (st.value) out_ << ind() << "(void)(" << emitExpr(*st.value) << ");\n";
                break;
            case StmtKind::Block:
                out_ << ind() << "{\n";
                ++indent_;
                scopes_.push_back({});
                emitBlockBody(st.body, false);
                scopes_.pop_back();
                --indent_;
                out_ << ind() << "}\n";
                break;
            case StmtKind::If:
                out_ << ind() << "if (mhd_rt::is_truthy(" << emitExpr(*st.value) << ")) {\n";
                ++indent_;
                scopes_.push_back({});
                emitBlockBody(st.body, false);
                scopes_.pop_back();
                --indent_;
                out_ << ind() << "}";
                if (!st.elseBody.empty()) {
                    out_ << " else {\n";
                    ++indent_;
                    scopes_.push_back({});
                    emitBlockBody(st.elseBody, false);
                    scopes_.pop_back();
                    --indent_;
                    out_ << ind() << "}";
                }
                out_ << "\n";
                break;
            case StmtKind::While:
                cobaLoopBulat(st);
                out_ << ind() << "while (mhd_rt::is_truthy(" << emitExpr(*st.value) << ")) {\n";
                ++indent_;
                out_ << ind() << "try {\n";
                ++indent_;
                scopes_.push_back({});
                emitBlockBody(st.body, false);
                scopes_.pop_back();
                --indent_;
                out_ << ind() << "} catch (const mhd_rt::ContSig&) { continue; } catch (const mhd_rt::BrkSig&) { break; }\n";
                --indent_;
                out_ << ind() << "}\n";
                break;
            case StmtKind::Repeat: {
                std::string nVar = fresh("_rep_");
                std::string kVar = fresh("_rk_");
                out_ << ind() << "{\n";
                ++indent_;
                out_ << ind() << "long long " << nVar << " = mhd_rt::to_int_num(" << emitExpr(*st.value) << ", " << st.line << ");\n";
                out_ << ind() << "if (" << nVar << " < 0) throw mhd_rt::RuntimeErr(\"'ulangi' butuh jumlah >= 0\", " << st.line << ");\n";
                out_ << ind() << "for (long long " << kVar << " = 0; " << kVar << " < " << nVar << "; ++" << kVar << ") {\n";
                ++indent_;
                out_ << ind() << "try {\n";
                ++indent_;
                scopes_.push_back({});
                emitBlockBody(st.body, false);
                scopes_.pop_back();
                --indent_;
                out_ << ind() << "} catch (const mhd_rt::ContSig&) { continue; } catch (const mhd_rt::BrkSig&) { break; }\n";
                --indent_;
                out_ << ind() << "}\n";
                --indent_;
                out_ << ind() << "}\n";
                break;
            }
            case StmtKind::ForRange: {
                std::string sV = fresh("_rs_"), eV = fresh("_re_"), stV = fresh("_rst_"), curV = fresh("_rc_");
                out_ << ind() << "{\n";
                ++indent_;
                out_ << ind() << "long long " << sV << " = mhd_rt::to_int_num(" << emitExpr(*st.value) << ", " << st.line << ");\n";
                out_ << ind() << "long long " << eV << " = mhd_rt::to_int_num(" << emitExpr(*st.rangeEnd) << ", " << st.line << ");\n";
                if (st.rangeStep) {
                    out_ << ind() << "long long " << stV << " = mhd_rt::to_int_num(" << emitExpr(*st.rangeStep) << ", " << st.line << ");\n";
                    out_ << ind() << "if (" << stV << " == 0) throw mhd_rt::RuntimeErr(\"'langkah' pada perulangan tidak boleh 0\", " << st.line << ");\n";
                } else {
                    out_ << ind() << "long long " << stV << " = (" << sV << " <= " << eV << ") ? 1LL : -1LL;\n";
                }
                out_ << ind() << "for (long long " << curV << " = " << sV << "; (" << stV << " > 0 ? "
                     << curV << " <= " << eV << " : " << curV << " >= " << eV << "); " << curV << " += " << stV << ") {\n";
                ++indent_;
                scopes_.push_back({});
                std::string loopVar = defineVar(st.name);
                out_ << ind() << "mhd_rt::CellP " << loopVar << " = mhd_rt::mk_cell(mhd_rt::Value::integer(" << curV << "), false);\n";
                out_ << ind() << "try {\n";
                ++indent_;
                scopes_.push_back({});
                emitBlockBody(st.body, false);
                scopes_.pop_back();
                --indent_;
                out_ << ind() << "} catch (const mhd_rt::ContSig&) { continue; } catch (const mhd_rt::BrkSig&) { break; }\n";
                scopes_.pop_back();
                --indent_;
                out_ << ind() << "}\n";
                --indent_;
                out_ << ind() << "}\n";
                break;
            }
            case StmtKind::ForIn: {
                std::string itV = fresh("_iter_"), itemsV = fresh("_items_"), elV = fresh("_el_");
                out_ << ind() << "{\n";
                ++indent_;
                out_ << ind() << "mhd_rt::Value " << itV << " = " << emitExpr(*st.value) << ";\n";
                out_ << ind() << "mhd_rt::ValueList " << itemsV << ";\n";
                out_ << ind() << "if (" << itV << ".t == mhd_rt::VT::List) " << itemsV << " = *" << itV << ".list;\n";
                out_ << ind() << "else if (" << itV << ".t == mhd_rt::VT::Map) { for (const auto& _kv : *" << itV
                     << ".map) " << itemsV << ".push_back(mhd_rt::Value::str(_kv.first)); }\n";
                out_ << ind() << "else if (" << itV << ".t == mhd_rt::VT::Str) { for (const auto& _ch : mhd_rt::split_utf8("
                     << itV << ".s)) " << itemsV << ".push_back(mhd_rt::Value::str(_ch)); }\n";
                out_ << ind() << "else throw mhd_rt::RuntimeErr(\"Tidak dapat mengiterasi tipe \" + mhd_rt::type_name("
                     << itV << "), " << st.line << ");\n";
                out_ << ind() << "for (const auto& " << elV << " : " << itemsV << ") {\n";
                ++indent_;
                scopes_.push_back({});
                std::string loopVar = defineVar(st.name);
                out_ << ind() << "mhd_rt::CellP " << loopVar << " = mhd_rt::mk_cell(" << elV << ", false);\n";
                out_ << ind() << "try {\n";
                ++indent_;
                scopes_.push_back({});
                emitBlockBody(st.body, false);
                scopes_.pop_back();
                --indent_;
                out_ << ind() << "} catch (const mhd_rt::ContSig&) { continue; } catch (const mhd_rt::BrkSig&) { break; }\n";
                scopes_.pop_back();
                --indent_;
                out_ << ind() << "}\n";
                --indent_;
                out_ << ind() << "}\n";
                break;
            }
            case StmtKind::ForC: {
                std::string firstV = fresh("_fc_");
                out_ << ind() << "{\n";
                ++indent_;
                scopes_.push_back({});
                if (st.forInit) emitStmt(*st.forInit);
                out_ << ind() << "for (bool " << firstV << " = true; ; " << firstV << " = false) {\n";
                ++indent_;
                if (st.forStep) out_ << ind() << "if (!" << firstV << ") { (void)(" << emitExpr(*st.forStep) << "); }\n";
                if (st.value) out_ << ind() << "if (!mhd_rt::is_truthy(" << emitExpr(*st.value) << ")) break;\n";
                out_ << ind() << "try {\n";
                ++indent_;
                scopes_.push_back({});
                emitBlockBody(st.body, false);
                scopes_.pop_back();
                --indent_;
                out_ << ind() << "} catch (const mhd_rt::ContSig&) { continue; } catch (const mhd_rt::BrkSig&) { break; }\n";
                --indent_;
                out_ << ind() << "}\n";
                scopes_.pop_back();
                --indent_;
                out_ << ind() << "}\n";
                break;
            }
            case StmtKind::Try: {
                std::string errV = fresh("_err_");
                out_ << ind() << "try {\n";
                ++indent_;
                scopes_.push_back({});
                emitBlockBody(st.body, false);
                scopes_.pop_back();
                --indent_;
                out_ << ind() << "} catch (const mhd_rt::RuntimeErr& " << errV << ") {\n";
                ++indent_;
                scopes_.push_back({});
                if (!st.name.empty()) {
                    std::string cv = defineVar(st.name);
                    out_ << ind() << "mhd_rt::CellP " << cv << " = mhd_rt::mk_cell(mhd_rt::Value::str("
                         << errV << ".message + \" (baris \" + std::to_string(" << errV
                         << ".line) + \", kolom \" + std::to_string(" << errV << ".col) + \")\"), false);\n";
                } else {
                    out_ << ind() << "(void)" << errV << ";\n";
                }
                emitBlockBody(st.elseBody, false);
                scopes_.pop_back();
                --indent_;
                out_ << ind() << "}\n";
                break;
            }
            case StmtKind::Return: {
                std::string val = st.value ? emitExpr(*st.value) : "mhd_rt::Value::null()";
                if (matchDepth_ > 0) out_ << ind() << "throw mhd_rt::RetSig{" << val << "};\n";
                else out_ << ind() << "return " << val << ";\n";
                break;
            }
            case StmtKind::Break:
                if (matchDepth_ > 0) out_ << ind() << "throw mhd_rt::BrkSig{};\n";
                else out_ << ind() << "break;\n";
                break;
            case StmtKind::Continue:
                if (matchDepth_ > 0) out_ << ind() << "throw mhd_rt::ContSig{};\n";
                else out_ << ind() << "continue;\n";
                break;
            case StmtKind::FnDecl:
                emitFnDecl(st);
                break;
            case StmtKind::ClassDecl:
                emitClassDecl(st);
                break;
            case StmtKind::Namespace: {
                auto module = fresh("ns_");
                out_ << ind() << "auto " << module << " = std::make_shared<mhd_rt::Mod>();\n";
                out_ << ind() << module << "->name = " << cpp_str_lit(st.name) << ";\n";
                scopes_.push_back({});
                emitBlockBody(st.body);
                for (const auto& [name, cell] : scopes_.back().vars)
                    out_ << ind() << module << "->fields[" << cpp_str_lit(name) << "] = " << cell << ";\n";
                scopes_.pop_back();
                auto cell = lookupInTop(st.name);
                if (cell.empty()) {
                    cell = defineVar(st.name);
                    out_ << ind() << "auto " << cell << " = mhd_rt::mk_uninit();\n";
                }
                out_ << ind() << "mhd_rt::decl_cell(" << cell << ", mhd_rt::Value::modOf(" << module
                     << "), false, " << cpp_str_lit(st.name) << ", " << st.line << ");\n";
                break;
            }
            case StmtKind::Import: {
                std::string alias = importAliasOf(st);
                std::string defName = path_to_u8(u8path_mohede(st.importPath).stem());
                std::string fnName = ensureModuleCompiled(st);
                std::string existing = lookupInTop(alias);
                if (!existing.empty()) {
                    out_ << ind() << "mhd_rt::decl_cell(" << existing << ", " << fnName << "("
                         << cpp_str_lit(defName) << "), false, " << cpp_str_lit(alias) << ", " << st.line << ");\n";
                } else {
                    std::string cpp = defineVar(alias);
                    out_ << ind() << "mhd_rt::CellP " << cpp << " = mhd_rt::mk_cell(" << fnName << "("
                         << cpp_str_lit(defName) << "), false);\n";
                }
                break;
            }
        }
    }

    std::string emitExpr(const Expr& e) {
        if (e.kind == ExprKind::Var && e.name=="Jendela") butuhGUI_ = true;
        if (e.kind == ExprKind::Var && (e.name == "Akal" || e.name == "Layanan")) butuhJaringan_ = true;
        switch (e.kind) {
            case ExprKind::NumInt:
                if (e.hasHighBit) {
                    throw NeedsPythonFallback(
                        "literal bulat unsigned > INT64_MAX (memerlukan interpreter Python atau profil inti)");
                }
                if (e.i == std::numeric_limits<long long>::min())
                    return "mhd_rt::Value::integer((-9223372036854775807LL - 1LL))";
                return "mhd_rt::Value::integer(" + std::to_string(e.i) + "LL)";
            case ExprKind::NumFloat:
                return "mhd_rt::Value::floating(" + cpp_double_lit(e.d) + ")";
            case ExprKind::BoolLit:
                return e.b ? "mhd_rt::Value::boolean(true)" : "mhd_rt::Value::boolean(false)";
            case ExprKind::NullLit:
                return "mhd_rt::Value::null()";
            case ExprKind::StrLit: {
                if (e.parts.empty()) return "mhd_rt::Value::str(\"\")";
                if (e.parts.size() == 1 && !e.parts[0].isExpr) {
                    return "mhd_rt::Value::str(" + cpp_str_lit(e.parts[0].text) + ")";
                }
                std::ostringstream ss;
                ss << "[&]() -> mhd_rt::Value { std::string _s;";
                for (const auto& p : e.parts) {
                    if (!p.isExpr) ss << " _s += " << cpp_str_lit(p.text) << ";";
                    else ss << " _s += mhd_rt::to_str(" << emitExpr(*p.expr) << ");";
                }
                ss << " return mhd_rt::Value::str(_s); }()";
                return ss.str();
            }
            case ExprKind::Var: {
                std::string loc = lookupVar(e.name);
                if (!loc.empty()) {
                    return "mhd_rt::get_cell(" + loc + ", " + cpp_str_lit(e.name) + ", " +
                           std::to_string(e.line) + ", " + std::to_string(e.col) + ")";
                }
                return "mhd_rt::get_cell(mhd_rt::G().get(" + cpp_str_lit(e.name) + "), " +
                       cpp_str_lit(e.name) + ", " + std::to_string(e.line) + ", " + std::to_string(e.col) + ")";
            }
            case ExprKind::ListLit: {
                std::ostringstream ss;
                ss << "[&]() -> mhd_rt::Value { mhd_rt::ValueList _l;";
                for (const auto& item : e.args) {
                    if (item->kind == ExprKind::Spread) {
                        ss << " { mhd_rt::Value _sp = " << emitExpr(*item->left)
                           << "; if (_sp.t != mhd_rt::VT::List) throw mhd_rt::RuntimeErr(\"Spread ... butuh daftar\", "
                           << item->line << "); _l.insert(_l.end(), _sp.list->begin(), _sp.list->end()); }";
                    } else {
                        ss << " _l.push_back(" << emitExpr(*item) << ");";
                    }
                }
                ss << " return mhd_rt::Value::listOf(std::move(_l)); }()";
                return ss.str();
            }
            case ExprKind::MapLit: {
                std::ostringstream ss;
                ss << "[&]() -> mhd_rt::Value { mhd_rt::ValueMap _m;";
                for (const auto& ent : e.mapEntries) {
                    if (ent.isSpread) {
                        ss << " { mhd_rt::Value _sp = " << emitExpr(*ent.valExpr)
                           << "; if (_sp.t != mhd_rt::VT::Map) throw mhd_rt::RuntimeErr(\"Spread objek ... butuh peta\", "
                           << e.line << "); for (const auto& _kv : *_sp.map) _m.set(_kv.first, _kv.second); }";
                    } else {
                        ss << " { std::string _k = mhd_rt::to_str(" << emitExpr(*ent.keyExpr)
                           << "); mhd_rt::Value _v = " << emitExpr(*ent.valExpr)
                           << "; _m.set(_k, std::move(_v)); }";
                    }
                }
                ss << " return mhd_rt::Value::mapOf(std::move(_m)); }()";
                return ss.str();
            }
            case ExprKind::Spread:
                return emitExpr(*e.left);
            case ExprKind::Unary:
                if (e.name=="tunggu") return "fitur::tunggu<mhd_rt::Value,mhd_rt::RuntimeErr>(" + emitExpr(*e.left) + "," + std::to_string(e.line) + ")";
                if (e.name == "~") return "mhd_rt::val_bitnot(" + emitExpr(*e.left) + ", " + std::to_string(e.line) + ")";
                if (e.name == "-") return "mhd_rt::val_neg(" + emitExpr(*e.left) + ", " + std::to_string(e.line) + ")";
                if (e.name == "!") return "mhd_rt::Value::boolean(!mhd_rt::is_truthy(" + emitExpr(*e.left) + "))";
                return emitExpr(*e.left);
            case ExprKind::Binary:
                return "mhd_rt::val_bin(" + cpp_str_lit(e.name) + ", " + emitExpr(*e.left) + ", " +
                       emitExpr(*e.right) + ", " + std::to_string(e.line) + ", " + std::to_string(e.col) + ")";
            case ExprKind::Logical: {
                std::ostringstream ss;
                ss << "[&]() -> mhd_rt::Value { mhd_rt::Value _l = " << emitExpr(*e.left) << "; ";
                if (e.name == "??") {
                    ss << "return _l.t == mhd_rt::VT::Null ? " << emitExpr(*e.right) << " : _l; }()";
                } else {
                    ss << "return mhd_rt::Value::boolean(mhd_rt::is_truthy(_l) " << e.name
                       << " mhd_rt::is_truthy(" << emitExpr(*e.right) << ")); }()";
                }
                return ss.str();
            }
            case ExprKind::Ternary:
                return "(mhd_rt::is_truthy(" + emitExpr(*e.left) + ") ? (" + emitExpr(*e.right) +
                       ") : (" + emitExpr(*e.third) + "))";
            case ExprKind::Index:
                return "mhd_rt::val_index_get(" + emitExpr(*e.left) + ", " + emitExpr(*e.right) +
                       ", " + std::to_string(e.line) + ")";
            case ExprKind::Member:
                return "mhd_rt::val_member_get(" + emitExpr(*e.left) + ", " + cpp_str_lit(e.name) +
                       ", " + std::to_string(e.line) + ")";
            case ExprKind::Call: {
                std::ostringstream argsCode;
                argsCode << "[&]() -> std::vector<mhd_rt::Value> { std::vector<mhd_rt::Value> _a;";
                for (const auto& a : e.args) {
                    if (a->kind == ExprKind::Spread) {
                        argsCode << " { mhd_rt::Value _sp = " << emitExpr(*a->left)
                                 << "; if (_sp.t != mhd_rt::VT::List) throw mhd_rt::RuntimeErr(\"Spread argumen butuh daftar\", "
                                 << a->line << "); _a.insert(_a.end(), _sp.list->begin(), _sp.list->end()); }";
                    } else {
                        argsCode << " _a.push_back(" << emitExpr(*a) << ");";
                    }
                }
                argsCode << " return _a; }()";
                if (e.left->kind == ExprKind::Member) {
                    return "mhd_rt::val_method_call(" + emitExpr(*e.left->left) + ", " +
                           cpp_str_lit(e.left->name) + ", " + argsCode.str() + ", " + std::to_string(e.line) + ")";
                }
                return "mhd_rt::val_call(" + emitExpr(*e.left) + ", " + argsCode.str() + ", " +
                       std::to_string(e.line) + ")";
            }
            case ExprKind::Assign: {
                const Expr& tgt = *e.left;
                std::string rhs = emitExpr(*e.right);
                std::string binOp;
                if (e.name == "+=") binOp = "+";
                else if (e.name == "-=") binOp = "-";
                else if (e.name == "*=") binOp = "*";
                else if (e.name == "/=") binOp = "/";
                else if (e.name == "%=") binOp = "%";
                else if (e.name == "&=") binOp = "&";
                else if (e.name == "|=") binOp = "|";
                else if (e.name == "^=") binOp = "^";
                else if (e.name == "<<=") binOp = "<<";
                else if (e.name == ">>=") binOp = ">>";

                if (tgt.kind == ExprKind::Var) {
                    std::string cell = varCellExpr(tgt.name);
                    if (binOp.empty()) {
                        return "mhd_rt::set_cell(" + cell + ", " + rhs + ", " + cpp_str_lit(tgt.name) +
                               ", " + std::to_string(e.line) + ", " + std::to_string(e.col) + ")";
                    }
                    return "[&]() -> mhd_rt::Value { auto _c = " + cell + "; mhd_rt::Value _old = mhd_rt::get_cell(_c, " +
                           cpp_str_lit(tgt.name) + ", " + std::to_string(e.line) + ", " + std::to_string(e.col) +
                           "); return mhd_rt::set_cell(_c, mhd_rt::val_bin(" +
                           cpp_str_lit(binOp) + ", _old, " + rhs + ", " + std::to_string(e.line) + ", " +
                           std::to_string(e.col) + "), " + cpp_str_lit(tgt.name) + ", " +
                           std::to_string(e.line) + ", " + std::to_string(e.col) + "); }()";
                }
                if (tgt.kind == ExprKind::Index) {
                    std::ostringstream ss;
                    ss << "[&]() -> mhd_rt::Value { mhd_rt::Value _o = " << emitExpr(*tgt.left)
                       << "; mhd_rt::Value _k = " << emitExpr(*tgt.right) << "; ";
                    if (binOp.empty()) {
                        ss << "return mhd_rt::val_index_set(_o, _k, " << rhs << ", " << e.line << "); }()";
                    } else {
                        ss << "mhd_rt::Value _old = mhd_rt::val_index_get(_o, _k, " << e.line
                           << "); return mhd_rt::val_index_set(_o, _k, mhd_rt::val_bin(" << cpp_str_lit(binOp)
                           << ", _old, " << rhs << ", " << e.line << ", " << e.col << "), " << e.line << "); }()";
                    }
                    return ss.str();
                }
                if (tgt.kind == ExprKind::Member) {
                    std::ostringstream ss;
                    ss << "[&]() -> mhd_rt::Value { mhd_rt::Value _o = " << emitExpr(*tgt.left) << "; ";
                    if (binOp.empty()) {
                        ss << "return mhd_rt::val_member_set(_o, " << cpp_str_lit(tgt.name) << ", " << rhs << ", " << e.line << "); }()";
                    } else {
                        ss << "mhd_rt::Value _old = mhd_rt::val_member_get(_o, " << cpp_str_lit(tgt.name) << ", " << e.line
                           << "); return mhd_rt::val_member_set(_o, " << cpp_str_lit(tgt.name) << ", mhd_rt::val_bin("
                           << cpp_str_lit(binOp) << ", _old, " << rhs << ", " << e.line << ", " << e.col << "), " << e.line << "); }()";
                    }
                    return ss.str();
                }
                return "mhd_rt::Value::null()";
            }
            case ExprKind::Update: {
                const Expr& tgt = *e.left;
                std::string delta = (e.name == "++") ? "1LL" : "-1LL";
                std::string opLit = cpp_str_lit(e.name);
                std::string ret = e.prefix ? "_nv" : "_ov";
                if (tgt.kind == ExprKind::Var) {
                    std::string cell = varCellExpr(tgt.name);
                    return "[&]() -> mhd_rt::Value { auto _c = " + cell + "; mhd_rt::Value _ov = mhd_rt::get_cell(_c, " +
                           cpp_str_lit(tgt.name) + ", " + std::to_string(e.line) + ", " + std::to_string(e.col) +
                           "); mhd_rt::Value _nv = mhd_rt::val_inc_dec(_ov, " + delta + ", " + opLit + ", " +
                           std::to_string(e.line) + ", " + std::to_string(e.col) + "); mhd_rt::set_cell(_c, _nv, " +
                           cpp_str_lit(tgt.name) + ", " + std::to_string(e.line) + ", " + std::to_string(e.col) +
                           "); return " + ret + "; }()";
                }
                if (tgt.kind == ExprKind::Index) {
                    return "[&]() -> mhd_rt::Value { mhd_rt::Value _o = " + emitExpr(*tgt.left) +
                           "; mhd_rt::Value _k = " + emitExpr(*tgt.right) +
                           "; mhd_rt::Value _ov = mhd_rt::val_index_get(_o, _k, " + std::to_string(e.line) +
                           "); mhd_rt::Value _nv = mhd_rt::val_inc_dec(_ov, " + delta + ", " + opLit + ", " +
                           std::to_string(e.line) + ", " + std::to_string(e.col) +
                           "); mhd_rt::val_index_set(_o, _k, _nv, " + std::to_string(e.line) +
                           "); return " + ret + "; }()";
                }
                if (tgt.kind == ExprKind::Member) {
                    return "[&]() -> mhd_rt::Value { mhd_rt::Value _o = " + emitExpr(*tgt.left) +
                           "; mhd_rt::Value _ov = mhd_rt::val_member_get(_o, " + cpp_str_lit(tgt.name) + ", " +
                           std::to_string(e.line) + "); mhd_rt::Value _nv = mhd_rt::val_inc_dec(_ov, " +
                           delta + ", " + opLit + ", " + std::to_string(e.line) + ", " + std::to_string(e.col) +
                           "); mhd_rt::val_member_set(_o, " + cpp_str_lit(tgt.name) + ", _nv, " +
                           std::to_string(e.line) + "); return " + ret + "; }()";
                }
                return "mhd_rt::Value::null()";
            }
            case ExprKind::Lambda: {
                std::ostringstream saved = std::move(out_);
                out_ = std::ostringstream();
                out_ << "mhd_rt::Value::funcOf(\"<anon>\", ";
                emitFunctionBodyLambda("<anon>", e.params, e.returnType, nullptr, nullptr, e.bodyIsBlock,
                                       e.lambdaBody, e.lambdaBlock, false, "", e.line);
                out_ << ")";
                std::string code = out_.str();
                out_ = std::move(saved);
                return code;
            }
            case ExprKind::Match: {
                std::ostringstream saved = std::move(out_);
                out_ = std::ostringstream();
                ++matchDepth_;
                out_ << "[&]() -> mhd_rt::Value {\n";
                ++indent_;
                std::string subjV = fresh("_subj_");
                out_ << ind() << "mhd_rt::Value " << subjV << " = " << emitExpr(*e.left) << ";\n";
                for (const auto& arm : e.matchArms) {
                    out_ << ind() << "{\n";
                    ++indent_;
                    out_ << ind() << "bool _m = false;\n";
                    if (arm.isDefault) {
                        out_ << ind() << "_m = true;\n";
                    } else {
                        for (const auto& pat : arm.patterns) {
                            if (pat.kind == MatchPattern::Kind::Wildcard || pat.kind == MatchPattern::Kind::Bind) {
                                out_ << ind() << "_m = true;\n";
                            } else if (pat.kind == MatchPattern::Kind::Literal) {
                                out_ << ind() << "if (!_m && mhd_rt::val_eq(" << subjV << ", "
                                     << emitExpr(*pat.litExpr) << ")) _m = true;\n";
                            } else if (pat.kind == MatchPattern::Kind::Range) {
                                out_ << ind() << "if (!_m && " << subjV << ".isNumber()) {\n";
                                ++indent_;
                                out_ << ind() << "mhd_rt::Value _lo = " << emitExpr(*pat.rangeStart) << ";\n";
                                out_ << ind() << "mhd_rt::Value _hi = " << emitExpr(*pat.rangeEnd) << ";\n";
                                out_ << ind() << "if (_lo.isNumber() && _hi.isNumber() && mhd_rt::val_cmp("
                                     << subjV << ", _lo, " << pat.line << ") >= 0 && mhd_rt::val_cmp("
                                     << subjV << ", _hi, " << pat.line << ") <= 0) _m = true;\n";
                                --indent_;
                                out_ << ind() << "}\n";
                            }
                        }
                    }
                    out_ << ind() << "if (_m) {\n";
                    ++indent_;
                    scopes_.push_back({});
                    std::unordered_set<std::string> bound;
                    for (const auto& pat : arm.patterns) {
                        if (pat.kind == MatchPattern::Kind::Bind && !bound.count(pat.bindName)) {
                            bound.insert(pat.bindName);
                            std::string bv = defineVar(pat.bindName);
                            out_ << ind() << "mhd_rt::CellP " << bv << " = mhd_rt::mk_cell(" << subjV << ", false);\n";
                        }
                    }
                    if (arm.guard) {
                        out_ << ind() << "if (mhd_rt::is_truthy(" << emitExpr(*arm.guard) << ")) {\n";
                        ++indent_;
                    }
                    if (!arm.bodyIsBlock && arm.bodyExpr) {
                        out_ << ind() << "return " << emitExpr(*arm.bodyExpr) << ";\n";
                    } else {
                        predeclareHoistedFns(arm.bodyStmts);
                        bool returnedLast = false;
                        for (size_t k = 0; k < arm.bodyStmts.size(); ++k) {
                            const auto& s = arm.bodyStmts[k];
                            if (!s) continue;
                            if (k + 1 == arm.bodyStmts.size() && s->kind == StmtKind::ExprStmt && s->value) {
                                out_ << ind() << "return " << emitExpr(*s->value) << ";\n";
                                returnedLast = true;
                            } else {
                                emitStmt(*s);
                            }
                        }
                        if (!returnedLast) out_ << ind() << "return mhd_rt::Value::null();\n";
                    }
                    if (arm.guard) {
                        --indent_;
                        out_ << ind() << "}\n";
                    }
                    scopes_.pop_back();
                    --indent_;
                    out_ << ind() << "}\n";
                    --indent_;
                    out_ << ind() << "}\n";
                }
                out_ << ind() << "return mhd_rt::Value::null();\n";
                --indent_;
                out_ << ind() << "}()";
                --matchDepth_;
                std::string code = out_.str();
                out_ = std::move(saved);
                return code;
            }
        }
        return "mhd_rt::Value::null()";
    }

public:
    std::string transpile(const Program& prog, const fs::path& sourcePath) {
        std::error_code ec;
        fs::path baseDir = fs::current_path();
        if (!sourcePath.empty() && fs::exists(sourcePath, ec)) {
            baseDir = fs::weakly_canonical(sourcePath, ec).parent_path();
        }
        dirStack_.push_back(baseDir);

        scopes_.push_back({});
        indent_ = 2;
        emitBlockBody(prog.body, false);
        scopes_.pop_back();

        std::ostringstream full;
        full << "#include <map>\n#include <type_traits>\n#include <filesystem>\n#include <fstream>\n"
                "#include <vector>\n#include <cstdint>\n#include <stdexcept>\n#include <string>\n"
             << "#include <array>\n#ifdef _WIN32\n#ifndef NOMINMAX\n#define NOMINMAX\n#endif\n#include <winsock2.h>\n#include <windows.h>\n#else\n#include <fcntl.h>\n#include <unistd.h>\n#endif\n"
             << mhd_sinkron_source << "\n" << mhd_lumbung_source << "\n";
        full << "#include <set>\n#include <chrono>\n#include <cmath>\n#include <cstdlib>\n#include <future>\n#include <thread>\n#include <iostream>\n#include <iterator>\n"
                "#ifdef _WIN32\n#ifndef NOMINMAX\n#define NOMINMAX\n#endif\n#include <winsock2.h>\n#include <windows.h>\n#include <GL/gl.h>\n#endif\n"
             << mhd_fisika_source << "\n" << mhd_layar_source << "\n"
             << mhd_adegan_source << "\n" << mhd_fitur_source << "\n";
        if (butuhGUI_) full << "#define MHD_HAS_GUI\n" << mhd_ui_os << "\n" << mhd_ui_source << "\n";
        if (butuhJaringan_) {
            full << "#define MHD_HAS_JARINGAN\n#include <sstream>\n#include <algorithm>\n"
                    "#ifdef _WIN32\n#include <winhttp.h>\n#else\n#include <sys/socket.h>\n#include <netinet/in.h>\n#include <unistd.h>\n#endif\n"
                 << mhd_jaringan_source << "\n" << mhd_http_source << "\n" << mhd_akal_source << "\n";
        }
        full << emitted_runtime_header() << "\n";
        full << modDecls_.str() << "\n";
        full << modDefs_.str() << "\n";
        full << "int main() {\n";
        full << "#ifdef _WIN32\n";
        full << "    SetConsoleOutputCP(CP_UTF8);\n";
        full << "    SetConsoleCP(CP_UTF8);\n";
        full << "#endif\n";
        full << "    std::ios::sync_with_stdio(false);\n";
        full << "    try {\n";
        full << out_.str();
        full << "    } catch (const mhd_rt::RuntimeErr& e) {\n";
        full << "        std::cerr << \"Error Runtime pada baris \" << e.line << \": \" << e.message << \"\\n\";\n";
        full << "        return 1;\n";
        full << "    } catch (const std::exception& e) {\n";
        full << "        std::cerr << \"Error: \" << e.what() << \"\\n\";\n";
        full << "        return 1;\n";
        full << "    }\n";
        full << "    return 0;\n";
        full << "}\n";
        return full.str();
    }
};

struct TempBuildDirGuard {
    fs::path buildRoot;
    fs::path dir;
    ~TempBuildDirGuard() {
        std::error_code ec;
        if (!dir.empty()) fs::remove_all(dir, ec);
        if (!buildRoot.empty() && fs::is_directory(buildRoot, ec) && fs::is_empty(buildRoot, ec)) {
            fs::remove(buildRoot, ec);
        }
    }
};

} // namespace build_detail

inline void build_standalone_exe(const fs::path& sourcePath, const fs::path& outExePath) {
    if (fs::exists(outExePath) && fs::equivalent(sourcePath, outExePath)) {
        throw RuntimeError2("Tujuan build tidak boleh menimpa sumber.", 1);
    }
    std::string src = read_text_file(sourcePath);
    std::string fname = path_to_u8(sourcePath);
    Lexer lx(src, fname);
    auto prog = Parser(lx.tokenize(), fname, lx.normalizedSource()).parse();

    // Pemindaian statis pra-kompilasi: fitur Python-only jatuh ke mohede.py build
    scan_for_python_only_features(*prog, sourcePath);

    build_detail::CppEmitter emitter;
    auto cppCode = SkalarBulat{}.coba(*prog);
    const bool skalar = !cppCode.empty();
    if (!skalar) cppCode = emitter.transpile(*prog, sourcePath);

    static std::atomic<unsigned long> seq{0};
    fs::path buildRoot = fs::current_path() / ".mohede_build";
    fs::path tmpDir = buildRoot / ("native-" + std::to_string(proc_detail::current_pid()) +
                                   "-" + std::to_string(++seq));
    build_detail::TempBuildDirGuard guard{buildRoot, tmpDir};

    std::error_code ec;
    fs::create_directories(tmpDir, ec);
    if (ec) throw RuntimeError2("Gagal membuat direktori sementara build: " + path_to_u8(tmpDir), 1);

    fs::path tmpCpp = tmpDir / "main.cpp";
    {
        std::ofstream out(tmpCpp, std::ios::binary);
        if (!out) throw RuntimeError2("Gagal menulis berkas C++ sementara", 1);
        out << cppCode;
    }

    if (outExePath.has_parent_path()) {
        fs::create_directories(outExePath.parent_path(), ec);
    }

    std::vector<std::string> cmd = {
#ifdef _WIN32
        "g++", "-static",
#else
        std::getenv("CXX") ? std::getenv("CXX") : "c++",
#endif
        "-O3", "-std=c++23", "-pthread",
        "-o", path_to_u8(outExePath), path_to_u8(tmpCpp)
    };
#ifdef _WIN32
    cmd.insert(cmd.end(), {"-Wl,--stack,16777216","-lpsapi","-luser32","-lgdi32","-lopengl32","-lwinhttp","-lws2_32"});
#endif
    if (skalar) {
        // Semantik Mohede membungkus aritmetika 64-bit termasuk saat LTO.
        cmd.insert(cmd.end(), {"-fwrapv", "-flto", "-fno-exceptions", "-fno-rtti"});
    }
    int rc = proc_detail::run_subprocess(cmd);
    if (rc != 0) {
        throw RuntimeError2("Kompilasi C++23 gagal (exit code " + std::to_string(rc) +
                            "). Pastikan compiler C++23 tersedia di PATH.", 1);
    }
}

} // namespace mohede
