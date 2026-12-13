#pragma once
// Perintah widget diteruskan ke handle yang sama oleh VM dan program hasil build.
#define MHD_UI_OS(...) __VA_ARGS__ inline constexpr const char* mhd_ui_os = #__VA_ARGS__;
#ifdef _WIN32
MHD_UI_OS(
namespace ui {
struct Panel {
    HWND h=nullptr;
    int y=14;
    std::vector<HWND> kontrol;
    int klik=-1;
    bool selesai=false;
    static LRESULT CALLBACK proses(HWND h,UINT msg,WPARAM w,LPARAM l) {
        auto p=reinterpret_cast<Panel*>(GetWindowLongPtrW(h,GWLP_USERDATA));
        if(p && msg==WM_CLOSE) { p->selesai=true; return 0; }
        if(p && msg==WM_COMMAND && HIWORD(w)==BN_CLICKED && LOWORD(w)>=100) {
            p->klik=LOWORD(w)-100;
            return 0;
        }
        return DefWindowProcW(h,msg,w,l);
    }
    void buka(const std::string& judul,int x,int tinggi) {
        WNDCLASSW c{};
        c.lpfnWndProc=proses; c.hInstance=GetModuleHandleW(nullptr);
        c.hCursor=LoadCursorW(nullptr,MAKEINTRESOURCEW(32512));
        c.lpszClassName=L"MohedePanel";
        c.hbrBackground=reinterpret_cast<HBRUSH>(COLOR_WINDOW+1);
        if(!RegisterClassW(&c) && GetLastError()!=ERROR_CLASS_ALREADY_EXISTS)
            throw std::runtime_error("gagal membuat kelas jendela");
        h=CreateWindowW(c.lpszClassName,grafis::lebar(judul).c_str(),WS_OVERLAPPEDWINDOW,
            CW_USEDEFAULT,CW_USEDEFAULT,x,tinggi,nullptr,nullptr,c.hInstance,nullptr);
        if(!h) throw std::runtime_error("gagal membuat jendela");
        SetWindowLongPtrW(h,GWLP_USERDATA,reinterpret_cast<LONG_PTR>(this));
    }
    void judul(const std::string& s) {if(h) SetWindowTextW(h,grafis::lebar(s).c_str());}
    void tambah(const std::string& jenis,const std::string& isi) {
        if(!h) return;
        bool tombol=jenis=="tombol", label=jenis=="label", area=jenis=="area";
        DWORD gaya=WS_CHILD|WS_VISIBLE;
        if(!label) gaya|=WS_TABSTOP;
        if(!label && !tombol) gaya|=WS_BORDER|(area?(ES_MULTILINE|ES_AUTOVSCROLL|WS_VSCROLL):ES_AUTOHSCROLL);
        RECT r{}; GetClientRect(h,&r);
        int tinggi=area?100:28;
        auto w=CreateWindowW(tombol?L"BUTTON":label?L"STATIC":L"EDIT",grafis::lebar(isi).c_str(),
                gaya,14,y,r.right>36?r.right-28:8,tinggi,h,reinterpret_cast<HMENU>(100+kontrol.size()),
                GetModuleHandleW(nullptr),nullptr);
        if(!w) throw std::runtime_error("gagal membuat widget");
        SendMessageW(w,WM_SETFONT,reinterpret_cast<WPARAM>(GetStockObject(DEFAULT_GUI_FONT)),TRUE);
        kontrol.push_back(w);
        y+=tinggi+8;
    }
    std::string baca(size_t i,const std::string& nilai) {
        if(!h) return nilai;
        HWND w=kontrol.at(i);
        std::wstring s(GetWindowTextLengthW(w)+1,0);
        int n=GetWindowTextW(w,s.data(),int(s.size()));
        if(!n) return "";
        int len=WideCharToMultiByte(CP_UTF8,0,s.data(),n,nullptr,0,nullptr,nullptr);
        std::string out(len,0);
        WideCharToMultiByte(CP_UTF8,0,s.data(),n,out.data(),len,nullptr,nullptr);
        return out;
    }
    void ubah(size_t i,const std::string& nilai) {
        if(h) SetWindowTextW(kontrol.at(i),grafis::lebar(nilai).c_str());
    }
    template<class F> void tampil(F picu) {
        if(!h) return;
        bool uji=grafis::aktif("MOHEDE_UJI_GUI");
        if(uji) {
            for(auto w:kontrol) {
                wchar_t tipe[32]{};
                GetClassNameW(w,tipe,32);
                if(_wcsicmp(tipe,L"button")==0){SendMessageW(w,BM_CLICK,0,0); break;}
            }
            if(klik>=0) picu(klik);
            std::cerr<<"GUI Win32: "<<kontrol.size()<<" widget, tombol "<<klik<<"\n";
            return;
        }
        ShowWindow(h,SW_SHOW);
        MSG msg{};
        while(h && !selesai && GetMessageW(&msg,nullptr,0,0)>0) {
            if(!IsDialogMessageW(h,&msg)) {TranslateMessage(&msg);DispatchMessageW(&msg);}
            if(klik>=0) {int i=klik; klik=-1; picu(i);}
        }
        tutup();
    }
    void tutup(){if(h){DestroyWindow(h); h=nullptr;}}
    ~Panel(){tutup();}
};
}
)
#else
MHD_UI_OS(
namespace ui {
struct Panel {
    void buka(const std::string&,int,int){throw std::runtime_error("GUI native memerlukan Windows");}
    void judul(const std::string&){}
    void tambah(const std::string&,const std::string&){}
    std::string baca(size_t,const std::string& nilai){return nilai;}
    void ubah(size_t,const std::string&){}
    template<class F> void tampil(F){}
    void tutup(){}
};
}
)
#endif
#undef MHD_UI_OS

#define MHD_UI(...) __VA_ARGS__ inline constexpr const char* mhd_ui_source = #__VA_ARGS__;
MHD_UI(
namespace ui {
template<class V> struct Aplikasi {
    Panel panel;
    bool tutup=false;
    struct Widget {std::string jenis,nama,isi; V fn;};
    std::vector<Widget> daftar;
};
template<class V,class E>
V buat(std::vector<V>& a,int ln) {
    using T=decltype(V{}.t);
    try {
        auto p=std::make_shared<Aplikasi<V>>();
        std::string judul="Jendela Mohede";
        bool sunyi=grafis::aktif("MOHEDE_HEADLESS");
        long long x=800,y=500;
        auto ukuran=[](V v) {
            if(!v.isNumber()) throw std::runtime_error("dimensi harus angka");
            double d=v.t==T::Int?double(v.i):v.d;
            if(!(d>=1 && d<=16384)) throw std::runtime_error("dimensi harus 1..16384");
            return static_cast<long long>(d);
        };
        if(a.size()>3) throw std::runtime_error("Jendela.buat(judul, lebar, tinggi)");
        if(!a.empty() && a[0].t==T::Map) {
            for(auto& [k,v]:*a[0].map) {
                if(k=="judul"||k=="title") judul=fitur::teks(v);
                if(k=="lebar"||k=="width") x=ukuran(v);
                if(k=="tinggi"||k=="height") y=ukuran(v);
                if(k=="modeUji"||k=="headless") sunyi=sunyi||v.b;
            }
        } else {
            if(!a.empty()) judul=fitur::teks(a[0]);
            if(a.size()>1) x=ukuran(a[1]);
            if(a.size()>2) y=ukuran(a[2]);
        }
        if(!sunyi) p->panel.buka(judul,int(x),int(y));
        auto v=V::mapOf({{"judul",V::str(judul)},{"lebar",V::integer(x)},{"tinggi",V::integer(y)},
                         {"title",V::str(judul)},{"width",V::integer(x)},{"height",V::integer(y)}});
        v.panel=p;
        return v;
    } catch(const std::exception& e){throw E(e.what(),ln);}
}
template<class V,class E,class F>
V aksi(V obj, std::string nama, std::vector<V>& a,int ln,F panggil) {
    auto p=std::static_pointer_cast<Aplikasi<V>>(obj.panel);
    try {
        if(obj.widget<0 && (nama=="tutup"||nama=="close")) {
            p->panel.tutup(); p->tutup=true;
            for(auto& w:p->daftar) w.fn=V{};
            return V::boolean(true);
        }
        if(p->tutup) throw E("Jendela sudah ditutup",ln);
        if(obj.widget>=0) {
            auto i=size_t(obj.widget);
            auto& w=p->daftar.at(i);
            if(nama=="teks"||nama=="ambilTeks"||nama=="nilai"||nama=="value"||nama=="teksAwal")
                return V::str(p->panel.baca(i,w.isi));
            if(nama=="aturTeks"||nama=="setText") {
                w.isi=fitur::teks(a.at(0)); p->panel.ubah(i,w.isi); return obj;
            }
            throw E("metode widget tidak dikenal",ln);
        }
        auto klik=[&](size_t i) {
            auto fn=p->daftar.at(i).fn;
            return fn.t==decltype(fn.t)::Null?V{}:panggil(fn);
        };
        if(nama=="tampilkan"||nama=="show"||nama=="run"||nama=="jalankan") {
            p->panel.tampil(klik); return obj;
        }
        if(nama=="daftarWidget") {
            std::vector<V> hasil;
            for(auto& w:p->daftar) hasil.push_back(V::str(w.jenis+":"+w.nama));
            return V::listOf(std::move(hasil));
        }
        auto s=a.empty() ? std::string() : fitur::teks(a[0]);
        if(nama=="aturJudul") {
            p->panel.judul(s);
            for(auto& [k,v]:*obj.map) if(k=="judul"||k=="title") v=V::str(s);
            return obj;
        }
        if(nama=="picuTombol") {
            for(size_t i=p->daftar.size();i>0;--i)
                if(p->daftar[i-1].jenis=="tombol" && p->daftar[i-1].nama==s) return klik(i-1);
            return V{};
        }
        if(nama=="button") nama="tombol";
        if(nama=="teksLabel") nama="label";
        if(nama=="input") nama="masukan";
        if(nama=="areaTeks"||nama=="textarea") nama="area";
        if(nama!="masukan" && nama!="area" && nama!="tombol" && nama!="label")
            throw E("metode Jendela tidak dikenal",ln);
        p->panel.tambah(nama,s);
        p->daftar.push_back({nama,s,s,nama=="tombol" && a.size()>1 ? a[1] : V{}});
        if(nama=="label") return obj;
        auto widget=V::mapOf({});
        widget.panel=p; widget.widget=int(p->daftar.size()-1);
        return widget;
    } catch(const E&){throw;}
      catch(const std::exception& e){throw E(e.what(),ln);}
}
}
)
#undef MHD_UI
