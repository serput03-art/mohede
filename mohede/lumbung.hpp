// Satu implementasi C++ untuk VM dan kedua compiler. Stringifikasi dilakukan
// saat membangun CLI agar executable tidak perlu mencari header di komputer pengguna.
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <map>
#include <stdexcept>
#include <string>
#include <vector>
#include <type_traits>
#include <array>
#define MHD_SINKRON(...) __VA_ARGS__ inline constexpr const char* mhd_sinkron_source = #__VA_ARGS__;
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
MHD_SINKRON(
namespace lumbung {
inline void terbit(const std::filesystem::path& t,const std::filesystem::path& p) {
    HANDLE file=CreateFileW(t.c_str(),GENERIC_WRITE,0,nullptr,OPEN_EXISTING,0,nullptr);
    if(file==INVALID_HANDLE_VALUE) throw std::runtime_error("gagal membuka snapshot");
    bool ok=FlushFileBuffers(file);
    CloseHandle(file);
    if(!ok || !MoveFileExW(t.c_str(),p.c_str(),MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH))
        throw std::runtime_error("gagal menerbitkan snapshot");
}
}
)
#else
#include <fcntl.h>
#include <unistd.h>
MHD_SINKRON(
namespace lumbung {
inline void terbit(const std::filesystem::path& t,const std::filesystem::path& p) {
    auto sinkron=[](const std::filesystem::path& f) {
        int fd=::open(f.c_str(),O_RDONLY);
        if(fd<0) throw std::runtime_error("gagal membuka snapshot");
        int rc=::fsync(fd); ::close(fd);
        if(rc) throw std::runtime_error("fsync gagal");
    };
    sinkron(t);
    std::filesystem::rename(t,p);
    sinkron(p.has_parent_path()?p.parent_path():std::filesystem::path("."));
}
}
)
#endif
#undef MHD_SINKRON
#define MHD_LUMBUNG(...) __VA_ARGS__ inline constexpr const char* mhd_lumbung_source = #__VA_ARGS__;
MHD_LUMBUNG(
namespace lumbung {
namespace fs = std::filesystem;
using Tabel = std::map<std::string, std::string>;
constexpr size_t lama = 16 * 1024 * 1024;
constexpr size_t batas = size_t(2) * 1024 * 1024 * 1024;

inline uint32_t crc(const std::string& s, size_t n) {
    static constexpr auto tabel=[] {
        std::array<uint32_t,256> t{};
        for(uint32_t i=0;i<256;++i) {
            uint32_t x=i;
            for(int bit=0;bit<8;++bit) x=(x>>1)^((x&1)?0xedb88320u:0);
            t[i]=x;
        }
        return t;
    }();
    uint32_t v=0xffffffffu;
    for(size_t i=0;i<n;++i) v=(v>>8)^tabel[(v^static_cast<unsigned char>(s[i]))&255];
    return ~v;
}

inline Tabel baca(const fs::path& p, bool& indeks, const std::string& op = "",
                  const std::string& kunci = "") {
    if (!fs::exists(p)) return {};
    std::ifstream f(p, std::ios::binary | std::ios::ate);
    const size_t n = static_cast<size_t>(f.tellg());
    if (n < 8 || n > batas) throw std::runtime_error("ukuran Lumbung tidak sah");
    f.seekg(0);
    auto ambil = [&](size_t len) {
        std::string s(len, '\0');
        if (!f.read(s.data(), len)) throw std::runtime_error("berkas terpotong");
        return s;
    };
    auto data = ambil(4);
    auto bulat = [&](size_t pos) {
        uint32_t x = 0;
        for (int i = 3; i >= 0; --i) x = (x << 8) | static_cast<unsigned char>(data[pos+i]);
        return x;
    };
    if (data == "LMB2") {
        indeks = true;
        data = ambil(8);
        size_t panjang = bulat(0), pos = 0, offset = 12 + panjang;
        auto cap = bulat(4);
        if (offset > n) throw std::runtime_error("ukuran indeks tidak sah");
        data = ambil(panjang);
        if (crc(data, panjang) != cap) throw std::runtime_error("checksum indeks tidak sah");
        Tabel tabel;
        while (pos < panjang) {
            if (panjang - pos < 12) throw std::runtime_error("indeks terpotong");
            size_t nk = bulat(pos), nv = bulat(pos+4);
            cap = bulat(pos+8);
            pos += 12;
            if (nk > panjang - pos || nv > n - offset) throw std::runtime_error("entri rusak");
            auto k = data.substr(pos,nk);
            if (!tabel.empty() && k <= tabel.rbegin()->first) throw std::runtime_error("urutan indeks tidak sah");
            auto& v = tabel[k];
            if (op.empty() || (op == "baca" && k == kunci)) {
                f.seekg(offset);
                v = ambil(nv);
                if (crc(v,nv) != cap) throw std::runtime_error("checksum nilai tidak sah");
            }
            offset += nv;
            pos += nk;
        }
        if (offset != n) throw std::runtime_error("ukuran isi tidak sah");
        return tabel;
    }
    if (data != "LMB1" || n > lama) throw std::runtime_error("format Lumbung tidak sah");
    data += ambil(n - 4);
    const size_t akhir = n - 4;
    if (crc(data, akhir) != bulat(akhir)) throw std::runtime_error("checksum Lumbung tidak sah");
    size_t pos = 4;
    auto teks = [&]() {
        if (akhir - pos < 4) throw std::runtime_error("panjang tidak lengkap");
        size_t len = bulat(pos);
        pos += 4;
        if (len > akhir - pos) throw std::runtime_error("rekaman terpotong");
        pos += len;
        return data.substr(pos-len, len);
    };
    Tabel t;
    while (pos < akhir) {
        auto key = teks();
        if (!t.emplace(key, teks()).second) throw std::runtime_error("kunci ganda");
    }
    return t;
}

struct Kunci {
    fs::path lock, temp;
    explicit Kunci(const fs::path& p) : lock(p) {
        if (p.has_parent_path()) fs::create_directories(p.parent_path());
        lock += ".lock";
        temp = lock / "baru";
        if (!fs::create_directory(lock)) throw std::runtime_error("penulis lain aktif atau kunci tertinggal");
    }
    ~Kunci() {
        std::error_code ec;
        fs::remove(temp, ec);
        fs::remove(lock, ec);
    }
};

using Baris = std::vector<std::string>;
inline bool ubah(const fs::path& p, const std::vector<Baris>& perubahan, bool indeks) {
    Kunci k(p);
    auto t = baca(p, indeks);
    for (const auto& a : perubahan) {
        if (a.size() == 3 && a[0] == "simpan") t[a[1]] = a[2];
        else if (a.size() == 2 && a[0] == "hapus") {
            if (!t.erase(a[1])) return false;
        } else if (a.size() == 3 && a[0] == "cocok") {
            if (!t.count(a[1]) || t.at(a[1]) != a[2]) return false;
        } else if (a.size() == 2 && a[0] == "absen") {
            if (t.count(a[1])) return false;
        } else throw std::runtime_error("operasi transaksi tidak sah");
    }
    size_t ukuran = 8;
    for (const auto& [nama,isi] : t) ukuran += nama.size() + isi.size() + 8;
    indeks = indeks || ukuran > lama;
    if (ukuran + (indeks ? 4 + 4*t.size() : 0) > batas)
        throw std::runtime_error("batas 2 GiB terlampaui");
    std::string data = indeks ? "" : "LMB1";
    auto taruh = [](std::string& s, uint32_t v) {
        for (int i = 0; i < 4; ++i) s.push_back(static_cast<char>((v >> (8*i)) & 255));
    };
    for (const auto& [nama, isi] : t) {
        taruh(data, nama.size());
        if (indeks) {
            taruh(data, isi.size());
            taruh(data, crc(isi, isi.size()));
            data += nama;
        } else {
            data += nama;
            taruh(data, isi.size());
            data += isi;
        }
    }
    std::ofstream f(k.temp, std::ios::binary);
    if (indeks) {
        std::string header("LMB2");
        taruh(header, data.size());
        taruh(header, crc(data, data.size()));
        f << header << data;
        for (const auto& kv : t) f << kv.second;
    } else {
        taruh(data, crc(data, data.size()));
        f << data;
    }
    f.close();
    if (!f) throw std::runtime_error("gagal menyimpan Lumbung");
    terbit(k.temp, p);
    return true;
}

template<class V>
const std::vector<V>& daftar(const V& v) {
    if constexpr (requires { v.isList(); }) {
        if (v.isList()) return v.asList();
    } else if (v.t == decltype(v.t)::List) return *v.list;
    throw std::runtime_error("transaksi membutuhkan daftar");
}

template<class V, class Ambil, class Bungkus>
V operasi(const std::string& nama, const std::vector<V>& args, Ambil ambil, Bungkus nilai) {
    size_t n = nama == "jumlah" ? 1 : nama == "simpan" ? 3 : 2;
    if (args.size() != n) throw std::runtime_error("jumlah argumen Lumbung tidak sesuai");
    const auto& path = ambil(args[0]);
    if (path.empty() || path.find('\0') != std::string::npos) throw std::runtime_error("jalur tidak sah");
    fs::path p(std::u8string(path.begin(), path.end()));
    if (nama == "transaksi") {
        std::vector<Baris> perubahan;
        for (const auto& baris : daftar(args[1])) {
            auto& a = perubahan.emplace_back();
            for (const auto& s : daftar(baris)) a.push_back(ambil(s));
        }
        return nilai(ubah(p, perubahan, true));
    }
    if (nama == "simpan") return nilai(ubah(p, {{nama, ambil(args[1]), ambil(args[2])}}, false));
    if (nama == "hapus") return nilai(ubah(p, {{nama, ambil(args[1])}}, false));
    bool indeks = false;
    auto tabel = baca(p, indeks, nama, nama == "jumlah" ? "" : ambil(args[1]));
    if (nama == "awalan") {
        const auto& awal = ambil(args[1]);
        std::vector<V> hasil;
        for (auto it = tabel.lower_bound(awal); it != tabel.end() && it->first.starts_with(awal); ++it)
            hasil.push_back(nilai(it->first));
        if constexpr (requires { V::daftar(hasil); }) return V::daftar(std::move(hasil));
        else return V::listOf(std::move(hasil));
    }
    if (nama == "jumlah") return nilai(static_cast<long long>(tabel.size()));
    auto it = tabel.find(ambil(args[1]));
    if (nama == "ada") return nilai(it != tabel.end());
    if (nama != "baca") throw std::runtime_error("operasi Lumbung tidak dikenal");
    return it == tabel.end() ? V{} : nilai(it->second);
}
template<int I, class V, class Error>
V native(std::vector<V>& args, int line) {
    constexpr const char* nama[] = {"simpan","baca","ada","hapus","jumlah","transaksi","awalan"};
    try {
        return operasi(nama[I], args, [](const V& v) -> const std::string& {
            if (v.t != decltype(v.t)::Str) throw std::runtime_error("argumen Lumbung wajib teks");
            return v.s;
        }, [](const auto& x) {
            using T = std::decay_t<decltype(x)>;
            if constexpr (std::is_same_v<T,bool>) return V::boolean(x);
            else if constexpr (std::is_same_v<T,long long>) return V::integer(x);
            else return V::str(x);
        });
    } catch (const std::exception& e) {
        throw Error(std::string("Lumbung: ") + e.what(), line);
    }
}
}
)
#undef MHD_LUMBUNG
