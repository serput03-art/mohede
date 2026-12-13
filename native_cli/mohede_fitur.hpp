#pragma once
#include <future>
#include <cmath>
#include <set>
#include <iterator>
#include "mohede_grafis.hpp"

// Dipakai VM dan disisipkan ke sumber hasil build. Tidak ada header Mohede
// yang perlu dikirim bersama aplikasi.
#define MHD_FITUR(...) __VA_ARGS__ inline constexpr const char* mhd_fitur_source = #__VA_ARGS__;
MHD_FITUR(
namespace fitur {
inline std::string aman(const std::string& s) {
    std::string out;
    for (char c : s) {
        if (c == '<') out += "&lt;";
        else if (c == '>') out += "&gt;";
        else if (c == '&') out += "&amp;";
        else if (c == '"') out += "&quot;";
        else if (c == '\'') out += "&#x27;";
        else out += c;
    }
    return out;
}
inline std::vector<std::string> kata(const std::string& teks) {
    std::vector<std::string> hasil;
    std::string token;
    for (unsigned char c : teks) {
        if (c >= 'A' && c <= 'Z') c += 'a' - 'A';
        if ((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c >= 128) token += char(c);
        else if (!token.empty()) { hasil.push_back(token); token.clear(); }
    }
    if (!token.empty()) hasil.push_back(token);
    return hasil;
}
template<class V>
const std::string& teks(const V& v) {
    if (v.t != decltype(v.t)::Str) throw std::runtime_error("argumen wajib teks");
    return v.s;
}
template<class V>
std::string klasifikasi(const std::string& pesan, const V& data) {
    struct Kelas { size_t n = 0, total = 0; std::map<std::string, size_t> frek; };
    std::map<std::string,Kelas> kelas;
    std::set<std::string> kosakata;
    if (data.t != decltype(data.t)::List || data.list->empty())
        throw std::runtime_error("butuh contoh [label, teks]");
    for (const auto& item : *data.list) {
        if (item.t != decltype(item.t)::List || item.list->size()!=2)
            throw std::runtime_error("contoh harus [label, teks]");
        auto& k = kelas[teks(item.list->at(0))];
        ++k.n;
        for (const auto& w : kata(teks(item.list->at(1)))) {
            kosakata.insert(w); ++k.total; ++k.frek[w];
        }
    }
    auto query = kata(pesan);
    double terbaik = -INFINITY;
    std::string label;
    for (auto& [nama,k] : kelas) {
        double skor = std::log(double(k.n));
        for (const auto& w : query) if (kosakata.count(w))
            skor += std::log((1.0 + k.frek[w]) / (k.total + kosakata.size()));
        if (skor > terbaik) { terbaik = skor; label = nama; }
    }
    return label;
}
template<class V, class E>
V tunggu(const V& v, int baris) {
    if (!v.tunda) throw E("tunggu membutuhkan tugas asinkron", baris);
    try { return v.tunda(); }
    catch (const E&) { throw; }
    catch (const std::exception& e) { throw E(e.what(),baris); }
}
template<class V,class E,class F>
V mulai(F fn,int baris) {
    try {
        auto hasil = std::async(std::launch::async,std::move(fn)).share();
        V v;
        v.tunda = [hasil] {return hasil.get();};
        return v;
    } catch (const std::exception& e) {throw E(e.what(),baris);}
}
template<class V,class E,class F>
auto asinkron(F f) {
    return [f](std::vector<V>& args,int ln) -> V {
        for (const auto& a : args)
            if (a.tunda || !(a.t == decltype(a.t)::Null || a.t == decltype(a.t)::Bool ||
                           a.t == decltype(a.t)::Str || a.isNumber()))
                throw E("tugas mandiri hanya menerima argumen skalar",ln);
        return mulai<V,E>([f, salinan=args, ln]() mutable {return f(salinan, ln);},ln);
    };
}
template<class V> std::string html(const V& v) {
    using T=decltype(V{}.t);
    if(v.t==T::List) {
        std::string s;
        for(auto& x:*v.list) s+=html(x);
        return s;
    }
    if(v.t==T::Int) return std::to_string(v.i);
    return teks(v);
}
template<class V> std::string atribut(const V& o,const std::set<std::string>& lewati={}) {
    using T=decltype(V{}.t);
    if(o.t!=T::Map) throw std::runtime_error("atribut harus peta");
    static const std::map<std::string,std::string> nama={
        {"kelas","class"},{"gaya","style"},{"judul","title"},{"untuk","for"},{"tipe","type"},
        {"sumber","src"},{"tujuan","href"},{"peran","role"},{"lebar","width"},{"tinggi","height"},
        {"petunjuk","placeholder"},{"baris","rows"},{"kolom","cols"},{"labelAria","aria-label"},
        {"wajib","required"},{"nonaktif","disabled"},{"tersembunyi","hidden"},{"putarOtomatis","autoplay"},
        {"ulang","loop"},{"bisu","muted"},{"kontrol","controls"}};
    static const std::set<std::string> logika={"required","disabled","hidden","autoplay","loop","muted","playsinline","controls","open","checked","selected","readonly","multiple","autofocus"};
    std::string s;
    for(auto& [k,v]:*o.map) {
        if(lewati.count(k)||v.t==T::Null) continue;
        if((k=="atribut"||k=="attrs") && v.t==T::Map) {s+=atribut(v);continue;}
        auto n=nama.count(k)?nama.at(k):k;
        if(n.empty()||n.find_first_of("0123456789.-")==0||
           n.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_:.-")!=std::string::npos) continue;
        if(logika.count(n)) {
            if(v.t==T::Bool?v.b:v.t==T::Int?v.i!=0:!teks(v).empty()) s+=" "+n;
        } else s+=" "+n+"=\""+aman(html(v))+"\"";
    }
    return s;
}
template<int I,class V,class E> V web(std::vector<V>& a,int ln) {
    using T=decltype(V{}.t);
    try {
        if(a.empty() || a.size()>3 || (I==1 && a.size()<2)) throw std::runtime_error("jumlah argumen web salah");
        if constexpr(I==0) {
            auto n=teks(a[0]);
            auto awal=n.find_first_not_of(" \t\r\n");
            n=awal==std::string::npos?"":n.substr(awal,n.find_last_not_of(" \t\r\n")-awal+1);
            for(auto& c:n) if(c>='A'&&c<='Z') c+=32;
            if(n.empty()||n[0]<'a'||n[0]>'z'||n.find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789-")!=std::string::npos)n="div";
            std::string attrs,isi;
            if(a.size()==2 && a[1].t==T::Map) attrs=atribut(a[1]);
            else if(a.size()>=2) isi=html(a[1]);
            if(a.size()==3) attrs=atribut(a[2]);
            static const std::set<std::string> kosong={"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"};
            return V::str("<"+n+attrs+">"+(kosong.count(n)?"":isi+"</"+n+">"));
        }
        if constexpr(I==1) {
            bool raw=false;
            std::string attrs;
            if(a.size()==3) {
                attrs=atribut(a[2],{"href","tujuan","raw","isiMentah"});
                for(auto& [k,v]:*a[2].map) if((k=="raw"||k=="isiMentah") && v.b) raw=true;
            }
            return V::str("<a href=\""+aman(teks(a[1]))+"\""+attrs+">"+(raw?html(a[0]):aman(html(a[0])))+"</a>");
        }
        if constexpr(I==2) {
            std::string attrs,loading="lazy";
            if(a.size()==3) {
                attrs=atribut(a[2],{"src","sumber","alt","loading"});
                for(auto& [k,v]:*a[2].map) if(k=="loading" && v.t==T::Str && !v.s.empty()) loading=v.s;
            }
            return V::str("<img src=\""+aman(teks(a[0]))+"\" alt=\""+(a.size()>1?aman(teks(a[1])):"")+"\" loading=\""+aman(loading)+"\""+attrs+">");
        }
    }catch(const std::exception& e){throw E(e.what(),ln);}
}
template<class V>
std::vector<grafis::Bola> benda(const V& data) {
    using T=decltype(V{}.t);
    if(data.t==T::Int) return grafis::susun(data.i);
    if(data.t!=T::List || data.list->empty() || data.list->size()>64)
        throw std::runtime_error("gunakan jumlah atau daftar 1..64 bola");
    std::vector<grafis::Bola> hasil;
    for(const auto& b:*data.list) {
        if(b.t!=T::List || b.list->size()!=6)
            throw std::runtime_error("setiap bola berisi [x,y,z,vx,vy,vz]");
        double nilai[6];
        for(int i=0;i<6;++i) {
            const auto& x=b.list->at(i);
            if(!x.isNumber()) throw std::runtime_error("komponen bola harus angka");
            nilai[i]=x.t==T::Int?double(x.i):x.d;
            if(!std::isfinite(nilai[i]) || std::abs(nilai[i])>1000000)
                throw std::runtime_error("komponen bola di luar batas");
        }
        hasil.push_back({nilai[0],nilai[1],nilai[2],nilai[3],nilai[4],nilai[5]});
    }
    return hasil;
}
template<int I, class V,class E>
V panggil(std::vector<V>& a,int ln) {
    try {
        constexpr size_t jumlah[] = {1,2,2,2,1,1,4,1,1,3};
        if (a.size()!=jumlah[I]) throw std::runtime_error("jumlah argumen tidak sesuai");
        if constexpr (I==0) return V::str(aman(teks(a[0])));
        if constexpr (I==1) return V::str("<!doctype html><html lang=\"id\"><meta charset=\"utf-8\"><title>" +
                aman(teks(a[0])) + "</title><body>" + teks(a[1]) + "</body></html>");
        if constexpr (I==2) return V::str(klasifikasi(teks(a[0]),a[1]));
        if constexpr (I==3) { grafis::pesan(teks(a[0]),teks(a[1])); return V::boolean(true); }
        if constexpr (I==4) {
            double d = a[0].t==decltype(a[0].t)::Int ? double(a[0].i) : a[0].d;
            if (!a[0].isNumber() || !std::isfinite(d) || d<0 || d>86400)
                throw std::runtime_error("durasi harus 0 sampai 86400 detik");
            return mulai<V,E>([d]{std::this_thread::sleep_for(std::chrono::duration<double>(d));return V::boolean(true);},ln);
        }
        if constexpr (I==5) {
            auto nama = teks(a[0]);
            if (nama.find('\0') != std::string::npos) throw std::runtime_error("jalur tidak sah");
            return mulai<V,E>([nama]{
                std::ifstream in(std::filesystem::path(std::u8string(nama.begin(),nama.end())),std::ios::binary);
                if (!in) throw std::runtime_error("gagal membuka berkas " + nama);
                std::string s((std::istreambuf_iterator<char>(in)), {});
                if (in.bad()) throw std::runtime_error("gagal membaca berkas " + nama);
                std::string out;
                for (size_t i=0;i<s.size();++i) {
                    if (s[i]=='\r' && i+1<s.size() && s[i+1]=='\n') ++i;
                    out += s[i]=='\r' ? '\n' : s[i];
                }
                return V::str(out);
            },ln);
        }
        if constexpr (I==6 || I==9) {
            constexpr size_t j=I==6?1:0;
            if (!a[j+1].isNumber() || a[j+2].t!=decltype(a[0].t)::Int)
                throw std::runtime_error("butuh gravitasi dan jumlah langkah atau bingkai bulat");
            double g = a[j+1].t==decltype(a[0].t)::Int ? double(a[j+1].i) : a[j+1].d;
            auto n=a[j+2].i;
            auto bola=benda(a[j]);
            if constexpr(I==6) return V::integer(grafis::tampilkan(teks(a[0]),std::move(bola),g,n));
            grafis::periksa(g,n);
            for(long long i=0;i<n;++i) grafis::langkah(bola,g);
            std::vector<V> hasil;
            for(const auto& b:bola)
                hasil.push_back(V::listOf({V::floating(b.x),V::floating(b.y),V::floating(b.z),
                                           V::floating(b.vx),V::floating(b.vy),V::floating(b.vz)}));
            return V::listOf(std::move(hasil));
        }
        if constexpr (I==7) return V::str("<style>"+teks(a[0])+"</style>");
        if constexpr (I==8) return V::str("<script>"+teks(a[0])+"</script>");
    } catch (const E&) {throw;}
      catch (const std::exception& e) {throw E(e.what(),ln);}
}
}
)
#undef MHD_FITUR
