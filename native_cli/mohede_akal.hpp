#pragma once
// Adapter JSON yang sama untuk VM dan program mandiri.
#define MHD_AKAL(...) __VA_ARGS__ inline constexpr const char* mhd_akal_source = #__VA_ARGS__;
MHD_AKAL(
namespace akal {
inline std::string env(const char* k) {
    const char* v=std::getenv(k);
    return v?v:"";
}
inline std::string kecil(std::string s) {
    for(auto& c:s) if(c>='A' && c<='Z') c+='a'-'A';
    return s;
}
template<class V>
const V* cari(const V& v,const std::string& nama) {
    if(v.t==decltype(v.t)::Map)
        for(const auto& [k,item]:*v.map) if(k==nama) return &item;
    return nullptr;
}
template<class V>
V opsi(const V& v,const std::string& nama,const std::string& alias="") {
    if(auto p=cari(v,nama)) return *p;
    if(!alias.empty()) if(auto p=cari(v,alias)) return *p;
    return V{};
}
template<class V>
std::string teks(const V& v,std::string cadangan="") {
    return v.t==decltype(v.t)::Str && !v.s.empty() ? v.s : cadangan;
}
template<class V>
struct Skema {
    using T=decltype(V{}.t);
    std::vector<std::pair<std::string,T>> field;
    std::vector<std::string> wajib;
    explicit Skema(const V& s) {
        V props=opsi(s,"properties");
        bool lengkap=props.t==T::Map && !props.map->empty();
        if(!lengkap) props=s;
        if(props.t!=T::Map) return;
        for(const auto& [k,v]:*props.map) {
            if(!lengkap && v.t!=T::Str) continue;
            auto jenis=kecil(teks(v.t==T::Map?opsi(v,"type"):v));
            T t=T::Str;
            if(jenis=="angka"||jenis=="number"||jenis=="pecahan"||jenis=="integer"||jenis=="int"||jenis=="float") t=T::Int;
            if(jenis=="boolean"||jenis=="bool"||jenis=="logika") t=T::Bool;
            if(jenis=="array"||jenis=="list"||jenis=="daftar") t=T::List;
            if(jenis=="map"||jenis=="object"||jenis=="objek"||jenis=="peta") t=T::Map;
            field.emplace_back(k,t);
        }
        auto req=opsi(s,"required");
        if(lengkap && req.t==T::List) for(auto& k:*req.list) wajib.push_back(teks(k));
        if(wajib.empty()) for(auto& kv:field) wajib.push_back(kv.first);
    }
    bool valid(const V& data) const {
        auto nilai=[&](const std::string& k) -> const V* {
            return data.t!=T::Map && k=="_" ? &data : cari(data,k);
        };
        for(auto& k:wajib) if(!nilai(k)) return false;
        for(auto& [k,t]:field) {
            auto v=nilai(k);
            if(v && !(t==T::Int ? v->isNumber() : v->t==t)) return false;
        }
        return true;
    }
    V luring(std::string prompt) const {
        if(field.empty()) return V::str("[AI offline] Jawaban untuk: "+prompt);
        auto awal=prompt.find_first_not_of(" \t\r\n");
        if(awal==std::string::npos) prompt.clear();
        else prompt=prompt.substr(awal,prompt.find_last_not_of(" \t\r\n")-awal+1);
        size_t potong=0,huruf=0;
        for(size_t i=0;i<prompt.size();i++) if((prompt[i]&0xc0)!=0x80) {
            if(huruf==77) potong=i;
            ++huruf;
        }
        if(huruf>80) prompt=prompt.substr(0,potong)+"...";
        std::vector<std::pair<std::string,V>> isi;
        for(auto& [k,t]:field) {
            auto nama=kecil(k);
            V v;
            if(t==T::Int) v=V::integer(0);
            else if(t==T::Bool) v=V::boolean(false);
            else if(t==T::List) v=V::listOf({});
            else if(t==T::Map) v=V::mapOf({});
            else if(nama.find("ringkas")!=std::string::npos||nama.find("summar")!=std::string::npos)
                v=V::str("Ringkasan offline: "+prompt);
            else if(nama.find("judul")!=std::string::npos||nama.find("title")!=std::string::npos)
                v=V::str("Jawaban");
            else if(nama.find("nama")!=std::string::npos||nama.find("name")!=std::string::npos)
                v=V::str("pengguna");
            else v=V::str("Jawaban offline untuk: "+prompt);
            isi.emplace_back(k,v);
        }
        return V::mapOf(std::move(isi));
    }
};
template<int I,class V,class E,class Parse,class Encode>
V panggil(std::vector<V>& a,int ln,Parse parse,Encode encode) {
    using T=decltype(V{}.t);
    if constexpr (I==1) {
        if(a.size()!=2) throw E("validasi(data, skema)",ln);
        return V::boolean(Skema<V>(a[1]).valid(a[0]));
    }
    if(I==2 ? !a.empty() : (a.empty() || a[0].t!=T::Str || a.size()>(I==3?1u:2u)))
        throw E("argumen Akal tidak sesuai",ln);
    V opt=a.size()==2?a[1]:V{};
    if(opt.t!=T::Map && opt.t!=T::Null) throw E("opsi Akal harus peta",ln);
    auto base=teks(opsi(opt,"endpoint","url"),env("MOHEDE_AI_ENDPOINT"));
    auto provider=kecil(teks(opsi(opt,"penyedia","provider")));
    auto model=teks(opsi(opt,"model"),env("MOHEDE_AI_MODEL"));
    auto key=teks(opsi(opt,"apiKey","api_key"));
    if(!base.empty()) {
        provider="openai";
        if(model.empty()) model="mohede-ai";
    } else if(provider=="ollama" || !env("OLLAMA_HOST").empty()) {
        base=env("OLLAMA_HOST");
        if(base.empty()) base="http://localhost:11434";
        provider="ollama";
        if(model.empty()) model="llama3.1";
        key.clear();
    } else if(provider=="gemini" || !env("GEMINI_API_KEY").empty()) {
        provider="gemini";
        if(model.empty()) model="gemini-1.5-flash";
        if(key.empty()) key=env("GEMINI_API_KEY");
    } else if(provider=="openai" || !env("OPENAI_API_KEY").empty()) {
        base="https://api.openai.com/v1";
        provider="openai";
        if(key.empty()) key=env("OPENAI_API_KEY");
        if(model.empty()) model="gpt-4o-mini";
    } else provider="offline";
    if constexpr (I==2) return V::mapOf({{"tersedia",V::boolean(provider!="offline")},
        {"penyedia",V::str(provider)},{"provider",V::str(provider)},{"model",V::str(model)}});
    auto prompt=a[0].s;
    auto skema=opsi(opt,"skema","schema");
    if(I==3) {
        prompt="Ringkas teks berikut secara singkat:\n"+prompt;
        skema=V::mapOf({{"ringkasan",V::str("teks")}});
    }
    Skema<V> schema(skema);
    if(provider=="offline") return schema.luring(prompt);
    try {
        auto timeout=opsi(opt,"timeout","batasWaktu");
        double d=timeout.t==T::Int ? double(timeout.i) : timeout.t==T::Float ? timeout.d : 15;
        if(!(d>0 && d<=300)) throw std::runtime_error("batas waktu 0..300 detik");
        std::string pesan=prompt;
        if(!schema.field.empty()) {
            pesan+="\nBalas HANYA JSON valid dengan kunci: ";
            for(size_t i=0;i<schema.field.size();++i) pesan+=(i?", ":"")+schema.field[i].first;
            pesan+=".";
        }
        while(!base.empty() && base.back()=='/') base.pop_back();
        V msg=V::mapOf({{"role",V::str("user")},{"content",V::str(pesan)}});
        V payload=V::mapOf({{"model",V::str(model)},{"messages",V::listOf({msg})}});
        if(provider=="ollama") {
            base+="/api/chat"; payload.map->emplace_back("stream",V::boolean(false));
        } else if(provider=="gemini") {
            if(model.find_first_not_of("0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ-_.")!=std::string::npos)
                throw std::runtime_error("nama model tidak sah");
            base="https://generativelanguage.googleapis.com/v1beta/models/"+model+":generateContent";
            auto part=V::mapOf({{"text",V::str(pesan)}});
            V elemen=V::mapOf({{"parts",V::listOf({part})}});
            payload=V::mapOf({{"contents",V::listOf({elemen})}});
        } else {
            base+="/chat/completions";
            if(teks(opsi(skema,"type"))=="object")
                payload.map->emplace_back("response_format",V::mapOf({{"type",V::str("json_object")}}));
        }
        auto data=parse(jaringan::post(base,encode(payload),key,int(d*1000),provider=="gemini"));
        auto pertama=[](const V& v) {
            if(v.t!=T::List || v.list->empty()) throw std::runtime_error("respons kosong");
            return v.list->at(0);
        };
        V hasil;
        if(provider=="gemini") {
            auto konten=opsi(pertama(opsi(data,"candidates")),"content");
            hasil=opsi(pertama(opsi(konten,"parts")),"text");
        } else {
            if(provider=="openai") data=pertama(opsi(data,"choices"));
            hasil=opsi(opsi(data,"message"),"content");
        }
        if(hasil.t==T::Null) throw std::runtime_error("isi respons kosong");
        if(hasil.t==T::Str) {
            try { hasil=parse(hasil.s); }
            catch(const std::exception&) {
                if(!schema.field.empty()) {
                    auto pos=hasil.s.find('{'),akhir=hasil.s.rfind('}');
                    if(pos==std::string::npos || akhir<=pos) throw std::runtime_error("respons JSON tidak sah");
                    hasil=parse(hasil.s.substr(pos,akhir-pos+1));
                }
            }
        }
        if(!schema.valid(hasil)) throw std::runtime_error("respons tidak sesuai skema");
        return hasil;
    } catch(const std::exception& e) {
        if(opsi(opt,"ketat","strict").b) throw E(std::string("AI gagal: ")+e.what(),ln);
        return schema.luring(prompt);
    }
}
}
)
#undef MHD_AKAL
