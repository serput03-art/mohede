#pragma once
// =====================================================================
// mohede_ast.hpp — Struktur Error, Runtime Value, OOP, & Node AST v2.6.0
// =====================================================================

#include <algorithm>
#include <functional>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <map>
#include <memory>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

namespace mohede {

// ---------------------------------------------------------------------
// Diagnostik Error & Sinyal Fallback
// ---------------------------------------------------------------------
struct CompileError : std::runtime_error {
    int line = 1;
    int col = 1;
    std::string kind;
    std::string sourceLine;
    CompileError(const std::string& msg, int ln = 1, int cl = 1,
                 const std::string& k = "Error Sintaks",
                 const std::string& src = "")
        : std::runtime_error(msg), line(ln), col(cl), kind(k), sourceLine(src) {}
};

struct RuntimeError2 : std::runtime_error {
    int line = 1;
    int col = 1;
    std::string message;
    RuntimeError2(const std::string& msg, int ln = 1, int cl = 1)
        : std::runtime_error(msg), line(ln), col(cl), message(msg) {}
};

struct NeedsPythonFallback : std::runtime_error {
    std::string reason;
    explicit NeedsPythonFallback(const std::string& why)
        : std::runtime_error(why), reason(why) {}
};

inline std::string format_error(const std::string& filename,
                                const std::string& kind, int line, int col,
                                const std::string& msg,
                                const std::string& sourceLine) {
    std::ostringstream out;
    out << kind << " pada " << filename << " baris " << line << ", kolom " << col
        << ": " << msg;
    if (!sourceLine.empty()) {
        out << "\n  | " << sourceLine << "\n  | "
            << std::string(col >= 1 ? static_cast<size_t>(col - 1) : 0, ' ') << "^";
    }
    return out.str();
}

inline void strip_utf8_bom(std::string& s) {
    if (s.size() >= 3 &&
        static_cast<unsigned char>(s[0]) == 0xEF &&
        static_cast<unsigned char>(s[1]) == 0xBB &&
        static_cast<unsigned char>(s[2]) == 0xBF) {
        s.erase(0, 3);
    }
}

inline std::string normalize_newlines(const std::string& raw) {
    std::string out;
    out.reserve(raw.size());
    for (size_t i = 0; i < raw.size(); ++i) {
        if (raw[i] == '\r') {
            if (i + 1 < raw.size() && raw[i + 1] == '\n') ++i;
            out += '\n';
        } else {
            out += raw[i];
        }
    }
    return out;
}

inline std::string line_at(const std::string& src, int targetLine) {
    int cur = 1;
    size_t start = 0;
    for (size_t i = 0; i <= src.size(); ++i) {
        if (i == src.size() || src[i] == '\n') {
            if (cur == targetLine) return src.substr(start, i - start);
            ++cur;
            start = i + 1;
        }
    }
    return "";
}

// ---------------------------------------------------------------------
// Forward declarations AST & Runtime
// ---------------------------------------------------------------------
struct Expr;
struct Stmt;
struct Program;
struct Environment;
struct UserFunction;
struct ClassObj;
struct InstanceObj;
struct ModuleObj;
struct Value;
struct OrderedValueMap;

using ExprP = std::shared_ptr<Expr>;
using StmtP = std::shared_ptr<Stmt>;
using ProgramP = std::shared_ptr<Program>;
using ValueList = std::vector<Value>;
using ValueMap = OrderedValueMap;
using NativeFn = Value (*)(std::vector<Value>&, int line);

// ---------------------------------------------------------------------
// AST Nodes
// ---------------------------------------------------------------------
struct ParamSpec {
    std::string name;
    std::string typeName;   // opsional (: bulat, : teks, : Mod.Kelas, ...)
    ExprP defaultExpr;      // nullptr jika wajib
};

struct StrPart {
    bool isExpr = false;
    std::string text;
    ExprP expr;
};

struct MatchPattern {
    enum class Kind { Literal, Wildcard, Bind, Range };
    Kind kind = Kind::Wildcard;
    std::string bindName;
    ExprP litExpr;          // untuk Kind::Literal
    ExprP rangeStart;       // untuk Kind::Range
    ExprP rangeEnd;         // untuk Kind::Range
    int line = 1;
    int col = 1;
};

struct MatchArm {
    std::vector<MatchPattern> patterns;
    ExprP guard;            // nullptr jika tanpa `jika ...`
    bool isDefault = false;
    bool bodyIsBlock = false;
    ExprP bodyExpr;
    std::vector<StmtP> bodyStmts;
    int line = 1;
    int col = 1;
};

enum class ExprKind {
    NumInt, NumFloat, BoolLit, NullLit, StrLit,
    Var, ListLit, MapLit, Spread,
    Unary, Binary, Logical, Ternary,
    Call, Index, Member, Assign, Update,
    Lambda, Match
};

struct MapEntry {
    bool isSpread = false;
    ExprP keyExpr;          // nullptr jika isSpread
    ExprP valExpr;
};

struct Expr {
    ExprKind kind = ExprKind::NullLit;
    int line = 1;
    int col = 1;
    long long i = 0;
    double d = 0.0;
    bool b = false;
    bool hasHighBit = false;      // literal bulat unsigned > INT64_MAX
    bool prefix = false;          // untuk Update (++x vs x++)
    bool bodyIsBlock = false;     // untuk Lambda
    std::string name;             // Var / operator / Member / Assign op / Update op
    std::vector<StrPart> parts;   // untuk StrLit
    std::vector<ExprP> args;      // untuk ListLit / Call
    std::vector<MapEntry> mapEntries; // untuk MapLit
    ExprP left;                   // Unary / Binary / Logical / Ternary.cond / Call.callee / Index.obj / Member.obj / Assign.target / Update.target / Match.subject / Spread.expr
    ExprP right;                  // Binary / Logical / Ternary.then / Index.index / Assign.value
    ExprP third;                  // Ternary.else
    std::vector<ParamSpec> params; // Lambda
    std::string returnType;       // Lambda
    ExprP lambdaBody;             // Lambda expr body
    std::vector<StmtP> lambdaBlock; // Lambda block body
    std::vector<MatchArm> matchArms; // Match
};

enum class StmtKind {
    Let, Const, ExprStmt, If, While, Repeat, ForIn, ForC, ForRange,
    Return, Break, Continue, Try, Block, FnDecl, ClassDecl, Import, Namespace
};

struct Stmt {
    StmtKind kind = StmtKind::ExprStmt;
    int line = 1;
    int col = 1;
    bool isConst = false;
    bool asinkron = false;
    bool compileTime = false;     // deklarasi murni di blok kompilasi tingkat atas
    bool isUsePkg = false;        // true jika `gunakan`, false jika `impor`
    std::string name;             // Let/Const/ForIn/ForRange/Try.catch_var/FnDecl/ClassDecl/Import.alias
    std::string parentName;       // ClassDecl warisi Induk atau Mod.Induk
    std::string typeName;         // Let/Const/FnDecl.returnType
    std::string importPath;       // Import.path
    ExprP value;                  // Let/Const/ExprStmt/If.cond/While.cond/Repeat.count/ForIn.iter/ForC.cond/ForRange.start/Return.val
    ExprP rangeEnd;               // ForRange.end
    ExprP rangeStep;              // ForRange.step (boleh nullptr)
    StmtP forInit;                // ForC.init
    ExprP forStep;                // ForC.step
    ExprP syarat;                 // FnDecl pra-kondisi
    ExprP jamin;                  // FnDecl pasca-kondisi
    std::vector<ParamSpec> params;// FnDecl
    std::vector<StmtP> body;      // Block / If.then / While / Repeat / ForIn / ForC / ForRange / Try.body / FnDecl.body
    std::vector<StmtP> elseBody;  // If.else / Try.catch_body
    std::vector<StmtP> fields;    // ClassDecl fields (Let/Const)
    std::vector<StmtP> methods;   // ClassDecl methods (FnDecl)
};

struct Program {
    std::vector<StmtP> body;
    std::string filename;
    std::string source;
};

// ---------------------------------------------------------------------
// Runtime Value & OOP Structures
// ---------------------------------------------------------------------
enum class VT {
    Null, Int, Float, Bool, Str, List, Map, Func, Native, Class, Instance, Module, Super
};

struct Value {
    VT t = VT::Null;
    long long i = 0;
    double d = 0.0;
    bool b = false;
    std::string s;
    std::shared_ptr<ValueList> list;
    std::shared_ptr<ValueMap> map;
    std::shared_ptr<UserFunction> ufn;
    NativeFn native = nullptr;
    std::string nativeName;
    std::shared_ptr<ClassObj> cls;
    std::shared_ptr<InstanceObj> inst;
    std::shared_ptr<ModuleObj> mod;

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
        Value x; x.t = VT::List; x.list = std::make_shared<ValueList>(std::move(v));
        return x;
    }
    static Value mapOf(ValueMap v);
    static Value nativeFn(const std::string& name, NativeFn fn) {
        Value x; x.t = VT::Native; x.native = fn; x.nativeName = name;
        return x;
    }
    static Value funcOf(std::shared_ptr<UserFunction> f) {
        Value x; x.t = VT::Func; x.ufn = std::move(f);
        return x;
    }
    static Value classOf(std::shared_ptr<ClassObj> c) {
        Value x; x.t = VT::Class; x.cls = std::move(c);
        return x;
    }
    static Value instanceOf(std::shared_ptr<InstanceObj> obj) {
        Value x; x.t = VT::Instance; x.inst = std::move(obj);
        return x;
    }
    static Value moduleOf(std::shared_ptr<ModuleObj> m) {
        Value x; x.t = VT::Module; x.mod = std::move(m);
        return x;
    }
    static Value superOf(std::shared_ptr<InstanceObj> obj, std::shared_ptr<ClassObj> parentCls) {
        Value x; x.t = VT::Super; x.inst = std::move(obj); x.cls = std::move(parentCls);
        return x;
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
    Value x;
    x.t = VT::Map;
    x.map = std::make_shared<ValueMap>(std::move(v));
    return x;
}

struct Environment {
    std::unordered_map<std::string, Value> vars;
    std::unordered_map<std::string, bool> consts;
    std::unordered_map<std::string, std::string> declaredTypes;
    std::shared_ptr<Environment> parent;

    explicit Environment(std::shared_ptr<Environment> p = nullptr) : parent(std::move(p)) {}
    static std::shared_ptr<Environment> makeChild(const std::shared_ptr<Environment>& p) {
        return std::make_shared<Environment>(p);
    }
};

struct UserFunction {
    bool asinkron = false;
    std::string name;
    std::vector<ParamSpec> params;
    std::string returnType;
    ExprP syarat;
    ExprP jamin;
    bool bodyIsBlock = true;
    ExprP exprBody;
    std::vector<StmtP> bodyStmts;
    std::shared_ptr<Environment> closure;
    std::shared_ptr<ClassObj> ownerClass;   // untuk binding `induk` di method
    std::shared_ptr<InstanceObj> boundSelf; // jika sudah terikat ke instance
    ProgramP programKeepAlive;              // jaga AST tetap hidup untuk modul impor
};

struct ClassObj {
    std::string name;
    std::shared_ptr<ClassObj> parent;
    std::vector<StmtP> fields;
    std::unordered_map<std::string, std::shared_ptr<UserFunction>> methods;
    std::shared_ptr<Environment> closure;
    ProgramP programKeepAlive;

    bool isSubclassOf(const ClassObj* other) const {
        const ClassObj* cur = this;
        while (cur) {
            if (cur == other) return true;
            cur = cur->parent.get();
        }
        return false;
    }

    std::pair<std::shared_ptr<UserFunction>, std::shared_ptr<ClassObj>>
    lookupMethod(const std::string& mname, const std::shared_ptr<ClassObj>& selfPtr) const {
        auto cur = selfPtr;
        while (cur) {
            auto it = cur->methods.find(mname);
            if (it != cur->methods.end()) return {it->second, cur};
            cur = cur->parent;
        }
        return {nullptr, nullptr};
    }
};

struct InstanceObj {
    std::shared_ptr<ClassObj> cls;
    ValueMap fields;

    Value* findField(const std::string& k) {
        return fields.findPtr(k);
    }
    void setField(const std::string& k, const Value& v) {
        fields.set(k, v);
    }
};

struct ModuleObj {
    std::string name;
    std::string canonicalPath;
    std::shared_ptr<Environment> env;
    ProgramP programKeepAlive;
};

} // namespace mohede
