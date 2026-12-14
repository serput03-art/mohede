#pragma once
// =====================================================================
// mohede_checker.hpp — Pemeriksa Tipe Statis Gradual (`check --ketat`)
// Paritas penuh dengan subset inti mohede/typechecker.py:
//   - Scope-aware undefined vars, mutasi `tetap`, anotasi tipe & subkelas
//     `warisi` lintas file `impor`/`gunakan`, arity fungsi & konstruktor,
//     return-path reachability, uninitialized typed vars, exhaustiveness
//     `cocokkan`.
// =====================================================================

#include <algorithm>
#include <cctype>
#include <filesystem>
#include <iostream>
#include <memory>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

#include "mohede_ast.hpp"
#include "mohede_lexer.hpp"
#include "mohede_parser.hpp"
#include "mohede_vm.hpp"

namespace mohede {

struct TypeDiag {
    std::string message;
    int line = 1;
    int col = 1;
};

namespace checker_detail {

struct FnSig {
    std::string name;
    size_t required = 0;
    size_t maxArgs = 0;
    std::vector<std::string> paramNames;
    std::unordered_map<std::string, std::string> paramTypes;
    std::string returnType = "semua";
    std::string inferredReturnType;
};

struct ClassInfo {
    std::string name;
    std::string parentName;
    std::shared_ptr<ClassInfo> parentInfo;
    std::unordered_map<std::string, std::string> fields;
    std::unordered_map<std::string, FnSig> methods;
};

struct ModInfo {
    std::string name;
    std::unordered_map<std::string, std::string> vars;
    std::unordered_map<std::string, FnSig> funcs;
    std::unordered_map<std::string, std::shared_ptr<ClassInfo>> classes;
};

struct VarEntry {
    std::string type = "semua";
    bool isConst = false;
    bool locked = false;
};

inline bool is_numeric(const std::string& t) {
    return t == "bulat" || t == "pecahan" || t == "angka";
}

inline std::string canon_prim(const std::string& raw) {
    std::string lo = raw;
    for (char& c : lo) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    if (lo == "bulat" || lo == "int" || lo == "integer") return "bulat";
    if (lo == "pecahan" || lo == "float") return "pecahan";
    if (lo == "angka" || lo == "number") return "angka";
    if (lo == "teks" || lo == "string" || lo == "str") return "teks";
    if (lo == "logika" || lo == "bool" || lo == "boolean") return "logika";
    if (lo == "daftar" || lo == "list" || lo == "array") return "daftar";
    if (lo == "objek" || lo == "map" || lo == "dict") return "objek";
    if (lo == "kosong" || lo == "null" || lo == "nil") return "kosong";
    if (lo == "tugas" || lo == "fn" || lo == "fungsi" || lo == "function") return "tugas";
    if (lo == "semua" || lo == "any") return "semua";
    return "";
}

inline const std::unordered_map<std::string, std::string>& builtin_return_types() {
    static const std::unordered_map<std::string, std::string> M = {
        {"cetak", "kosong"}, {"tampilkan", "kosong"}, {"print", "kosong"},
        {"tulis", "kosong"}, {"ucapkan", "kosong"}, {"bilang", "kosong"},
        {"panjang", "bulat"}, {"len", "bulat"},
        {"tipe", "teks"}, {"type", "teks"}, {"tip", "teks"},
        {"teks", "teks"}, {"str", "teks"},
        {"int", "bulat"}, {"bulat", "bulat"}, {"float", "pecahan"}, {"bool", "logika"},
        {"masukan", "teks"}, {"input", "teks"}, {"tanya", "teks"},
        {"range", "daftar"}, {"rentang", "daftar"},
        {"abs", "angka"}, {"akar", "pecahan"}, {"sqrt", "pecahan"},
        {"floor", "bulat"}, {"ceil", "bulat"}, {"bulatkan", "angka"}, {"round", "angka"},
        {"pangkat", "angka"}, {"pow", "angka"},
        {"acakInt", "bulat"}, {"randint", "bulat"},
        {"acak", "pecahan"}, {"random", "pecahan"},
        {"cekTabrakan", "logika"}, {"tabrakan", "logika"},
        {"keys", "daftar"}, {"values", "daftar"}, {"contains", "logika"},
        {"upper", "teks"}, {"lower", "teks"}, {"trim", "teks"},
        {"split", "daftar"}, {"join", "teks"},
        {"assert", "kosong"}, {"memoriMB", "pecahan"}, {"memoryMB", "pecahan"},
        {"intiCPU", "bulat"}, {"cpuCount", "bulat"},
        {"adalah", "logika"}, {"isinstance", "logika"},
        {"peta", "daftar"}, {"map", "daftar"},
        {"saring", "daftar"}, {"filter", "daftar"},
        {"lipat", "semua"}, {"reduce", "semua"},
        {"min", "semua"}, {"minimum", "semua"},
        {"max", "semua"}, {"maksimum", "semua"},
        {"push", "daftar"}, {"pop", "semua"},
    };
    return M;
}

class TypeChecker {
public:
    explicit TypeChecker(const fs::path& baseDir) : baseDir_(baseDir) {}

    std::vector<TypeDiag> check(const Program& prog) {
        collectTopLevel(prog);
        for (const auto& st : prog.body) {
            if (st) checkStmt(*st);
        }
        return diags_;
    }

private:
    fs::path baseDir_;
    std::vector<TypeDiag> diags_;
    std::vector<std::unordered_map<std::string, VarEntry>> scopes_;
    std::unordered_map<std::string, FnSig> funcs_;
    std::unordered_map<std::string, std::shared_ptr<ClassInfo>> classes_;
    std::unordered_map<std::string, std::shared_ptr<ModInfo>> modules_;
    std::string currentReturnType_ = "";
    std::shared_ptr<ClassInfo> currentClass_;

    void err(const std::string& msg, int line, int col = 1) {
        diags_.push_back({msg, line, col});
    }

    static std::string dispType(const std::string& t) {
        if (t.rfind("kelas:", 0) == 0) return t.substr(6);
        if (t.rfind("kelas_ctor:", 0) == 0) return t.substr(11);
        return t;
    }

    void define(const std::string& name, const std::string& type, bool isConst, bool locked) {
        if (scopes_.empty()) scopes_.emplace_back();
        scopes_.back()[name] = {type, isConst, locked};
    }

    VarEntry* lookup(const std::string& name) {
        for (auto it = scopes_.rbegin(); it != scopes_.rend(); ++it) {
            auto f = it->find(name);
            if (f != it->end()) return &f->second;
        }
        return nullptr;
    }

    std::shared_ptr<ClassInfo> lookupClass(const std::string& name) const {
        if (name.empty()) return nullptr;
        auto dot = name.find('.');
        if (dot != std::string::npos) {
            std::string m = name.substr(0, dot), c = name.substr(dot + 1);
            auto mit = modules_.find(m);
            if (mit != modules_.end()) {
                auto cit = mit->second->classes.find(c);
                if (cit != mit->second->classes.end()) return cit->second;
            }
            return nullptr;
        }
        auto it = classes_.find(name);
        return it != classes_.end() ? it->second : nullptr;
    }

    std::string normType(const std::string& raw, int line, int col = 1) {
        if (raw.empty()) return "semua";
        std::string p = canon_prim(raw);
        if (!p.empty()) return p;
        if (lookupClass(raw)) return "kelas:" + raw;
        err("Tipe tidak dikenal: '" + raw + "'", line, col);
        return "semua";
    }

    bool isSubclass(const std::shared_ptr<ClassInfo>& sub,
                    const std::shared_ptr<ClassInfo>& target) const {
        if (!sub || !target) return false;
        auto cur = sub;
        int guard = 0;
        while (cur && guard++ < 64) {
            if (cur == target) return true;
            cur = cur->parentInfo ? cur->parentInfo : lookupClass(cur->parentName);
        }
        return false;
    }

    bool isAssignable(const std::string& target, const std::string& actual) const {
        if (target == "semua" || actual == "semua" || target == actual) return true;
        if (target == "angka" && is_numeric(actual)) return true;
        if (target == "pecahan" && actual == "bulat") return true;
        if (target.rfind("kelas:", 0) == 0 && actual.rfind("kelas:", 0) == 0) {
            auto tc = lookupClass(target.substr(6));
            auto ac = lookupClass(actual.substr(6));
            if (tc && ac) return isSubclass(ac, tc);
        }
        return false;
    }

    void collectReturnExprs(const std::vector<StmtP>& stmts, std::vector<ExprP>& out) const {
        for (const auto& st : stmts) {
            if (!st || st->kind == StmtKind::FnDecl) continue;
            if (st->kind == StmtKind::Return) { out.push_back(st->value); continue; }
            if (st->kind == StmtKind::ExprStmt && st->value &&
                st->value->kind == ExprKind::Match) {
                for (const auto& arm : st->value->matchArms) {
                    if (arm.bodyIsBlock) collectReturnExprs(arm.bodyStmts, out);
                }
            } else if (st->kind == StmtKind::If || st->kind == StmtKind::Try) {
                collectReturnExprs(st->body, out);
                collectReturnExprs(st->elseBody, out);
            } else if (st->kind == StmtKind::Block || st->kind == StmtKind::While ||
                       st->kind == StmtKind::Repeat || st->kind == StmtKind::ForIn ||
                       st->kind == StmtKind::ForRange || st->kind == StmtKind::ForC) {
                collectReturnExprs(st->body, out);
            }
        }
    }

    std::string inferUnannotatedReturn(const Stmt& fn,
                                       const std::unordered_map<std::string, std::string>& pt) const {
        if (!hasGuaranteedReturn(fn.body)) return "";
        std::vector<ExprP> rets;
        collectReturnExprs(fn.body, rets);
        if (rets.empty()) return "";
        std::string common;
        bool first = true;
        for (const auto& r : rets) {
            std::string rt = r ? quickExprType(r, pt) : "kosong";
            if (rt == "semua") return "";
            if (first) { common = rt; first = false; }
            else if (common != rt) {
                if (is_numeric(common) && is_numeric(rt)) common = "angka";
                else return "";
            }
        }
        return common == "semua" ? "" : common;
    }

    FnSig buildFnSig(const Stmt& fn) {
        FnSig sig;
        sig.name = fn.name;
        sig.maxArgs = fn.params.size();
        for (const auto& p : fn.params) {
            if (!p.defaultExpr) ++sig.required;
            sig.paramNames.push_back(p.name);
            if (!p.typeName.empty()) {
                sig.paramTypes[p.name] = normType(p.typeName, fn.line, fn.col);
            }
        }
        if (!fn.typeName.empty()) sig.returnType = normType(fn.typeName, fn.line, fn.col);
        else sig.inferredReturnType = inferUnannotatedReturn(fn, sig.paramTypes);
        return sig;
    }

    std::string quickExprType(const ExprP& e,
                              const std::unordered_map<std::string, std::string>& locals) const {
        if (!e) return "kosong";
        switch (e->kind) {
            case ExprKind::NullLit: return "kosong";
            case ExprKind::BoolLit: return "logika";
            case ExprKind::NumInt: return "bulat";
            case ExprKind::NumFloat: return "pecahan";
            case ExprKind::StrLit: return "teks";
            case ExprKind::ListLit: return "daftar";
            case ExprKind::MapLit: return "objek";
            case ExprKind::Var: {
                auto it = locals.find(e->name);
                return it != locals.end() ? it->second : "semua";
            }
            default: return "semua";
        }
    }

    void collectIniFieldsExpr(const ExprP& expr,
                              std::unordered_map<std::string, std::string>& fields,
                              const std::unordered_map<std::string, std::string>& locals) const {
        if (!expr) return;
        if (expr->kind == ExprKind::Assign &&
            expr->left && expr->left->kind == ExprKind::Member &&
            expr->left->left && expr->left->left->kind == ExprKind::Var &&
            expr->left->left->name == "ini") {
            std::string fn = expr->left->name;
            std::string inf = quickExprType(expr->right, locals);
            if (!fields.count(fn) || fields[fn] == "semua") fields[fn] = inf;
        } else if (expr->kind == ExprKind::Match) {
            for (const auto& arm : expr->matchArms) {
                if (arm.bodyIsBlock) collectIniFields(arm.bodyStmts, fields, locals);
                else collectIniFieldsExpr(arm.bodyExpr, fields, locals);
            }
        }
    }

    void collectIniFields(const std::vector<StmtP>& stmts,
                          std::unordered_map<std::string, std::string>& fields,
                          const std::unordered_map<std::string, std::string>& locals) const {
        for (const auto& st : stmts) {
            if (!st) continue;
            if (st->kind == StmtKind::ExprStmt || st->kind == StmtKind::Let || st->kind == StmtKind::Const) {
                collectIniFieldsExpr(st->value, fields, locals);
            } else if (st->kind == StmtKind::If) {
                collectIniFields(st->body, fields, locals);
                collectIniFields(st->elseBody, fields, locals);
            } else if (st->kind == StmtKind::While || st->kind == StmtKind::Repeat ||
                       st->kind == StmtKind::ForIn || st->kind == StmtKind::ForRange ||
                       st->kind == StmtKind::ForC || st->kind == StmtKind::Block) {
                collectIniFields(st->body, fields, locals);
            } else if (st->kind == StmtKind::Try) {
                collectIniFields(st->body, fields, locals);
                collectIniFields(st->elseBody, fields, locals);
            }
        }
    }

    void loadImport(const Stmt& st) {
        std::string alias = st.name.empty() ? path_to_u8(u8path_mohede(st.importPath).stem()) : st.name;
        auto mod = std::make_shared<ModInfo>();
        mod->name = alias;
        auto resolved = resolve_import_path(st.importPath, baseDir_);
        if (!resolved) {
            err("File/paket impor tidak ditemukan: '" + st.importPath + "'", st.line, st.col);
            modules_[alias] = mod;
            define(alias, "modul:" + alias, false, false);
            return;
        }
        try {
            std::string src = read_text_file(*resolved);
            Lexer lx(src, path_to_u8(*resolved));
            auto sub = Parser(lx.tokenize(), path_to_u8(*resolved), lx.normalizedSource()).parse();
            // Pass 0: class shells
            for (const auto& s : sub->body) {
                if (s && s->kind == StmtKind::ClassDecl) {
                    auto ci = std::make_shared<ClassInfo>();
                    ci->name = s->name;
                    ci->parentName = s->parentName;
                    mod->classes[s->name] = ci;
                }
            }
            // Pass 1: link parentInfo within module + populate fields/methods/funcs/vars
            for (const auto& s : sub->body) {
                if (!s) continue;
                if (s->kind == StmtKind::ClassDecl) {
                    auto ci = mod->classes[s->name];
                    if (!s->parentName.empty() && mod->classes.count(s->parentName)) {
                        ci->parentInfo = mod->classes[s->parentName];
                    }
                    for (const auto& f : s->fields) {
                        std::string ft = f->typeName.empty() ? quickExprType(f->value, {}) : canon_prim(f->typeName);
                        if (ft.empty()) ft = "kelas:" + f->typeName;
                        if (f->typeName.empty() && ft == "kosong") ft = "semua";
                        ci->fields[f->name] = ft;
                    }
                    for (const auto& m : s->methods) {
                        FnSig ms;
                        ms.name = m->name;
                        ms.maxArgs = m->params.size();
                        for (const auto& p : m->params) {
                            if (!p.defaultExpr) ++ms.required;
                            ms.paramNames.push_back(p.name);
                            if (!p.typeName.empty()) {
                                std::string pt = canon_prim(p.typeName);
                                ms.paramTypes[p.name] = pt.empty() ? ("kelas:" + p.typeName) : pt;
                            }
                        }
                        if (!m->typeName.empty()) {
                            std::string rt = canon_prim(m->typeName);
                            ms.returnType = rt.empty() ? ("kelas:" + m->typeName) : rt;
                        } else {
                            ms.inferredReturnType = inferUnannotatedReturn(*m, ms.paramTypes);
                        }
                        ci->methods[m->name] = ms;
                        collectIniFields(m->body, ci->fields, ms.paramTypes);
                    }
                } else if (s->kind == StmtKind::FnDecl) {
                    FnSig fsig;
                    fsig.name = s->name;
                    fsig.maxArgs = s->params.size();
                    for (const auto& p : s->params) {
                        if (!p.defaultExpr) ++fsig.required;
                        fsig.paramNames.push_back(p.name);
                        if (!p.typeName.empty()) {
                            std::string pt = canon_prim(p.typeName);
                            fsig.paramTypes[p.name] = pt.empty() ? ("kelas:" + p.typeName) : pt;
                        }
                    }
                    if (!s->typeName.empty()) {
                        std::string rt = canon_prim(s->typeName);
                        fsig.returnType = rt.empty() ? ("kelas:" + s->typeName) : rt;
                    } else {
                        fsig.inferredReturnType = inferUnannotatedReturn(*s, fsig.paramTypes);
                    }
                    mod->funcs[s->name] = fsig;
                } else if (s->kind == StmtKind::Let || s->kind == StmtKind::Const) {
                    std::string vt = s->typeName.empty() ? quickExprType(s->value, {}) : canon_prim(s->typeName);
                    if (vt.empty()) vt = "semua";
                    mod->vars[s->name] = vt;
                }
            }
        } catch (...) {
            // Biarkan error sintaks sub-file dilaporkan saat eksekusi
        }
        modules_[alias] = mod;
        define(alias, "modul:" + alias, false, false);
    }

    void collectTopLevel(const Program& prog) {
        scopes_.clear();
        scopes_.emplace_back();
        define("PI", "pecahan", true, false);
        define("E", "pecahan", true, false);
        for (const auto& kv : builtin_return_types()) {
            define(kv.first, "tugas", false, false);
        }
        for (const char* mod : {"Layanan", "Tampilan", "Akal", "Jendela", "Dunia3D", "Inti", "Lumbung", "Berkas", "File", "Waktu", "Time", "JSON", "Kripto", "Crypto"}) {
            define(mod, std::string("stdlib:") + mod, false, false);
        }

        for (const auto& st : prog.body) {
            if (st && st->kind == StmtKind::Import) loadImport(*st);
        }
        for (const auto& st : prog.body) {
            if (st && st->kind == StmtKind::ClassDecl) {
                auto ci = std::make_shared<ClassInfo>();
                ci->name = st->name;
                ci->parentName = st->parentName;
                classes_[st->name] = ci;
                define(st->name, "kelas_ctor:" + st->name, false, false);
            }
        }
        for (const auto& st : prog.body) {
            if (!st) continue;
            if (st->kind == StmtKind::ClassDecl) {
                auto ci = classes_[st->name];
                if (!st->parentName.empty()) {
                    ci->parentInfo = lookupClass(st->parentName);
                    if (!ci->parentInfo) {
                        err("Kelas induk '" + st->parentName + "' tidak ditemukan", st->line, st->col);
                    }
                }
                for (const auto& f : st->fields) {
                    std::string ft = f->typeName.empty() ? quickExprType(f->value, {}) : normType(f->typeName, f->line, f->col);
                    if (f->typeName.empty() && ft == "kosong") ft = "semua";
                    ci->fields[f->name] = ft;
                }
                for (const auto& m : st->methods) {
                    FnSig ms = buildFnSig(*m);
                    ci->methods[m->name] = ms;
                    collectIniFields(m->body, ci->fields, ms.paramTypes);
                }
            } else if (st->kind == StmtKind::FnDecl) {
                FnSig sig = buildFnSig(*st);
                funcs_[st->name] = sig;
                define(st->name, "tugas", false, false);
            }
        }
    }

    bool isMatchExhaustive(const Expr& m, const std::string& subjType) const {
        bool sawTrue = false, sawFalse = false;
        for (const auto& arm : m.matchArms) {
            if (arm.guard) continue;
            if (arm.isDefault) return true;
            for (const auto& pat : arm.patterns) {
                if (pat.kind == MatchPattern::Kind::Wildcard ||
                    pat.kind == MatchPattern::Kind::Bind) return true;
                if (pat.kind == MatchPattern::Kind::Literal && pat.litExpr &&
                    pat.litExpr->kind == ExprKind::BoolLit) {
                    if (pat.litExpr->b) sawTrue = true;
                    else sawFalse = true;
                }
            }
        }
        return subjType == "logika" && sawTrue && sawFalse;
    }

    bool hasGuaranteedReturn(const std::vector<StmtP>& stmts) const {
        for (const auto& st : stmts) {
            if (!st) continue;
            if (st->kind == StmtKind::Return) return true;
            if (st->kind == StmtKind::Block && hasGuaranteedReturn(st->body)) return true;
            if (st->kind == StmtKind::If && !st->elseBody.empty()) {
                if (hasGuaranteedReturn(st->body) && hasGuaranteedReturn(st->elseBody)) return true;
            }
            if (st->kind == StmtKind::Try && !st->elseBody.empty()) {
                if (hasGuaranteedReturn(st->body) && hasGuaranteedReturn(st->elseBody)) return true;
            }
            if (st->kind == StmtKind::ExprStmt && st->value &&
                st->value->kind == ExprKind::Match && isMatchExhaustive(*st->value, "semua")) {
                bool allRet = !st->value->matchArms.empty();
                for (const auto& arm : st->value->matchArms) {
                    if (!arm.bodyIsBlock || !hasGuaranteedReturn(arm.bodyStmts)) { allRet = false; break; }
                }
                if (allRet) return true;
            }
        }
        return false;
    }

    void checkMatchExhaustiveness(const Expr& m, const std::string& targetType) {
        if (targetType == "semua" || targetType == "kosong") return;
        std::string subjT = "semua";
        if (m.left && m.left->kind == ExprKind::Var) {
            if (auto* ve = lookup(m.left->name)) subjT = ve->type;
        }
        if (!isMatchExhaustive(m, subjT)) {
            err("Ekspresi 'cocokkan' belum lengkap (tambahkan cabang 'lainnya => ...' atau 'pola _ => ...') untuk target bertipe '" +
                dispType(targetType) + "'", m.line, m.col);
        }
    }

    void checkFnBody(const Stmt& fn, const FnSig& sig, const std::shared_ptr<ClassInfo>& ownerCls) {
        std::string savedRet = currentReturnType_;
        auto savedCls = currentClass_;
        currentReturnType_ = sig.returnType;
        currentClass_ = ownerCls;
        scopes_.emplace_back();
        if (ownerCls) {
            define("ini", "kelas:" + ownerCls->name, true, true);
            if (!ownerCls->parentName.empty()) define("induk", "induk:" + ownerCls->parentName, true, true);
        }
        for (const auto& p : fn.params) {
            std::string pt = sig.paramTypes.count(p.name) ? sig.paramTypes.at(p.name) : "semua";
            if (p.defaultExpr) {
                std::string dt = checkExpr(*p.defaultExpr);
                if (pt != "semua" && !isAssignable(pt, dt)) {
                    err("Nilai default parameter '" + p.name + "' tidak cocok: diharapkan " +
                        dispType(pt) + ", mendapat " + dispType(dt), p.defaultExpr->line, p.defaultExpr->col);
                }
            }
            define(p.name, pt, false, pt != "semua");
        }
        if (fn.syarat) checkExpr(*fn.syarat);
        for (const auto& st : fn.body) if (st) checkStmt(*st);
        if (sig.returnType != "semua" && sig.returnType != "kosong" && !hasGuaranteedReturn(fn.body)) {
            err("Fungsi '" + sig.name + "' mendeklarasikan kembalikan '" + dispType(sig.returnType) +
                "' tetapi tidak semua jalur mengembalikan nilai", fn.line, fn.col);
        }
        if (fn.jamin) {
            define("hasil", sig.returnType, false, false);
            checkExpr(*fn.jamin);
        }
        scopes_.pop_back();
        currentReturnType_ = savedRet;
        currentClass_ = savedCls;
    }

    void checkBlock(const std::vector<StmtP>& stmts) {
        scopes_.emplace_back();
        for (const auto& st : stmts) if (st) checkStmt(*st);
        scopes_.pop_back();
    }

    void checkStmt(const Stmt& st) {
        switch (st.kind) {
            case StmtKind::Let:
            case StmtKind::Const: {
                std::string decl = st.typeName.empty() ? "semua" : normType(st.typeName, st.line, st.col);
                bool locked = (!st.typeName.empty() && decl != "semua");
                std::string tracked = decl;
                if (st.value) {
                    if (st.value->kind == ExprKind::Match && locked) {
                        checkMatchExhaustiveness(*st.value, decl);
                    }
                    std::string vt = checkExpr(*st.value);
                    if (locked && !isAssignable(decl, vt)) {
                        err("Tipe tidak cocok untuk '" + st.name + "': diharapkan " +
                            dispType(decl) + ", mendapat " + dispType(vt), st.line, st.col);
                    } else if (!locked && vt.rfind("kelas:", 0) == 0) {
                        tracked = vt;
                    }
                } else if (locked && !isAssignable(decl, "kosong")) {
                    err("Variabel bertipe '" + dispType(decl) + "' ('" + st.name + "') harus diberi nilai awal",
                        st.line, st.col);
                }
                define(st.name, tracked, st.isConst, locked);
                break;
            }
            case StmtKind::ExprStmt:
                if (st.value) checkExpr(*st.value);
                break;
            case StmtKind::Namespace:
                checkBlock(st.body);
                define(st.name, "semua", false, false);
                break;
            case StmtKind::Block:
                checkBlock(st.body);
                break;
            case StmtKind::FnDecl: {
                FnSig sig = funcs_.count(st.name) ? funcs_[st.name] : buildFnSig(st);
                if (scopes_.size() > 1) define(st.name, "tugas", false, false);
                checkFnBody(st, sig, nullptr);
                break;
            }
            case StmtKind::ClassDecl: {
                auto ci = classes_.count(st.name) ? classes_[st.name] : std::make_shared<ClassInfo>();
                if (!classes_.count(st.name)) {
                    ci->name = st.name;
                    ci->parentName = st.parentName;
                    ci->parentInfo = lookupClass(st.parentName);
                    classes_[st.name] = ci;
                    define(st.name, "kelas_ctor:" + st.name, false, false);
                }
                for (const auto& f : st.fields) {
                    std::string ft = f->typeName.empty() ? "semua" : normType(f->typeName, f->line, f->col);
                    if (f->value) {
                        std::string vt = checkExpr(*f->value);
                        if (ft != "semua" && !isAssignable(ft, vt)) {
                            err("Tipe field '" + f->name + "' tidak cocok: diharapkan " +
                                dispType(ft) + ", mendapat " + dispType(vt), f->line, f->col);
                        }
                    } else if (ft != "semua" && !isAssignable(ft, "kosong")) {
                        err("Field '" + f->name + "' bertipe '" + dispType(ft) + "' harus diberi nilai awal",
                            f->line, f->col);
                    }
                }
                for (const auto& m : st.methods) {
                    FnSig ms = ci->methods.count(m->name) ? ci->methods[m->name] : buildFnSig(*m);
                    checkFnBody(*m, ms, ci);
                }
                break;
            }
            case StmtKind::Import:
                break;
            case StmtKind::If:
                if (st.value) checkExpr(*st.value);
                checkBlock(st.body);
                if (!st.elseBody.empty()) {
                    if (st.elseBody.size() == 1 && st.elseBody[0]->kind == StmtKind::If) checkStmt(*st.elseBody[0]);
                    else checkBlock(st.elseBody);
                }
                break;
            case StmtKind::While:
                if (st.value) checkExpr(*st.value);
                checkBlock(st.body);
                break;
            case StmtKind::Repeat: {
                std::string ct = checkExpr(*st.value);
                if (ct != "semua" && !is_numeric(ct)) {
                    err("Jumlah 'ulangi' harus angka, mendapat " + dispType(ct), st.value->line, st.value->col);
                }
                checkBlock(st.body);
                break;
            }
            case StmtKind::ForIn:
                if (st.value) checkExpr(*st.value);
                scopes_.emplace_back();
                define(st.name, "semua", false, false);
                for (const auto& s : st.body) if (s) checkStmt(*s);
                scopes_.pop_back();
                break;
            case StmtKind::ForRange: {
                std::string stT = checkExpr(*st.value);
                std::string enT = checkExpr(*st.rangeEnd);
                if (stT != "semua" && !is_numeric(stT))
                    err("Batas awal 'hitung/untuk' harus angka, mendapat " + dispType(stT), st.value->line, st.value->col);
                if (enT != "semua" && !is_numeric(enT))
                    err("Batas akhir 'hitung/untuk' harus angka, mendapat " + dispType(enT), st.rangeEnd->line, st.rangeEnd->col);
                if (st.rangeStep) {
                    std::string spT = checkExpr(*st.rangeStep);
                    if (spT != "semua" && !is_numeric(spT))
                        err("Nilai 'langkah' harus angka, mendapat " + dispType(spT), st.rangeStep->line, st.rangeStep->col);
                }
                scopes_.emplace_back();
                define(st.name, "bulat", false, false);
                for (const auto& s : st.body) if (s) checkStmt(*s);
                scopes_.pop_back();
                break;
            }
            case StmtKind::ForC:
                scopes_.emplace_back();
                if (st.forInit) checkStmt(*st.forInit);
                if (st.value) checkExpr(*st.value);
                if (st.forStep) checkExpr(*st.forStep);
                for (const auto& s : st.body) if (s) checkStmt(*s);
                scopes_.pop_back();
                break;
            case StmtKind::Try:
                checkBlock(st.body);
                scopes_.emplace_back();
                if (!st.name.empty()) define(st.name, "teks", false, false);
                for (const auto& s : st.elseBody) if (s) checkStmt(*s);
                scopes_.pop_back();
                break;
            case StmtKind::Return:
                if (st.value) {
                    if (st.value->kind == ExprKind::Match && !currentReturnType_.empty() &&
                        currentReturnType_ != "semua" && currentReturnType_ != "kosong") {
                        checkMatchExhaustiveness(*st.value, currentReturnType_);
                    }
                    std::string vt = checkExpr(*st.value);
                    if (!currentReturnType_.empty() && currentReturnType_ != "semua" &&
                        !isAssignable(currentReturnType_, vt)) {
                        err("Tipe nilai kembalikan tidak cocok: diharapkan " + dispType(currentReturnType_) +
                            ", mendapat " + dispType(vt), st.line, st.col);
                    }
                } else if (!currentReturnType_.empty() && currentReturnType_ != "semua" &&
                           currentReturnType_ != "kosong") {
                    err("Fungsi harus mengembalikan nilai bertipe '" + dispType(currentReturnType_) + "'",
                        st.line, st.col);
                }
                break;
            case StmtKind::Break:
            case StmtKind::Continue:
                break;
        }
    }

    std::string checkBinaryTypes(const std::string& op, const std::string& lt,
                                 const std::string& rt, int line, int col) {
        if (op == "==" || op == "!=" || op == "<" || op == "<=" || op == ">" || op == ">=" || op == "in")
            return "logika";
        if (op == "&" || op == "|" || op == "^" || op == "<<" || op == ">>" ||
            op == "+%" || op == "-%" || op == "*%") {
            if (lt != "semua" && lt != "bulat") {
                err("Operator '" + op + "' membutuhkan bulat, mendapat " + dispType(lt), line, col);
            }
            if (rt != "semua" && rt != "bulat") {
                err("Operator '" + op + "' membutuhkan bulat, mendapat " + dispType(rt), line, col);
            }
            return "bulat";
        }
        if (op == "+") {
            if (lt == "teks" || rt == "teks") return "teks";
            if (lt == "bulat" && rt == "bulat") return "bulat";
            if (is_numeric(lt) && is_numeric(rt)) return "pecahan";
            if (lt == "daftar" && rt == "daftar") return "daftar";
            if (lt == "semua" || rt == "semua") return "semua";
            err("Operator '+' tidak mendukung tipe " + dispType(lt) + " dan " + dispType(rt), line, col);
            return "semua";
        }
        if (op == "*") {
            if (lt == "bulat" && rt == "bulat") return "bulat";
            if (is_numeric(lt) && is_numeric(rt)) return "pecahan";
            if ((lt == "teks" && rt == "bulat") || (lt == "bulat" && rt == "teks")) return "teks";
            if ((lt == "daftar" && rt == "bulat") || (lt == "bulat" && rt == "daftar")) return "daftar";
            if (lt == "semua" || rt == "semua") return "semua";
            err("Operator '*' tidak mendukung tipe " + dispType(lt) + " dan " + dispType(rt), line, col);
            return "semua";
        }
        if (op == "-" || op == "/" || op == "%" || op == "**") {
            if (lt != "semua" && !is_numeric(lt)) {
                err("Operator '" + op + "' membutuhkan angka, mendapat " + dispType(lt), line, col);
                return "semua";
            }
            if (rt != "semua" && !is_numeric(rt)) {
                err("Operator '" + op + "' membutuhkan angka, mendapat " + dispType(rt), line, col);
                return "semua";
            }
            if (op == "/") return "pecahan";
            if (lt == "bulat" && rt == "bulat") return "bulat";
            if (is_numeric(lt) && is_numeric(rt)) return "pecahan";
            return "semua";
        }
        return "semua";
    }

    static std::string effectiveReturnType(const FnSig& sig) {
        return (sig.returnType == "semua" && !sig.inferredReturnType.empty())
            ? sig.inferredReturnType : sig.returnType;
    }

    const std::string* lookupClassField(const std::shared_ptr<ClassInfo>& ci, const std::string& fname) const {
        auto cur = ci;
        int guard = 0;
        while (cur && guard++ < 64) {
            auto it = cur->fields.find(fname);
            if (it != cur->fields.end()) return &it->second;
            cur = cur->parentInfo ? cur->parentInfo : lookupClass(cur->parentName);
        }
        return nullptr;
    }

    const FnSig* lookupClassMethod(const std::shared_ptr<ClassInfo>& ci, const std::string& mname) const {
        auto cur = ci;
        int guard = 0;
        while (cur && guard++ < 64) {
            auto it = cur->methods.find(mname);
            if (it != cur->methods.end()) return &it->second;
            cur = cur->parentInfo ? cur->parentInfo : lookupClass(cur->parentName);
        }
        return nullptr;
    }

    void checkCallArityAndArgs(const FnSig& sig, const std::vector<ExprP>& args, int line, int col) {
        if (args.size() < sig.required || args.size() > sig.maxArgs) {
            err("Fungsi '" + sig.name + "' butuh " + std::to_string(sig.required) +
                ".." + std::to_string(sig.maxArgs) + " argumen, mendapat " +
                std::to_string(args.size()), line, col);
        }
        for (size_t i = 0; i < args.size(); ++i) {
            std::string at = checkExpr(*args[i]);
            if (i < sig.paramNames.size()) {
                auto pit = sig.paramTypes.find(sig.paramNames[i]);
                if (pit != sig.paramTypes.end() && !isAssignable(pit->second, at)) {
                    err("Tipe argumen parameter '" + sig.paramNames[i] + "' tidak cocok: diharapkan " +
                        dispType(pit->second) + ", mendapat " + dispType(at), args[i]->line, args[i]->col);
                }
            }
        }
    }

    std::string checkExpr(const Expr& e) {
        switch (e.kind) {
            case ExprKind::NumInt: return "bulat";
            case ExprKind::NumFloat: return "pecahan";
            case ExprKind::BoolLit: return "logika";
            case ExprKind::NullLit: return "kosong";
            case ExprKind::StrLit:
                for (const auto& p : e.parts) if (p.isExpr && p.expr) checkExpr(*p.expr);
                return "teks";
            case ExprKind::Var: {
                if (auto* v = lookup(e.name)) return v->type;
                err("Variabel '" + e.name + "' belum dideklarasikan", e.line, e.col);
                return "semua";
            }
            case ExprKind::ListLit:
                for (const auto& a : e.args) checkExpr(*a);
                return "daftar";
            case ExprKind::MapLit:
                for (const auto& me : e.mapEntries) {
                    if (me.keyExpr) checkExpr(*me.keyExpr);
                    if (me.valExpr) checkExpr(*me.valExpr);
                }
                return "objek";
            case ExprKind::Spread:
                return checkExpr(*e.left);
            case ExprKind::Unary: {
                std::string ot = checkExpr(*e.left);
                if (e.name == "tunggu") return "semua";
                if (e.name == "!") return "logika";
                if (e.name == "~") {
                    if (ot != "semua" && ot != "bulat") {
                        err("Operator '~' membutuhkan bulat, mendapat " + dispType(ot), e.line, e.col);
                    }
                    return "bulat";
                }
                if (ot != "semua" && !is_numeric(ot)) {
                    err("Operator '" + e.name + "' membutuhkan angka, mendapat " + dispType(ot), e.line, e.col);
                }
                return ot;
            }
            case ExprKind::Logical: {
                auto lt = checkExpr(*e.left);
                auto rt = checkExpr(*e.right);
                if (e.name == "??") return lt == "kosong" ? rt : lt;
                return "logika";
            }
            case ExprKind::Ternary: {
                checkExpr(*e.left);
                std::string t1 = checkExpr(*e.right);
                std::string t2 = checkExpr(*e.third);
                return (t1 == t2) ? t1 : "semua";
            }
            case ExprKind::Binary: {
                std::string lt = checkExpr(*e.left);
                std::string rt = checkExpr(*e.right);
                return checkBinaryTypes(e.name, lt, rt, e.line, e.col);
            }
            case ExprKind::Index:
                checkExpr(*e.left);
                checkExpr(*e.right);
                return "semua";
            case ExprKind::Member: {
                std::string ot = checkExpr(*e.left);
                if (ot.rfind("modul:", 0) == 0) {
                    std::string mname = ot.substr(6);
                    auto mit = modules_.find(mname);
                    if (mit != modules_.end()) {
                        if (mit->second->classes.count(e.name)) return "kelas_ctor:" + mname + "." + e.name;
                        if (mit->second->funcs.count(e.name)) return "tugas";
                        if (mit->second->vars.count(e.name)) return mit->second->vars[e.name];
                    }
                    return "semua";
                }
                if (ot.rfind("kelas:", 0) == 0) {
                    auto ci = lookupClass(ot.substr(6));
                    if (ci) {
                        auto cur = ci;
                        int g = 0;
                        while (cur && g++ < 64) {
                            auto fit = cur->fields.find(e.name);
                            if (fit != cur->fields.end()) return fit->second;
                            if (cur->methods.count(e.name)) return "tugas";
                            cur = cur->parentInfo ? cur->parentInfo : lookupClass(cur->parentName);
                        }
                        err("Anggota '" + e.name + "' tidak ditemukan pada kelas '" + ci->name + "'", e.line, e.col);
                    }
                }
                return "semua";
            }
            case ExprKind::Assign: {
                std::string vt = checkExpr(*e.right);
                if (e.left->kind == ExprKind::Var) {
                    auto* ve = lookup(e.left->name);
                    if (!ve) {
                        err("Variabel '" + e.left->name + "' belum dideklarasikan", e.left->line, e.left->col);
                        return "semua";
                    }
                    if (ve->isConst) {
                        err("Tidak dapat mengubah konstanta '" + e.left->name + "'", e.line, e.col);
                    }
                    std::string resT = (e.name == "=")
                        ? vt
                        : checkBinaryTypes(e.name.substr(0, e.name.size() - 1), ve->type, vt, e.line, e.col);
                    if (ve->locked && !isAssignable(ve->type, resT)) {
                        err("Tipe tidak cocok pada penugasan '" + e.left->name + "': diharapkan " +
                            dispType(ve->type) + ", mendapat " + dispType(resT), e.line, e.col);
                    } else if (!ve->locked) {
                        ve->type = (resT.rfind("kelas:", 0) == 0) ? resT : "semua";
                    }
                    return resT;
                }
                if (e.left->kind == ExprKind::Member && e.name == "=") {
                    // Penulisan atribut eksternal pada objek diperbolehkan dinamis
                    checkExpr(*e.left->left);
                    return vt;
                }
                checkExpr(*e.left);
                return vt;
            }
            case ExprKind::Update: {
                std::string tt = checkExpr(*e.left);
                if (e.left->kind == ExprKind::Var) {
                    if (auto* ve = lookup(e.left->name); ve && ve->isConst) {
                        err("Tidak dapat mengubah konstanta '" + e.left->name + "'", e.line, e.col);
                    }
                }
                if (tt != "semua" && !is_numeric(tt)) {
                    err("Operator '" + e.name + "' membutuhkan angka, mendapat " + dispType(tt), e.line, e.col);
                }
                return tt;
            }
            case ExprKind::Call: {
                if (e.left->kind == ExprKind::Var) {
                    const std::string& nm = e.left->name;
                    if (classes_.count(nm)) {
                        auto ci = classes_[nm];
                        const FnSig* ctor = nullptr;
                        for (const char* cn : {"baru", "init", "constructor"}) {
                            ctor = lookupClassMethod(ci, cn);
                            if (ctor) break;
                        }
                        if (ctor) checkCallArityAndArgs(*ctor, e.args, e.line, e.col);
                        else {
                            for (const auto& a : e.args) checkExpr(*a);
                            if (!e.args.empty()) {
                                err("Kelas '" + nm + "' tidak memiliki konstruktor baru(...) tetapi diberi " +
                                    std::to_string(e.args.size()) + " argumen", e.line, e.col);
                            }
                        }
                        return "kelas:" + nm;
                    }
                    if (funcs_.count(nm)) {
                        checkCallArityAndArgs(funcs_[nm], e.args, e.line, e.col);
                        return effectiveReturnType(funcs_[nm]);
                    }
                    if (!lookup(nm)) {
                        err("Fungsi '" + nm + "' belum dideklarasikan", e.left->line, e.left->col);
                    }
                    for (const auto& a : e.args) checkExpr(*a);
                    const auto& brt = builtin_return_types();
                    auto bit = brt.find(nm);
                    return bit != brt.end() ? bit->second : "semua";
                }
                if (e.left->kind == ExprKind::Member) {
                    std::string ot = checkExpr(*e.left->left);
                    const std::string& mname = e.left->name;
                    if (ot.rfind("modul:", 0) == 0) {
                        std::string modName = ot.substr(6);
                        auto mit = modules_.find(modName);
                        if (mit != modules_.end()) {
                            if (mit->second->classes.count(mname)) {
                                auto ci = mit->second->classes[mname];
                                const FnSig* ctor = nullptr;
                                for (const char* cn : {"baru", "init", "constructor"}) {
                                    ctor = lookupClassMethod(ci, cn);
                                    if (ctor) break;
                                }
                                if (ctor) checkCallArityAndArgs(*ctor, e.args, e.line, e.col);
                                else {
                                    for (const auto& a : e.args) checkExpr(*a);
                                    if (!e.args.empty()) {
                                        err("Kelas '" + modName + "." + mname +
                                            "' tidak memiliki konstruktor baru(...) tetapi diberi " +
                                            std::to_string(e.args.size()) + " argumen", e.line, e.col);
                                    }
                                }
                                return "kelas:" + modName + "." + mname;
                            }
                            if (mit->second->funcs.count(mname)) {
                                checkCallArityAndArgs(mit->second->funcs[mname], e.args, e.line, e.col);
                                return effectiveReturnType(mit->second->funcs[mname]);
                            }
                        }
                    } else if (ot.rfind("kelas:", 0) == 0) {
                        auto ci = lookupClass(ot.substr(6));
                        if (ci) {
                            if (const FnSig* ms = lookupClassMethod(ci, mname)) {
                                checkCallArityAndArgs(*ms, e.args, e.line, e.col);
                                return effectiveReturnType(*ms);
                            }
                            if (!lookupClassField(ci, mname)) {
                                err("Metode '" + mname + "' tidak ditemukan pada kelas '" + ci->name + "'",
                                    e.left->line, e.left->col);
                            }
                        }
                    } else if (ot.rfind("induk:", 0) == 0) {
                        auto ci = lookupClass(ot.substr(6));
                        if (ci) {
                            if (const FnSig* ms = lookupClassMethod(ci, mname)) {
                                checkCallArityAndArgs(*ms, e.args, e.line, e.col);
                                return effectiveReturnType(*ms);
                            }
                            err("Metode '" + mname + "' tidak ditemukan pada kelas induk '" + ci->name + "'",
                                e.left->line, e.left->col);
                        }
                    }
                    for (const auto& a : e.args) checkExpr(*a);
                    return "semua";
                }
                checkExpr(*e.left);
                for (const auto& a : e.args) checkExpr(*a);
                return "semua";
            }
            case ExprKind::Lambda: {
                scopes_.emplace_back();
                for (const auto& p : e.params) {
                    std::string pt = p.typeName.empty() ? "semua" : normType(p.typeName, e.line, e.col);
                    if (p.defaultExpr) checkExpr(*p.defaultExpr);
                    define(p.name, pt, false, pt != "semua");
                }
                if (e.bodyIsBlock) {
                    for (const auto& s : e.lambdaBlock) if (s) checkStmt(*s);
                } else if (e.lambdaBody) {
                    checkExpr(*e.lambdaBody);
                }
                scopes_.pop_back();
                return "tugas";
            }
            case ExprKind::Match: {
                checkExpr(*e.left);
                std::string common;
                bool first = true;
                for (const auto& arm : e.matchArms) {
                    scopes_.emplace_back();
                    for (const auto& pat : arm.patterns) {
                        if (pat.kind == MatchPattern::Kind::Literal && pat.litExpr) checkExpr(*pat.litExpr);
                        else if (pat.kind == MatchPattern::Kind::Range) {
                            if (pat.rangeStart) checkExpr(*pat.rangeStart);
                            if (pat.rangeEnd) checkExpr(*pat.rangeEnd);
                        } else if (pat.kind == MatchPattern::Kind::Bind) {
                            define(pat.bindName, "semua", false, false);
                        }
                    }
                    if (arm.guard) checkExpr(*arm.guard);
                    std::string at = "kosong";
                    if (!arm.bodyIsBlock && arm.bodyExpr) {
                        at = checkExpr(*arm.bodyExpr);
                    } else {
                        for (size_t k = 0; k < arm.bodyStmts.size(); ++k) {
                            const auto& s = arm.bodyStmts[k];
                            if (k + 1 == arm.bodyStmts.size() && s && s->kind == StmtKind::ExprStmt && s->value) {
                                at = checkExpr(*s->value);
                            } else if (s) {
                                checkStmt(*s);
                            }
                        }
                    }
                    scopes_.pop_back();
                    if (first) { common = at; first = false; }
                    else if (common != at) common = "semua";
                }
                return first ? "kosong" : common;
            }
            default:
                return "semua";
        }
    }
};

} // namespace checker_detail

inline std::vector<TypeDiag> check_program_strict(const Program& prog,
                                                  const std::string& sourcePath = "") {
    fs::path baseDir = fs::current_path();
    std::error_code ec;
    if (!sourcePath.empty() && sourcePath[0] != '<') {
        fs::path sp = u8path_mohede(sourcePath);
        if (fs::exists(sp, ec)) baseDir = fs::weakly_canonical(sp, ec).parent_path();
    }
    checker_detail::TypeChecker tc(baseDir);
    return tc.check(prog);
}

} // namespace mohede
