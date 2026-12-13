#pragma once
#include "mohede_ast.hpp"
#include <map>
#include <sstream>

namespace mohede {
// Turunkan program numerik tertutup ke C++ tanpa Cell, pengalokasian heap,
// registrasi modul atau dispatch dinamis. Batalkan jika bukti tipe tak lengkap.
class SkalarBulat {
    struct Lewati {};
    std::map<std::string,std::string> vars;
    std::map<std::string,std::pair<std::string,size_t>> fungsi;
    std::ostringstream out;
    static void perlu(bool ok) { if(!ok) throw Lewati{}; }
    std::string lokal(const std::string& nama) {
        perlu(!vars.count(nama) && !fungsi.count(nama));
        auto id = "v" + std::to_string(vars.size());
        return vars[nama]=id;
    }
    std::string nilai(const ExprP& p) {
        perlu(bool(p));
        const auto& e=*p;
        if(e.kind==ExprKind::NumInt && !e.hasHighBit && e.i>=0) return std::to_string(e.i)+"LL";
        if(e.kind==ExprKind::Var && vars.count(e.name)) return vars.at(e.name);
        if(e.kind==ExprKind::Binary) {
            auto a=nilai(e.left), b=nilai(e.right);
            if(e.name=="+" || e.name=="*" || e.name=="-") return "("+a+e.name+b+")";
            if(e.name=="%" && e.right->kind==ExprKind::NumInt && e.right->i>0)
                return "sisa<"+b+">("+a+")";
        }
        if(e.kind==ExprKind::Call && e.left->kind==ExprKind::Var && fungsi.count(e.left->name)) {
            auto [nama,n]=fungsi.at(e.left->name);
            perlu(e.args.size()==n);
            auto s=nama+"(";
            for(size_t i=0;i<n;++i) s+=(i?",":"")+nilai(e.args[i]);
            return s+")";
        }
        throw Lewati{};
    }
    void langkah(const Stmt& s, bool atas) {
        perlu(!s.compileTime && !s.asinkron);
        if(s.kind==StmtKind::Let && atas && !s.isConst && s.typeName=="bulat") {
            auto v=nilai(s.value);
            out<<"I "<<lokal(s.name)<<"="<<v<<";\n";
        } else if(s.kind==StmtKind::While && atas && s.value && s.value->kind==ExprKind::Binary) {
            const auto& e=*s.value;
            perlu(e.name=="<" || e.name=="<=" || e.name==">=" || e.name==">");
            out<<"while("<<nilai(e.left)<<e.name<<nilai(e.right)<<"){\n";
            for(auto& a:s.body) langkah(*a,false);
            out<<"}\n";
        } else if(s.kind==StmtKind::ExprStmt && s.value && s.value->kind==ExprKind::Assign) {
            const auto& e=*s.value;
            perlu(e.left->kind==ExprKind::Var && (e.name=="=" || e.name=="+=" || e.name=="-=" || e.name=="*="));
            out<<nilai(e.left)<<e.name<<nilai(e.right)<<";\n";
        } else throw Lewati{};
    }
public:
    std::string coba(const Program& p) {
        try {
            perlu(p.body.size()>=2);
            out<<"#include <cstdio>\nusing I=long long;\n"
                 "template<I n> inline I sisa(I x){I r=x%n;return r<0?r+n:r;}\n";
            bool utama=false;
            for(const auto& node:p.body) {
                const auto& s=*node;
                perlu(!s.compileTime && !s.asinkron);
                if(s.kind==StmtKind::FnDecl && !utama) {
                    perlu(s.typeName=="bulat" && !s.syarat && !s.jamin && !s.body.empty() &&
                          !fungsi.count(s.name) && s.name!="tulis" && s.body.back()->kind==StmtKind::Return);
                    auto fn="f"+std::to_string(fungsi.size());
                    out<<"static inline I "<<fn<<"(";
                    for(size_t i=0;i<s.params.size();++i) {
                        const auto& a=s.params[i];
                        perlu(!a.defaultExpr && a.typeName=="bulat");
                        out<<(i?",":"")<<"I "<<lokal(a.name);
                    }
                    out<<"){\n";
                    for(size_t i=0;i+1<s.body.size();++i) langkah(*s.body[i],true);
                    out<<"return "<<nilai(s.body.back()->value)<<";}\n";
                    fungsi[s.name]={fn,s.params.size()};
                    vars.clear();
                } else {
                    perlu(!fungsi.empty() && s.kind==StmtKind::ExprStmt && s.value &&
                          s.value->kind==ExprKind::Call && s.value->left->kind==ExprKind::Var &&
                          s.value->left->name=="tulis" && s.value->args.size()==1);
                    if(!utama) out<<"int main(){\n";
                    utama=true;
                    out<<"std::printf(\"%lld\\n\","<<nilai(s.value->args.front())<<");\n";
                }
            }
            perlu(utama);
            return out.str()+"return 0;}\n";
        } catch(const Lewati&) {return {};}
    }
};
}
