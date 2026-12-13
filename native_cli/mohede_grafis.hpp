#pragma once
#include <cmath>
#include <cstdlib>
#include <chrono>
#include <thread>
#include <iostream>
#include <vector>
#include <stdexcept>
#ifdef _WIN32
#include <windows.h>
#include <GL/gl.h>
#endif

#define MHD_FISIKA(...) __VA_ARGS__ inline constexpr const char* mhd_fisika_source = #__VA_ARGS__;
MHD_FISIKA(
namespace grafis {
struct Bola { double x,y,z,vx,vy,vz; };
constexpr double radius = 0.42;
inline bool aktif(const char* k) {
    auto nilai = std::getenv(k);
    return nilai && std::string(nilai)=="1";
}
inline void langkah(std::vector<Bola>& bola, double g) {
    constexpr double dt=1.0/120.0;
    for(auto& b : bola) {
        b.vy -= g*dt;
        b.x += b.vx*dt; b.y += b.vy*dt; b.z += b.vz*dt;
    }
    for(size_t i=0; i<bola.size(); ++i) for(size_t j=0; j<i; ++j) {
        auto& a=bola[i]; auto& b=bola[j];
        double x=a.x-b.x, y=a.y-b.y, z=a.z-b.z;
        double d=std::sqrt(x*x+y*y+z*z);
        if(d>=2*radius) continue;
        if(d<1e-9) {x=1; y=z=0;} else {x/=d; y/=d; z/=d;}
        double koreksi=(2*radius-d)/2;
        a.x+=x*koreksi; a.y+=y*koreksi; a.z+=z*koreksi;
        b.x-=x*koreksi; b.y-=y*koreksi; b.z-=z*koreksi;
        double relatif=(a.vx-b.vx)*x+(a.vy-b.vy)*y+(a.vz-b.vz)*z;
        if(relatif<0) {
            double impuls=-0.94*relatif;
            a.vx+=impuls*x; a.vy+=impuls*y; a.vz+=impuls*z;
            b.vx-=impuls*x; b.vy-=impuls*y; b.vz-=impuls*z;
        }
    }
    for(auto& b : bola) {
        auto dinding=[](double& p,double& v,double lo,double hi) {
            if(p<lo) {p=lo; if(v<0) v=-v*0.84;}
            if(p>hi) {p=hi; if(v>0) v=-v*0.84;}
        };
        dinding(b.x,b.vx,-5+radius,5-radius);
        dinding(b.z,b.vz,-4+radius,4-radius);
        dinding(b.y,b.vy,radius,14-radius);
        if(b.y==radius && b.vy<0.12) b.vy=0;
    }
}
}
)
#undef MHD_FISIKA
#define MHD_LAYAR(...) __VA_ARGS__ inline constexpr const char* mhd_layar_source = #__VA_ARGS__;
#ifdef _WIN32
MHD_LAYAR(
namespace grafis {
inline std::wstring lebar(const std::string& s) {
    int n=MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,s.c_str(),-1,nullptr,0);
    if(!n) throw std::runtime_error("teks UTF-8 tidak sah");
    std::wstring w(n,0);
    MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,s.c_str(),-1,w.data(),n);
    w.pop_back(); return w;
}
inline void pesan(const std::string& judul,const std::string& isi) {
    if(!aktif("MOHEDE_HEADLESS") &&
       !MessageBoxW(nullptr,lebar(isi).c_str(),lebar(judul).c_str(),MB_OK|MB_ICONINFORMATION))
        throw std::runtime_error("gagal menampilkan dialog");
}
struct Layar {
    HWND wnd=nullptr;
    HDC dc=nullptr;
    HGLRC gl=nullptr;
    bool tutup=false;
    static LRESULT CALLBACK jendela(HWND h,UINT m,WPARAM w,LPARAM l) {
        if(m==WM_CLOSE || (m==WM_KEYDOWN && w==VK_ESCAPE)) {
            auto p=reinterpret_cast<Layar*>(GetWindowLongPtrW(h,GWLP_USERDATA));
            if(p) p->tutup=true;
            return 0;
        }
        return DefWindowProcW(h,m,w,l);
    }
    ~Layar() {
        if(gl) {wglMakeCurrent(nullptr,nullptr); wglDeleteContext(gl);}
        if(dc) ReleaseDC(wnd,dc);
        if(wnd) DestroyWindow(wnd);
    }
    void buka(const std::string& nama) {
        WNDCLASSW c{};
        c.lpfnWndProc=jendela; c.style=CS_OWNDC;
        c.hInstance=GetModuleHandleW(nullptr); c.lpszClassName=L"MohedeDunia3D";
        c.hCursor=LoadCursorW(nullptr,MAKEINTRESOURCEW(32512));
        if(!RegisterClassW(&c) && GetLastError()!=ERROR_CLASS_ALREADY_EXISTS)
            throw std::runtime_error("gagal mendaftarkan jendela");
        wnd=CreateWindowW(c.lpszClassName,lebar(nama).c_str(),WS_OVERLAPPEDWINDOW,
            CW_USEDEFAULT,CW_USEDEFAULT,1000,680,nullptr,nullptr,c.hInstance,nullptr);
        if(!wnd) throw std::runtime_error("gagal membuat jendela");
        SetWindowLongPtrW(wnd,GWLP_USERDATA,reinterpret_cast<LONG_PTR>(this));
        dc=GetDC(wnd);
        PIXELFORMATDESCRIPTOR format{};
        format.nSize=sizeof(format); format.nVersion=1;
        format.dwFlags=PFD_DRAW_TO_WINDOW|PFD_SUPPORT_OPENGL|PFD_DOUBLEBUFFER;
        format.iPixelType=PFD_TYPE_RGBA; format.cColorBits=24; format.cDepthBits=24;
        int i=ChoosePixelFormat(dc,&format);
        if(!i || !SetPixelFormat(dc,i,&format) || !(gl=wglCreateContext(dc)) || !wglMakeCurrent(dc,gl))
            throw std::runtime_error("konteks OpenGL tidak tersedia");
        if(!aktif("MOHEDE_UJI_GL")) ShowWindow(wnd,SW_SHOW);
        glEnable(GL_DEPTH_TEST); glEnable(GL_LIGHT0); glEnable(GL_COLOR_MATERIAL);
        glClearColor(0.022f,0.042f,0.105f,1);
    }
    void gambar(const std::vector<Bola>& bola, double sudut, bool uji) {
        RECT r{}; GetClientRect(wnd,&r);
        if(r.right<1||r.bottom<1) return;
        double aspek=double(r.right)/r.bottom;
        glViewport(0,0,r.right,r.bottom);
        glClear(GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT);
        glMatrixMode(GL_PROJECTION); glLoadIdentity();
        glFrustum(-aspek*0.43,aspek*0.43,-0.43,0.43,1,80);
        glMatrixMode(GL_MODELVIEW); glLoadIdentity();
        glTranslated(0,-1.85,-16); glRotated(23,1,0,0); glRotated(sudut,0,1,0);
        glDisable(GL_LIGHTING);
        glColor3f(0.055f,0.11f,0.19f);
        glBegin(GL_QUADS);
        glVertex3f(-5,0,-4); glVertex3f(-5,0,4); glVertex3f(5,0,4); glVertex3f(5,0,-4);
        glEnd();
        glColor3f(0.12f,0.38f,0.52f);
        glBegin(GL_LINES);
        for(int i=-5;i<=5;i++){glVertex3d(i,.005,-4);glVertex3d(i,.005,4);}
        for(int i=-4;i<=4;i++){glVertex3d(-5,.005,i);glVertex3d(5,.005,i);}
        glEnd();
        glColor3f(.016f,.052f,.10f);
        for(auto& b:bola) {
            glBegin(GL_TRIANGLE_FAN); glVertex3d(b.x,.01,b.z);
            for(int j=0;j<=32;j++) glVertex3d(b.x+.38*std::cos(j*.19634954),.01,b.z+.38*std::sin(j*.19634954));
            glEnd();
        }
        glEnable(GL_LIGHTING);
        GLfloat cahaya[]={-4,10,6,1},kilau[]={.8f,.9f,1,1};
        glLightfv(GL_LIGHT0,GL_POSITION,cahaya);
        glMaterialfv(GL_FRONT_AND_BACK,GL_SPECULAR,kilau);
        glMaterialf(GL_FRONT_AND_BACK,GL_SHININESS,48);
        const GLfloat warna[][3]={{.1f,.95f,.94f},{1,.33f,.23f},{1,.8f,.22f},{.67f,.42f,1}};
        for(size_t i=0;i<bola.size();++i) {
            auto& b=bola[i]; glColor3fv(warna[i%4]);
            glPushMatrix(); glTranslated(b.x,b.y,b.z);
            for(int u=-8;u<8;++u) {
                glBegin(GL_QUAD_STRIP);
                for(int v=0;v<=32;++v) for(int k=0;k<2;++k) {
                    double p=(u+k)*.19634954, q=v*.19634954;
                    double x=std::cos(p)*std::cos(q), y=std::sin(p), z=std::cos(p)*std::sin(q);
                    glNormal3d(x,y,z); glVertex3d(x*radius,y*radius,z*radius);
                }
                glEnd();
            }
            glPopMatrix();
        }
        if(uji) {
            std::vector<unsigned char> piksel(size_t(r.right)*r.bottom*4);
            glReadPixels(0,0,r.right,r.bottom,GL_RGBA,GL_UNSIGNED_BYTE,piksel.data());
            size_t terang=0;
            for(size_t i=0;i<piksel.size();i+=4)
                if(piksel[i]>120||piksel[i+1]>120||piksel[i+2]>120) ++terang;
            std::cerr<<"OpenGL "<<glGetString(GL_RENDERER)<<", piksel terang "<<terang<<"\n";
            if(!terang) throw std::runtime_error("bingkai kosong");
        }
        if(glGetError()!=GL_NO_ERROR || !SwapBuffers(dc)) throw std::runtime_error("gagal merender bingkai");
    }
};
inline long long putar(const std::string& judul,std::vector<Bola>& bola,double g,long long n) {
    Layar layar; layar.buka(judul);
    long long jumlah=0;
    double sudut=24, sisa=0;
    auto lalu=std::chrono::steady_clock::now();
    while(!layar.tutup && (!n || jumlah<n)) {
        MSG msg{};
        while(PeekMessageW(&msg,layar.wnd,0,0,PM_REMOVE)) {TranslateMessage(&msg);DispatchMessageW(&msg);}
        if(layar.tutup) break;
        auto kini=std::chrono::steady_clock::now();
        double dt=std::chrono::duration<double>(kini-lalu).count(); lalu=kini;
        sisa+=dt>.1?.1:dt;
        while(sisa>=1.0/120) {
            if(GetForegroundWindow()==layar.wnd) {
                if(GetKeyState(VK_LEFT)&0x8000) sudut-=.65;
                if(GetKeyState(VK_RIGHT)&0x8000) sudut+=.65;
                if(GetKeyState(VK_SPACE)&0x8000) bola[0].vy=6;
            }
            langkah(bola,g); sisa-=1.0/120;
        }
        layar.gambar(bola,sudut,jumlah==0 && aktif("MOHEDE_UJI_GL"));
        ++jumlah;
        std::this_thread::sleep_for(std::chrono::milliseconds(8));
    }
    return jumlah;
}
}
)
#else
MHD_LAYAR(
namespace grafis {
inline void pesan(const std::string&,const std::string&) {
    if(!aktif("MOHEDE_HEADLESS")) throw std::runtime_error("dialog native memerlukan Windows");
}
inline long long putar(const std::string&,std::vector<Bola>&,double,long long) {
    throw std::runtime_error("renderer OpenGL memerlukan Windows");
}
}
)
#endif
#undef MHD_LAYAR
#define MHD_ADEGAN(...) __VA_ARGS__ inline constexpr const char* mhd_adegan_source = #__VA_ARGS__;
MHD_ADEGAN(
namespace grafis {
inline std::vector<Bola> susun(long long n) {
    if(n<1 || n>64) throw std::runtime_error("butuh 1..64 bola");
    std::vector<Bola> bola;
    for(int i=0;i<n;++i) bola.push_back({double(i%8)-3.5,2.+i%5,double(i/8)-3.5,
                                        (i%3-1)*1.8, .5*(i%4),1.+.25*(i%5)});
    return bola;
}
inline void periksa(double g,long long n) {
    if(!std::isfinite(g) || g<0 || g>100 || n<0 || n>1000000)
        throw std::runtime_error("gravitasi 0..100, jumlah langkah atau bingkai 0..1000000");
}
inline long long tampilkan(const std::string& judul,std::vector<Bola> bola,double g,long long bingkai) {
    periksa(g,bingkai);
    if(!aktif("MOHEDE_HEADLESS")) return putar(judul,bola,g,bingkai);
    if(!bingkai) throw std::runtime_error("mode tanpa layar memerlukan batas bingkai");
    for(long long i=0;i<bingkai;++i) {langkah(bola,g); langkah(bola,g);}
    return bingkai;
}
}
)
#undef MHD_ADEGAN
