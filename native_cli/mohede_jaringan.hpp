#pragma once
#ifdef _WIN32
#include <winsock2.h>
#include <winhttp.h>
#else
#include <sys/socket.h>
#include <netinet/in.h>
#include <unistd.h>
#endif
#define MHD_JARINGAN(...) __VA_ARGS__ inline constexpr const char* mhd_jaringan_source = #__VA_ARGS__;
#ifdef _WIN32
MHD_JARINGAN(
namespace jaringan {
using Handle = SOCKET;
using Ukuran = int;
struct Siap {
    Siap() {
        WSADATA d{};
        if(WSAStartup(MAKEWORD(2,2),&d)) throw std::runtime_error("Winsock tidak tersedia");
    }
    ~Siap(){ WSACleanup(); }
};
inline void tutup(Handle s){closesocket(s);}
inline void batas(Handle s) {
    DWORD ms=5000;
    for(int opt : {SO_RCVTIMEO,SO_SNDTIMEO})
        if(setsockopt(s,SOL_SOCKET,opt,reinterpret_cast<char*>(&ms),sizeof(ms)))
            throw std::runtime_error("gagal mengatur waktu koneksi");
}
inline int kirim(Handle s, const char* data, int n){return send(s,data,n,0);}
struct Http {
    HINTERNET h;
    explicit Http(HINTERNET v):h(v){if(!h) throw std::runtime_error("WinHTTP gagal");}
    ~Http(){WinHttpCloseHandle(h);}
};
inline std::string post(const std::string& url, const std::string& body, const std::string& key,int ms,bool gemini) {
    auto u=grafis::lebar(url);
    URL_COMPONENTS p{};
    p.dwStructSize=sizeof(p);
    p.dwHostNameLength=p.dwUrlPathLength=p.dwExtraInfoLength=p.dwUserNameLength=p.dwPasswordLength=DWORD(-1);
    if(!WinHttpCrackUrl(u.c_str(),0,0,&p) || p.dwUserNameLength || p.dwPasswordLength ||
       p.dwExtraInfoLength || !p.dwHostNameLength || url.find('\0')!=std::string::npos)
        throw std::runtime_error("endpoint AI tidak sah");
    std::wstring host(p.lpszHostName,p.dwHostNameLength), path(p.lpszUrlPath,p.dwUrlPathLength);
    bool tls=p.nScheme==INTERNET_SCHEME_HTTPS;
    if(!tls && (p.nScheme!=INTERNET_SCHEME_HTTP || (host!=L"localhost" && host!=L"127.0.0.1")))
        throw std::runtime_error("gunakan HTTPS atau loopback lokal");
    if(key.find_first_of("\r\n")!=std::string::npos || body.size()>8*1024*1024)
        throw std::runtime_error("parameter AI tidak sah");
    Http sesi(WinHttpOpen(L"Mohede/2.5",WINHTTP_ACCESS_TYPE_NO_PROXY,nullptr,nullptr,0));
    if(!WinHttpSetTimeouts(sesi.h,ms,ms,ms,ms)) throw std::runtime_error("timeout tidak sah");
    Http conn(WinHttpConnect(sesi.h,host.c_str(),p.nPort,0));
    Http req(WinHttpOpenRequest(conn.h,L"POST",path.c_str(),nullptr,nullptr,nullptr,tls?WINHTTP_FLAG_SECURE:0));
    DWORD larang=WINHTTP_DISABLE_REDIRECTS;
    if(!WinHttpSetOption(req.h,WINHTTP_OPTION_DISABLE_FEATURE,&larang,sizeof(larang)))
        throw std::runtime_error("gagal menetapkan kebijakan pengalihan");
    std::wstring header=L"Content-Type: application/json\r\n";
    if(!key.empty()) header+=(gemini?L"x-goog-api-key: ":L"Authorization: Bearer ")+grafis::lebar(key)+L"\r\n";
    if(!WinHttpSendRequest(req.h,header.c_str(),DWORD(-1),const_cast<char*>(body.data()),body.size(),body.size(),0)
       || !WinHttpReceiveResponse(req.h,nullptr)) throw std::runtime_error("permintaan AI gagal");
    DWORD status=0, panjang=sizeof(status);
    if(!WinHttpQueryHeaders(req.h,WINHTTP_QUERY_STATUS_CODE|WINHTTP_QUERY_FLAG_NUMBER,
                            nullptr,&status,&panjang,nullptr) || status<200 || status>=300)
        throw std::runtime_error("HTTP "+std::to_string(status));
    std::string hasil;
    char buf[8192];
    for(;;) {
        DWORD n=0;
        if(!WinHttpReadData(req.h,buf,sizeof(buf),&n)) throw std::runtime_error("gagal membaca respons AI");
        if(!n) return hasil;
        if(hasil.size()+n>8*1024*1024) throw std::runtime_error("respons AI terlalu besar");
        hasil.append(buf,n);
    }
}
}
)
#else
MHD_JARINGAN(
namespace jaringan {
using Handle=int;
using Ukuran=socklen_t;
struct Siap {};
inline void tutup(Handle s){close(s);}
inline void batas(Handle s){
    timeval durasi{5,0};
    for(int opt : {SO_RCVTIMEO,SO_SNDTIMEO})
        if(setsockopt(s,SOL_SOCKET,opt,&durasi,sizeof(durasi)))
            throw std::runtime_error("gagal mengatur waktu koneksi");
}
inline int kirim(Handle s,const char* data,int n){return send(s,data,n,MSG_NOSIGNAL);}
inline std::string post(const std::string&,const std::string&,const std::string&,int,bool) {
    throw std::runtime_error("provider AI daring native memerlukan Windows");
}
}
)
#endif
#undef MHD_JARINGAN

#define MHD_HTTP(...) __VA_ARGS__ inline constexpr const char* mhd_http_source = #__VA_ARGS__;
MHD_HTTP(
namespace jaringan {
struct Soket {
    Handle s;
    explicit Soket(Handle f):s(f) {
        if(s==Handle(-1)) throw std::runtime_error("koneksi gagal");
    }
    ~Soket(){tutup(s);}
    void balas(const std::string& data) {
        for(size_t i=0;i<data.size();) {
            int n=kirim(s,data.data()+i,int(std::min<size_t>(65536,data.size()-i)));
            if(n<=0) return;
            i+=n;
        }
    }
};
template<class V,class E>
V sajikan(std::vector<V>& a, int ln) {
    try {
        if(a.size()!=3 || a[0].t!=decltype(a[0].t)::Int || a[0].i<0 || a[0].i>65535 ||
           a[2].t!=decltype(a[2].t)::Int || a[2].i<0 || a[1].t!=decltype(a[1].t)::Map)
            throw std::runtime_error("sajikan(port, peta, batas)");
        std::map<std::string,std::string> rute;
        for(auto& [k,v]: *a[1].map) {
            if(k.empty() || k[0]!='/') throw std::runtime_error("jalur harus diawali /");
            rute[k]=fitur::teks(v);
        }
        [[maybe_unused]] Siap siap;
        Soket srv(socket(AF_INET,SOCK_STREAM,0));
        sockaddr_in alamat{};
        alamat.sin_family=AF_INET; alamat.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
        alamat.sin_port=htons(static_cast<unsigned short>(a[0].i));
        Ukuran len=sizeof(alamat);
        if(::bind(srv.s,reinterpret_cast<sockaddr*>(&alamat),len) || listen(srv.s,16) ||
           getsockname(srv.s,reinterpret_cast<sockaddr*>(&alamat),&len))
            throw std::runtime_error("port lokal tidak tersedia");
        std::cout<<"http://127.0.0.1:"<<ntohs(alamat.sin_port)<<std::endl;
        long long i=0;
        while(!a[2].i || i<a[2].i) {
            Soket klien(accept(srv.s,nullptr,nullptr));
            batas(klien.s);
            std::string header;
            char buf[2048];
            while(header.size()<16384 && header.find("\r\n\r\n")==std::string::npos) {
                int n=recv(klien.s,buf,sizeof(buf),0);
                if(n<=0) break;
                header.append(buf,n);
            }
            if(header.empty()) continue;
            ++i;
            std::istringstream baris(header.substr(0,header.find("\r\n")));
            std::string metode,url,versi;
            baris>>metode>>url>>versi;
            auto path=url.substr(0,url.find('?'));
            std::string status,isi;
            if(header.find("\r\n\r\n")>16384 || !versi.starts_with("HTTP/1.")) {
                status="400 Bad Request"; isi="Permintaan tidak sah";
            } else if(metode!="GET" && metode!="HEAD") {
                status="405 Method Not Allowed"; isi="Metode tidak didukung";
            } else if(!rute.count(path)) {
                status="404 Not Found"; isi="Tidak ditemukan";
            } else { status="200 OK"; isi=rute[path]; }
            klien.balas("HTTP/1.1 "+status+"\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: "+
                        std::to_string(isi.size())+"\r\nConnection: close\r\n\r\n");
            if(metode!="HEAD") klien.balas(isi);
        }
        return V::integer(i);
    } catch(const std::exception& e) {throw E(e.what(),ln);}
}
}
)
#undef MHD_HTTP
