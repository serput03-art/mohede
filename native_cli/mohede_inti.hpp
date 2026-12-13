#pragma once
// Backend BIOS x86 real mode. Tidak memerlukan assembler, linker, atau OS tamu.
#include "mohede_vm.hpp"

namespace mohede {
class IntiBIOS {
    std::vector<unsigned char> kode;
    std::string tombol;
    size_t cetak = 0;

    void byte(unsigned char x) { kode.push_back(x); }
    void emit(std::initializer_list<unsigned char> bytes) {
        kode.insert(kode.end(), bytes);
    }
    size_t alamat() {
        emit({0, 0});
        return kode.size() - 2;
    }
    void relatif(size_t pos, size_t tujuan) {
        auto selisih = static_cast<uint16_t>(tujuan - (pos + 2));
        kode[pos] = selisih & 255;
        kode[pos + 1] = selisih >> 8;
    }
    static bool panggil(const ExprP& e, const char* nama) {
        return e && e->kind == ExprKind::Call && e->args.empty() &&
               e->left->kind == ExprKind::Member && e->left->name == nama &&
               e->left->left->kind == ExprKind::Var && e->left->left->name == "Inti";
    }
    static std::string literal(const ExprP& e) {
        if (!e || e->kind != ExprKind::StrLit)
            throw CompileError("Inti membutuhkan teks literal", e ? e->line : 1);
        std::string s;
        for (const auto& part : e->parts) {
            if (part.isExpr) throw CompileError("Interpolasi belum tersedia di Inti", e->line);
            s += part.text;
        }
        for (unsigned char c : s)
            if (c < 32 || c > 126) throw CompileError("Inti hanya menerima ASCII cetak", e->line);
        return s;
    }
    void blok(const std::vector<StmtP>& body) {
        auto sebelum = tombol;
        for (const auto& st : body) {
            const auto& e = st->value;
            if (st->kind == StmtKind::ExprStmt && e->kind == ExprKind::Call &&
                e->left->kind == ExprKind::Var && e->left->name == "tulis" && e->args.size() == 1) {
                auto s = literal(e->args.front());
                if (s.size() > 510) throw CompileError("Teks melampaui kapasitas sektor", st->line);
                byte(0xe8);
                relatif(alamat(), cetak);
                kode.insert(kode.end(), s.begin(), s.end());
                emit({13, 10, 0});
            } else if (st->kind == StmtKind::While && e->kind == ExprKind::BoolLit && e->b) {
                auto awal = kode.size();
                blok(st->body);
                byte(0xe9);
                relatif(alamat(), awal);
            } else if (st->kind == StmtKind::Let && panggil(e, "tombol") && tombol.empty() && st->typeName.empty()) {
                tombol = st->name;
                emit({0x30,0xe4,0xcd,0x16,0xa2,0x00,0x05}); // BIOS baca tombol -> [0500]
            } else if (st->kind == StmtKind::If && e->kind == ExprKind::Binary && e->name == "==" &&
                       e->left->kind == ExprKind::Var && e->left->name == tombol && !tombol.empty()) {
                auto s = literal(e->right);
                if (s.size() != 1) throw CompileError("Pembanding harus satu karakter", st->line);
                emit({0x80,0x3e,0x00,0x05}); byte(s[0]); // cmp byte [0500], karakter
                emit({0x74,0x03,0xe9});
                auto lain = alamat();
                blok(st->body);
                byte(0xe9);
                auto selesai = alamat();
                relatif(lain, kode.size());
                blok(st->elseBody);
                relatif(selesai, kode.size());
            } else if (st->kind == StmtKind::ExprStmt && panggil(e,"bersihkan")) {
                emit({0xb8,3,0,0xcd,0x10});
            } else if (st->kind == StmtKind::ExprStmt && panggil(e,"henti")) {
                emit({0xfa,0xf4,0xeb,0xfd});
            } else {
                throw CompileError("Pernyataan belum didukung target inti BIOS", st->line, st->col);
            }
        }
        tombol = sebelum;
    }
public:
    std::vector<unsigned char> kompilasi(const Program& program) {
        // Normalisasi CS, DS, ES, SS, SP, DF. BIOS memuat sektor di alamat fisik 7C00.
        emit({0xea,0x05,0x7c,0,0,0xfa,0x31,0xc0,0x8e,0xd8,0x8e,0xc0,0x8e,0xd0,
              0xbc,0,0x7c,0xfc,0xfb,0xe9});
        auto masuk = alamat();
        cetak = kode.size();
        // Ambil alamat teks dari stack, tampilkan sampai NUL lalu lanjutkan sehabis data.
        emit({0x5e,0xac,0x84,0xc0,0x74,0x09,0xb4,0x0e,0xbb,7,0,0xcd,0x10,0xeb,0xf2,0xff,0xe6});
        relatif(masuk, kode.size());
        blok(program.body);
        emit({0xfa,0xf4,0xeb,0xfd});
        if (kode.size() > 510) throw CompileError("Program melebihi 510 byte sektor BIOS", 1);
        kode.resize(510);
        emit({0x55,0xaa});
        return kode;
    }
};

inline int buat_inti(const fs::path& src, const fs::path& out) {
    const auto nama = path_to_u8(src);
    try {
        if (out.extension() != ".img" || (fs::exists(out) && (!fs::is_regular_file(out) || fs::equivalent(src,out))))
            throw std::runtime_error("Tujuan harus berkas .img terpisah");
        auto teks = read_text_file(src);
        Lexer lexer(teks, nama);
        auto program = Parser(lexer.tokenize(), nama, lexer.normalizedSource()).parse();
        auto bytes = IntiBIOS().kompilasi(*program);
        std::ofstream f(out, std::ios::binary);
        f.write(reinterpret_cast<const char*>(bytes.data()), bytes.size());
        f.close();
        if (!f) throw std::runtime_error("Gagal menulis citra");
        std::cout << "Citra BIOS x86 512 byte: " << path_to_u8(out) << "\n";
        return 0;
    } catch (const CompileError& e) {
        std::cerr << format_error(nama, "Error Inti", e.line, e.col, e.what(), e.sourceLine) << "\n";
    } catch (const std::exception& e) {
        std::cerr << "Error Inti: " << e.what() << "\n";
    }
    return 1;
}
}
