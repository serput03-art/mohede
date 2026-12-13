#pragma once
#include "mohede_build.hpp"

namespace mohede {
namespace kernel {
// Sektor pertama memuat 16 sektor dari trek yang sama. Seluruh operasi
// berkas setelah boot ditujukan ke RAM milik mesin virtual.
inline constexpr const char* sumber=R"NASM(
bits 16
org 0x7c00
    jmp 0:mulai
mulai:
    cli
    xor ax,ax
    mov ds,ax
    mov es,ax
    mov ss,ax
    mov sp,0x7c00
    cld
    sti
    mov [disk],dl
    mov ax,3
    int 0x10
    mov dl,[disk]
    mov ax,0x0210
    mov bx,0x7e00
    mov cx,2
    xor dh,dh
    int 0x13
    jc gagal
    cli
    lgdt [gdtr]
    mov eax,cr0
    or eax,1
    mov cr0,eax
    jmp 8:masuk
gagal:
    mov ax,0x0e45
    int 0x10
    cli
    hlt
disk db 0
align 8
gdt:
    dq 0, 0x00cf9a000000ffff, 0x00cf92000000ffff
gdtr: dw $-gdt-1
      dd gdt
times 510-($-$$) db 0
dw 0xaa55
bits 32
masuk:
    mov ax,16
    mov ds,ax
    mov es,ax
    mov ss,ax
    mov gs,ax
    mov fs,ax
    mov esp,0x90000
    cld
    mov edi,idt
    mov ecx,32
    mov eax,galat
.gate:
    call gerbang
    loop .gate
    mov eax,timer
    call gerbang
    mov eax,papan
    call gerbang
    lidt [idtr]
    ; Halaman supervisor i386. Peta identitas untuk citra, tabel halaman,
    ; layar dan dua stack. Halaman nol dan sela stack tidak dipetakan.
    mov edi,0x10000
    xor eax,eax
    mov ecx,2048
    rep stosd
    mov dword [0x10000],0x11003
    mov dword [0x11000+7*4],0x7003
    mov dword [0x11000+8*4],0x8003
    mov dword [0x11000+9*4],0x9003
    mov dword [0x11000+16*4],0x10003
    mov dword [0x11000+17*4],0x11003
    mov dword [0x11000+0x8d*4],0x8d003
    mov dword [0x11000+0x8f*4],0x8f003
    mov dword [0x11000+0xb8*4],0xb8003
    mov eax,0x10000
    mov cr3,eax
    mov eax,cr0
    or eax,0x80000000
    mov cr0,eax
    jmp .paging
.paging:
    ; Alihkan interupsi PIC ke 32..47. Aktifkan timer dan papan ketik.
    mov al,0x11
    out 0x20,al
    out 0xa0,al
    mov al,32
    out 0x21,al
    mov al,40
    out 0xa1,al
    mov al,4
    out 0x21,al
    mov al,2
    out 0xa1,al
    mov al,1
    out 0x21,al
    out 0xa1,al
    mov al,0xfc
    out 0x21,al
    mov al,0xff
    out 0xa1,al
    mov al,0x36
    out 0x43,al
    mov ax,11932
    out 0x40,al
    mov al,ah
    out 0x40,al
    ; Buat bingkai IRET untuk tugas kedua pada stack terpisah.
    mov esp,0x8e000
    push dword 0x202
    push dword 8
    push dword status
    pushad
    mov [stack+4],esp
    mov esp,0x90000
    call bersih
    mov esi,judul
    call cetak
    mov esi,salam
    call cetak
    sti
    jmp prompt
gerbang:
    push eax
    stosw
    mov ax,8
    stosw
    mov ax,0x8e00
    stosw
    pop eax
    push eax
    shr eax,16
    stosw
    pop eax
    ret
galat:
    cli
    mov word [0xb8000],0x4f21
    hlt
timer:
    pushad
    inc dword [detak]
    mov eax,[aktif]
    mov [stack+eax*4],esp
    xor eax,1
    mov [aktif],eax
    mov esp,[stack+eax*4]
    mov al,0x20
    out 0x20,al
    popad
    iretd
status:
    mov eax,[detak]
    shr eax,3
    and eax,3
    mov al,[putar+eax]
    mov ah,0x0b
    mov [0xb8000+3998],ax
    inc dword [putaran]
    hlt
    jmp status
papan:
    pushad
    in al,0x60
    cmp al,58
    jae .akhir
    movzx eax,al
    mov al,[huruf+eax]
    test al,al
    jz .akhir
    mov ecx,[ekor]
    lea edx,[ecx+1]
    and edx,63
    cmp edx,[kepala]
    je .akhir
    mov [antre+ecx],al
    mov [ekor],edx
.akhir:
    mov al,0x20
    out 0x20,al
    popad
    iretd
baca:
    cli
    mov ecx,[kepala]
    cmp ecx,[ekor]
    jne .ada
    sti
    hlt
    jmp baca
.ada:
    mov al,[antre+ecx]
    inc ecx
    and ecx,63
    mov [kepala],ecx
    sti
    ret
bersih:
    mov edi,0xb8000
    mov ecx,1920
    mov ax,0x0720
    rep stosw
    mov dword [posisi],0
    ret
cetak:
    lodsb
    test al,al
    jz .akhir
    call karakter
    jmp cetak
.akhir:
    ret
karakter:
    pushad
    mov ebx,[posisi]
    cmp al,10
    je .baru
    mov ah,0x0f
    mov [0xb8000+ebx*2],ax
    inc ebx
    jmp .cek
.baru:
    mov eax,ebx
    xor edx,edx
    mov ecx,80
    div ecx
    sub ebx,edx
    add ebx,80
.cek:
    cmp ebx,1920
    jb .ok
    mov esi,0xb8000+160
    mov edi,0xb8000
    mov ecx,920
    rep movsd
    mov ax,0x0720
    mov ecx,80
    rep stosw
    sub ebx,80
.ok:
    mov [posisi],ebx
    popad
    ret
prompt:
    mov esi,panah
    call cetak
    mov edi,baris
.baca:
    call baca
    cmp al,10
    je .jalan
    cmp al,8
    je .mundur
    cmp edi,baris+63
    jae .baca
    stosb
    call karakter
    jmp .baca
.mundur:
    cmp edi,baris
    je .baca
    dec edi
    dec dword [posisi]
    mov edx,[posisi]
    mov word [0xb8000+edx*2],0x0720
    jmp .baca
.jalan:
    mov byte [edi],0
    call karakter
    mov esi,baris
    call pisah
    mov [arg],esi
    mov ebx,perintah
.cari:
    mov edi,[ebx]
    test edi,edi
    jz asing
    mov esi,baris
    call sama
    je .ada
    add ebx,8
    jmp .cari
.ada:
    jmp [ebx+4]
pisah:
    cmp byte [esi],0
    je .akhir
    cmp byte [esi],32
    je .spasi
    inc esi
    jmp pisah
.spasi:
    mov byte [esi],0
    inc esi
.akhir:
    ret
sama:
    mov al,[esi]
    cmp al,[edi]
    jne .akhir
    inc esi
    inc edi
    test al,al
    jnz sama
.akhir:
    ret
salin:
    lodsb
    stosb
    test al,al
    jnz salin
    ret
asing:
    mov esi,tidak
    jmp jawab
khusus:
    mov esi,[ebx]
    call cetak
    mov esi,titik
    call cetak
    mov esi,[ebx]
    call pisah
    inc esi
    jmp jawab
jawab:
    call cetak
    mov al,10
    call karakter
    jmp prompt
layar:
    call bersih
    jmp prompt
bantu:
    mov ebx,perintah
.lagi:
    mov esi,[ebx]
    test esi,esi
    jz .selesai
    call cetak
    mov al,32
    call karakter
    add ebx,8
    jmp .lagi
.selesai:
    mov esi,petunjuk
    jmp jawab
waktu:
    mov eax,[detak]
    xor edx,edx
    mov ecx,100
    div ecx
    call angka
    mov esi,detik
    call cetak
    mov eax,[putaran]
    call angka
    mov esi,jadwal
    jmp jawab
angka:
    xor edx,edx
    mov ecx,10
    div ecx
    push edx
    test eax,eax
    jz .cetak
    call angka
.cetak:
    pop eax
    add al,48
    call karakter
    ret
; Alokasi satu halaman 4 KiB per berkas, alamat fisik 0x20000..0x5ffff.
; Muat ulang CR3 setelah mengubah pemetaan, termasuk saat menghapus.
memori:
    mov eax,64
    sub eax,[pakai]
    call angka
    mov esi,bebas
    jmp jawab
daftar:
    mov ebx,ram
.lagi:
    mov esi,[ebx]
    test esi,esi
    jz .lewat
    call cetak
    mov al,32
    call karakter
.lewat:
    add ebx,4
    cmp ebx,ram+64*4
    jb .lagi
    mov esi,kosong
    jmp jawab
simpan:
    mov dl,1
    jmp berkas
ambil:
    mov dl,2
    jmp berkas
hapus:
    mov dl,3
    jmp berkas
tambah:
    mov dl,4
berkas:
    mov esi,[arg]
    cmp byte [esi],0
    je asing
    cmp byte [esi],32
    je asing
    call pisah
    mov [isi],esi
    sub esi,[arg]
    cmp esi,16
    ja asing
    jb .cocok
    mov edi,[arg]
    cmp byte [edi+15],0
    jne asing
.cocok:
    mov ebx,ram
    xor ebp,ebp
.lagi:
    mov edi,[ebx]
    test edi,edi
    jnz .ada
    mov ebp,ebx
    jmp .lanjut
.ada:
    mov esi,[arg]
    call sama
    je .ketemu
.lanjut:
    add ebx,4
    cmp ebx,ram+64*4
    jb .lagi
    cmp dl,1
    jne asing
    test ebp,ebp
    jz asing
    mov ebx,ebp
    sub ebp,ram
    mov eax,ebp
    shl eax,10
    add eax,0x20000
    mov [ebx],eax
    mov edi,eax
    or eax,3
    mov [0x11000+32*4+ebp],eax
    mov eax,cr3
    mov cr3,eax
    xor eax,eax
    mov ecx,1024
    rep stosd
    inc dword [pakai]
.ketemu:
    mov edi,[ebx]
    cmp dl,2
    jne .ubah
    lea esi,[edi+16]
    jmp jawab
.ubah:
    cmp dl,3
    jne .tulis
    mov dword [ebx],0
    sub ebx,ram
    mov dword [0x11000+32*4+ebx],0
    mov eax,cr3
    mov cr3,eax
    dec dword [pakai]
    jmp .ok
.tulis:
    cmp dl,4
    je .tambah
    mov esi,[arg]
    call salin
    mov edi,[ebx]
    add edi,16
    jmp .isi
.tambah:
    add edi,16
    xor eax,eax
    mov ecx,4080
    repne scasb
    dec edi
    mov esi,[isi]
    mov ebp,edi
    sub ebp,[ebx]
.ukur:
    lodsb
    inc ebp
    cmp ebp,4096
    ja asing
    test al,al
    jnz .ukur
.isi:
    mov esi,[isi]
    call salin
.ok:
    mov esi,berhasil
    jmp jawab
henti:
    cli
    mov esi,akhir
    call cetak
.diam:
    hlt
    jmp .diam
align 4
idt times 34 dq 0
idtr dw 34*8-1
     dd idt
stack dd 0,0
aktif dd 0
detak dd 0
putaran dd 0
posisi dd 0
kepala dd 0
ekor dd 0
arg dd 0
isi dd 0
antre times 64 db 0
baris times 64 db 0
align 4
ram times 64 dd 0
pakai dd 0
bebas db ' halaman bebas (4 KiB)',0
huruf db 0,0,'1234567890-=',8,0,'qwertyuiop[]',10,0,'asdfghjkl;',39,96,0,92,'zxcvbnm,./',0,0,0,32
putar db '|/-',92
judul db 'MOHEDE / i386    VGA   IRQ   RAM',10,10,0
panah db 'mhd> ',0
titik db ' > ',0
tidak db 'Tidak ditemukan, argumen salah atau RAM penuh.',0
berhasil db 'OK',0
akhir db 'Sistem berhenti.',0
detik db ' detik / ',0
jadwal db ' giliran tugas status',0
petunjuk db 10,'simpan nama isi / tambah nama isi / baca nama / hapus nama',0
kosong db 0
)NASM";

inline std::string literal(const ExprP& e) {
    if (!e || e->kind!=ExprKind::StrLit) throw CompileError("Kernel membutuhkan teks literal",e ? e->line:1);
    std::string hasil;
    for (auto& p:e->parts) {
        if(p.isExpr) throw CompileError("Interpolasi di kernel belum didukung",e->line);
        for (unsigned char c:p.text) if(c<32 || c>126) throw CompileError("Kernel memakai ASCII cetak",e->line);
        hasil+=p.text;
    }
    return hasil;
}
inline std::string kode(const Program& p) {
    std::string salam;
    std::map<std::string,std::string> menu={{"bantuan","bantu"},{"bersih","layar"},{"waktu","waktu"},
        {"memori","memori"},{"tambah","tambah"},{"simpan","simpan"},{"baca","ambil"},{"hapus","hapus"},{"daftar","daftar"},{"henti","henti"}};
    std::map<std::string,std::string> jawaban;
    for (auto& s:p.body) {
        auto e=s->value;
        if (s->kind!=StmtKind::ExprStmt || !e || e->kind!=ExprKind::Call)
            throw CompileError("Gunakan tulis atau Inti.perintah di kernel",s->line);
        auto m=e->left;
        if(m->kind==ExprKind::Var && m->name=="tulis" && e->args.size()==1) {
            salam+=literal(e->args[0])+'\n';
        } else if(m->kind==ExprKind::Member && m->left->kind==ExprKind::Var &&
                  m->left->name=="Inti" && m->name=="perintah" && e->args.size()==2) {
            auto nama=literal(e->args[0]);
            if(nama.empty() || nama.size()>15 || nama.find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789")!=std::string::npos || menu.count(nama))
                throw CompileError("Nama perintah harus unik, 1-15 huruf kecil atau angka",s->line);
            menu[nama]="khusus"; jawaban[nama]=literal(e->args[1]);
        } else throw CompileError("Pemanggilan tidak didukung kernel",s->line);
    }
    std::ostringstream kode, tabel;
    kode<<sumber;
    auto data=[&](const std::string& nilai) {
        kode<<"db ";
        for(unsigned char c:nilai) kode<<unsigned(c)<<",";
        kode<<"0\n";
    };
    kode<<"salam: "; data(salam);
    size_t i=0;
    for(const auto& [nama,tujuan]:menu) {
        kode<<"nama"<<i<<": "; data(nama);
        if(jawaban.count(nama)) data(jawaban.at(nama));
        tabel<<"dd nama"<<i++<<","<<tujuan<<"\n";
    }
    kode<<"perintah:\n"<<tabel.str()<<"dd 0,0\ntimes 17*512-($-$$) db 0\ntimes 1474560-($-$$) db 0\n";
    return kode.str();
}

inline int bangun(const fs::path& src,const fs::path& out) {
    try {
        if(out.extension()!=".img" || (fs::exists(out) && (!fs::is_regular_file(out) || fs::equivalent(src,out))))
            throw std::runtime_error("Tujuan harus berkas .img terpisah");
        auto teks=read_text_file(src), nama=path_to_u8(src);
        Lexer lexer(teks,nama);
        auto program=Parser(lexer.tokenize(),nama,lexer.normalizedSource()).parse();
        auto asmText=kode(*program);
        auto root=fs::absolute(out).parent_path();
        auto dir=root / ("mhd-kernel-"+std::to_string(proc_detail::current_pid()));
        if(!fs::create_directory(dir)) throw std::runtime_error("Tidak dapat membuat folder sementara");
        build_detail::TempBuildDirGuard guard{{},dir};
        auto sumberAsm=dir/"kernel.asm", img=dir/"boot.img";
        std::ofstream f(sumberAsm,std::ios::binary);
        f<<asmText; f.close();
        if(!f || proc_detail::run_subprocess({"nasm","-f","bin",path_to_u8(sumberAsm),"-o",path_to_u8(img)}) ||
           fs::file_size(img)!=1474560)
            throw std::runtime_error("Periksa NASM di PATH dan batas 8 KiB kernel");
        fs::rename(img,out);
        std::cout<<"Kernel i386: "<<path_to_u8(out)<<"\n";
        return 0;
    } catch (const std::exception& e) {
        std::cerr<<"Error kernel: "<<e.what()<<"\n"; return 1;
    }
}
}
}
