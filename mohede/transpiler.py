"""Transpiler Mohede -> C++23 (backend native, arena + paralel).

Menerjemahkan subset bahasa yang dapat dikompilasi: variabel,
fungsi (termasuk rekursi, parameter default trailing, dan lambda
tanpa closure lokal yang berubah), percabangan, semua perulangan v3,
coba/tangkap, cek anotasi tipe, list/map, string, operator, dan
fungsi bawaan inti. Fitur runtime-penuh (Layanan/Web/DB/Game,
komponen, import, closure lokal yang berubah) dilaporkan lewat
``UnsupportedFeature`` agar CLI dapat jatuh ke interpreter.
"""

import contextlib
from dataclasses import replace
import io
import json
from pathlib import Path

from . import ast_nodes as ast
from .errors import MohedeError
from .module_resolver import resolve_import_path

CPP_PRELUDE = r'''
#include <algorithm>
#include <array>
#include <atomic>
#include <cctype>
#include <cstdint>
#include <condition_variable>
#include <chrono>
#include <climits>
#include <deque>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <exception>
#include <filesystem>
#include <fstream>
#include <functional>
#include <initializer_list>
#include <iostream>
#include <map>
#include <memory>
#include <mutex>
#include <queue>
#include <random>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <thread>
#include <utility>
#include <variant>
#include <vector>
#ifdef _WIN32
#include <windows.h>
#include <psapi.h>
#else
#include <sys/resource.h>
#endif
using namespace std;

// Region/Arena allocator deterministik v3.3.0: membebaskan seluruh chunk
// saat reset() atau destruktor berjalan sehingga aplikasi long-running
// tidak mengalami kebocoran memori tak terbatas.
struct ArenaMohede {
    struct Chunk { char* mem = nullptr; size_t cap = 0; Chunk* next = nullptr; };
    mutex mtx;
    Chunk* head = nullptr;
    char* ptr = nullptr;
    char* end = nullptr;
    size_t usedBytes = 0;
    ~ArenaMohede() { reset(); }
    void reset() {
        lock_guard<mutex> lock(mtx);
        Chunk* cur = head;
        while (cur) {
            Chunk* nxt = cur->next;
            delete[] cur->mem;
            delete cur;
            cur = nxt;
        }
        head = nullptr;
        ptr = nullptr;
        end = nullptr;
        usedBytes = 0;
    }
    void* alloc(size_t bytes, size_t align) {
        lock_guard<mutex> lock(mtx);
        if (align == 0) align = 1;
        size_t need = (bytes + align - 1) / align * align;
        uintptr_t cur = reinterpret_cast<uintptr_t>(ptr);
        uintptr_t alignedPtr = ptr ? ((cur + align - 1) / align * align) : 0;
        if (!ptr || reinterpret_cast<char*>(alignedPtr) + need > end) {
            size_t cap = max<size_t>(need + align, size_t(1) << 20);
            Chunk* c = new Chunk;
            c->mem = new char[cap];
            c->cap = cap;
            c->next = head;
            head = c;
            ptr = c->mem;
            end = c->mem + cap;
            cur = reinterpret_cast<uintptr_t>(ptr);
            alignedPtr = (cur + align - 1) / align * align;
        }
        ptr = reinterpret_cast<char*>(alignedPtr) + need;
        usedBytes += need + static_cast<size_t>(alignedPtr - cur);
        return reinterpret_cast<void*>(alignedPtr);
    }
    template <typename T, typename... Args>
    T* buat(Args&&... args) {
        void* p = alloc(sizeof(T), alignof(T));
        return new (p) T(std::forward<Args>(args)...);
    }
};
[[maybe_unused]] static ArenaMohede& arenaMohede() {
    static ArenaMohede arena;
    return arena;
}
template <typename T>
struct PembebasArena {
    void operator()(T*) const noexcept {
        // Region: objek tidak dibebaskan satu per satu.
    }
};

struct Nilai {
    // Skalar disimpan INLINE di variant (tanpa alokasi heap per operasi
    // aritmetika); objek besar (list/map/function) dikelola RAII shared_ptr
    // sehingga memori sementara di loop langsung dibebaskan saat tak terpakai.
    using FnPtr = shared_ptr<function<Nilai(const vector<Nilai>&)>>;
    variant<monostate, long long, double, bool, string,
            shared_ptr<vector<Nilai>>,
            shared_ptr<map<string, Nilai>>,
            FnPtr, shared_ptr<void>> data;
    // 0 = nilai biasa, 1 = task latar, 2 = saluran (lihat di bawah).
    int tagEkstra = 0;
    Nilai() = default;
    Nilai(long long v) : data(v) {}
    Nilai(int v) : Nilai(static_cast<long long>(v)) {}
    Nilai(double v) : data(v) {}
    Nilai(bool v) : data(v) {}
    Nilai(const char* v) : data(string(v)) {}
    Nilai(const string& v) : data(v) {}
    Nilai(const function<Nilai(const vector<Nilai>&)>& v)
        : data(make_shared<function<Nilai(const vector<Nilai>&)>>(v)) {}
    static Nilai daftar(vector<Nilai> xs = {}) {
        Nilai n;
        n.data = make_shared<vector<Nilai>>(move(xs));
        return n;
    }
    static Nilai peta(map<string, Nilai> m = {}) {
        Nilai n;
        n.data = make_shared<map<string, Nilai>>(move(m));
        return n;
    }
    int jenis() const { return static_cast<int>(data.index()); }
    bool isNull() const { return data.index() == 0; }
    bool isInt() const { return data.index() == 1; }
    bool isFloat() const { return data.index() == 2; }
    bool isBool() const { return data.index() == 3; }
    bool isString() const { return data.index() == 4; }
    bool isList() const { return data.index() == 5; }
    bool isMap() const { return data.index() == 6; }
    bool isFunction() const { return data.index() == 7; }
    bool isTask() const { return tagEkstra == 1; }
    bool isSaluran() const { return tagEkstra == 2; }
    bool isObjekKelas() const { return tagEkstra == 3; }
    bool isRefKelas() const { return tagEkstra == 4; }
    bool isNumber() const { return isInt() || isFloat(); }
    long long asIntRaw() const { return get<long long>(data); }
    double asFloatRaw() const { return get<double>(data); }
    bool asBoolRaw() const { return get<bool>(data); }
    const string& asStringRaw() const { return get<string>(data); }
    vector<Nilai>& asList() const { return *get<shared_ptr<vector<Nilai>>>(data); }
    map<string, Nilai>& asMap() const { return *get<shared_ptr<map<string, Nilai>>>(data); }
};

// --- Konkurensi v2.0: saluran thread-safe & task latar terstruktur ---
struct SaluranMohede {
    mutex m;
    condition_variable cv;
    queue<Nilai> q;
    size_t cap = 0;
    bool closed = false;
    bool kirimNilai(const Nilai& v) {
        unique_lock<mutex> lk(m);
        cv.wait(lk, [&] { return closed || cap == 0 || q.size() < cap; });
        if (closed) throw runtime_error("Saluran sudah ditutup; tidak dapat mengirim");
        q.push(v);
        lk.unlock();
        cv.notify_all();
        return true;
    }
    Nilai terimaNilai() {
        unique_lock<mutex> lk(m);
        cv.wait(lk, [&] { return closed || !q.empty(); });
        if (q.empty()) return Nilai();
        Nilai v = q.front();
        q.pop();
        lk.unlock();
        cv.notify_all();
        return v;
    }
};
// --- Work-Stealing Bounded Thread Pool v3.3.0 (KolamKerjaMohede) ---
struct KolamKerjaMohede {
    struct AntreanPekerja {
        mutex mtx;
        deque<function<void()>> q;
    };
    vector<unique_ptr<AntreanPekerja>> antrean;
    vector<thread> pekerja;
    mutex wakeMtx;
    condition_variable wakeCv;
    atomic<bool> berhenti{false};
    atomic<size_t> rr{0};
    atomic<size_t> pending{0};

    explicit KolamKerjaMohede(size_t n = 0) {
        if (n == 0) {
            unsigned hc = thread::hardware_concurrency();
            n = hc >= 2 ? static_cast<size_t>(hc) : 2;
        }
        antrean.reserve(n);
        for (size_t i = 0; i < n; ++i) antrean.push_back(make_unique<AntreanPekerja>());
        pekerja.reserve(n);
        for (size_t i = 0; i < n; ++i) {
            pekerja.emplace_back([this, i]() { loopPekerja(i); });
        }
    }
    ~KolamKerjaMohede() {
        berhenti.store(true, memory_order_release);
        wakeCv.notify_all();
        for (auto& th : pekerja) {
            if (th.joinable()) th.join();
        }
    }
    void kirim(function<void()> fn) {
        size_t idx = rr.fetch_add(1, memory_order_relaxed) % antrean.size();
        {
            lock_guard<mutex> lk(antrean[idx]->mtx);
            antrean[idx]->q.push_back(move(fn));
            pending.fetch_add(1, memory_order_release);
        }
        wakeCv.notify_one();
    }
    bool cobaAmbil(size_t selfIdx, function<void()>& out) {
        // 1) LIFO dari antrean lokal (cache locality)
        {
            lock_guard<mutex> lk(antrean[selfIdx]->mtx);
            if (!antrean[selfIdx]->q.empty()) {
                out = move(antrean[selfIdx]->q.back());
                antrean[selfIdx]->q.pop_back();
                return true;
            }
        }
        // 2) Work-stealing FIFO dari pekerja lain
        size_t n = antrean.size();
        for (size_t off = 1; off < n; ++off) {
            size_t victim = (selfIdx + off) % n;
            unique_lock<mutex> lk(antrean[victim]->mtx, try_to_lock);
            if (lk.owns_lock() && !antrean[victim]->q.empty()) {
                out = move(antrean[victim]->q.front());
                antrean[victim]->q.pop_front();
                return true;
            }
        }
        return false;
    }
    static inline thread_local KolamKerjaMohede* aktif = nullptr;
    static inline thread_local size_t indeks = 0;
    bool bantu() {
        function<void()> job;
        if (!cobaAmbil(indeks, job)) return false;
        pending.fetch_sub(1, memory_order_acq_rel);
        job();
        return true;
    }
    void loopPekerja(size_t selfIdx) {
        aktif = this;
        indeks = selfIdx;
        while (true) {
            if (bantu()) continue;
            unique_lock<mutex> lk(wakeMtx);
            wakeCv.wait_for(lk, chrono::milliseconds(2), [&]() {
                return berhenti.load(memory_order_acquire) || pending.load(memory_order_acquire) > 0;
            });
            if (berhenti.load(memory_order_acquire) && pending.load(memory_order_acquire) == 0) {
                break;
            }
        }
    }
};
static KolamKerjaMohede& kolamKerjaMohede() {
    static KolamKerjaMohede pool;
    return pool;
}

struct TaskStateMohede {
    mutex joinMtx;
    condition_variable doneCv;
    Nilai hasil;
    exception_ptr galat;
    atomic<bool> selesai{false};
    atomic<bool> dibatalkan{false};
    atomic<bool> galatDitangani{false};
    void gabung() {
        // Saat tugas menunggu anak, pekerja tetap bisa mengambil pekerjaan lain.
        auto* pool = KolamKerjaMohede::aktif;
        while (!selesai.load(memory_order_acquire)) {
            if (pool && pool->bantu()) continue;
            unique_lock<mutex> lk(joinMtx);
            auto siap = [&] { return selesai.load(memory_order_acquire); };
            if (pool) doneCv.wait_for(lk, chrono::milliseconds(2), siap);
            else doneCv.wait(lk, siap);
        }
    }
};
using SaluranPtr = shared_ptr<SaluranMohede>;
using TaskPtr = shared_ptr<TaskStateMohede>;
static Nilai nilaiSaluran(const SaluranPtr& s) {
    Nilai n; n.data = shared_ptr<void>(s); n.tagEkstra = 2; return n;
}
static Nilai nilaiTask(const TaskPtr& t) {
    Nilai n; n.data = shared_ptr<void>(t); n.tagEkstra = 1; return n;
}
static SaluranPtr ambilSaluran(const Nilai& v) {
    return static_pointer_cast<SaluranMohede>(
        get<shared_ptr<void>>(v.data));
}
static TaskPtr ambilTask(const Nilai& v) {
    return static_pointer_cast<TaskStateMohede>(
        get<shared_ptr<void>>(v.data));
}
static mutex& registryLatarMutex() { static mutex m; return m; }
static vector<TaskPtr>& registryLatar() {
    static vector<TaskPtr> r; return r;
}
static size_t bersihkanRegistryLatar() {
    lock_guard<mutex> lk(registryLatarMutex());
    auto& reg = registryLatar();
    size_t sebelum = reg.size();
    reg.erase(remove_if(reg.begin(), reg.end(), [](const TaskPtr& t) {
        return t && t->selesai.load(memory_order_acquire) && (!t->galat || t->galatDitangani.load());
    }), reg.end());
    return sebelum - reg.size();
}
static Nilai ns_jalankan_latar(function<Nilai()> fn) {
    auto t = make_shared<TaskStateMohede>();
    {
        lock_guard<mutex> lk(registryLatarMutex());
        auto& reg = registryLatar();
        if (reg.size() > 64) {
            reg.erase(remove_if(reg.begin(), reg.end(), [](const TaskPtr& x) {
                return x && x->selesai.load(memory_order_acquire) && (!x->galat || x->galatDitangani.load());
            }), reg.end());
        }
        reg.push_back(t);
    }
    kolamKerjaMohede().kirim([t, fn = move(fn)]() mutable {
        if (!t->dibatalkan.load(memory_order_acquire)) {
            try { t->hasil = fn(); }
            catch (...) { t->galat = current_exception(); }
        }
        {
            lock_guard<mutex> lk(t->joinMtx);
            t->selesai.store(true, memory_order_release);
        }
        t->doneCv.notify_all();
    });
    return nilaiTask(t);
}
static void tungguSemuaLatar() {
    exception_ptr first;
    // Tugas yang sedang ditunggu dapat mendaftarkan tugas baru.
    while (true) {
        vector<TaskPtr> tasks;
        {
            lock_guard<mutex> lk(registryLatarMutex());
            tasks.swap(registryLatar());
        }
        if (tasks.empty()) break;
        for (auto& t : tasks) {
            t->gabung();
            if (!first && t->galat && !t->galatDitangani.load()) first = t->galat;
        }
    }
    if (first) rethrow_exception(first);
}
static Nilai tungguNilai(const Nilai& v) {
    if (v.isTask()) {
        auto t = ambilTask(v);
        t->gabung();
        if (t->galat) {
            t->galatDitangani = true;
            rethrow_exception(t->galat);
        }
        return t->hasil;
    }
    if (v.isSaluran()) return ambilSaluran(v)->terimaNilai();
    return v;
}

[[noreturn]] static void gagal(const string& msg) {
    throw runtime_error(msg);
}

struct KedalamanRekursiGuard {
    static constexpr int BATAS = 1024;
    static inline thread_local int kedalaman = 0;
    KedalamanRekursiGuard() {
        if (++kedalaman > BATAS) {
            --kedalaman;
            gagal("Kedalaman rekursi maksimum terlampaui (batas 1024)");
        }
    }
    ~KedalamanRekursiGuard() { --kedalaman; }
};

// --- OOP Native v2.1: kelas, warisi, ini, induk, adalah ---
struct ObjekKelasMohede {
    string namaKelas;
    string idKelas;
    map<string, Nilai> fields;
};
struct RefKelasMohede {
    string namaKelas;
    string idKelas;
    function<Nilai(const vector<Nilai>&)> ctor;
};
using ObjekKelasPtr = shared_ptr<ObjekKelasMohede>;
using RefKelasPtr = shared_ptr<RefKelasMohede>;
using MetodeKelasFn = function<Nilai(const Nilai&, const vector<Nilai>&)>;
struct InfoKelasMohede {
    string namaKelas;
    string idInduk;
    map<string, MetodeKelasFn> metode;
    set<string> sifat;
};
static map<string, InfoKelasMohede>& registriKelas() {
    static map<string, InfoKelasMohede> reg;
    return reg;
}
static Nilai nilaiObjekKelas(const ObjekKelasPtr& o) {
    Nilai n; n.data = shared_ptr<void>(o); n.tagEkstra = 3; return n;
}
static Nilai nilaiRefKelas(const string& nama, const string& id,
                           function<Nilai(const vector<Nilai>&)> ctor) {
    auto r = make_shared<RefKelasMohede>();
    r->namaKelas = nama;
    r->idKelas = id;
    r->ctor = move(ctor);
    Nilai n; n.data = shared_ptr<void>(r); n.tagEkstra = 4; return n;
}
static ObjekKelasPtr ambilObjekKelas(const Nilai& v) {
    return static_pointer_cast<ObjekKelasMohede>(
        get<shared_ptr<void>>(v.data));
}
static RefKelasPtr ambilRefKelas(const Nilai& v) {
    return static_pointer_cast<RefKelasMohede>(
        get<shared_ptr<void>>(v.data));
}
static bool adalahSubkelasId(const string& childId, const string& targetId) {
    string cur = childId;
    auto& reg = registriKelas();
    int guard = 0;
    while (!cur.empty() && guard++ < 256) {
        if (cur == targetId) return true;
        auto it = reg.find(cur);
        if (it == reg.end()) break;
        cur = it->second.idInduk;
    }
    return false;
}
static const MetodeKelasFn* cariMetodeKelas(const string& startId, const string& name) {
    string cur = startId;
    auto& reg = registriKelas();
    int guard = 0;
    while (!cur.empty() && guard++ < 256) {
        auto it = reg.find(cur);
        if (it == reg.end()) break;
        auto mit = it->second.metode.find(name);
        if (mit != it->second.metode.end()) return &mit->second;
        cur = it->second.idInduk;
    }
    return nullptr;
}
static Nilai panggilMetodeKelasId(const Nilai& inst, const string& startId,
                                  const string& name, const vector<Nilai>& args) {
    const MetodeKelasFn* fn = cariMetodeKelas(startId, name);
    if (!fn) gagal("Method induk '" + name + "' tidak ditemukan");
    return (*fn)(inst, args);
}
static string formatDouble(double v) {
    if (isnan(v)) return "nan";
    if (isinf(v)) return v > 0 ? "inf" : "-inf";
    char buf[64];
    snprintf(buf, sizeof(buf), "%.15g", v);
    return buf;
}
static string tipeNama(const Nilai& v) {
    if (v.isNull()) return "null";
    if (v.isBool()) return "bool";
    if (v.isInt()) return "int";
    if (v.isFloat()) return "float";
    if (v.isString()) return "string";
    if (v.isList()) return "list";
    if (v.isMap()) return "map";
    if (v.isTask()) return "task";
    if (v.isSaluran()) return "saluran";
    if (v.isObjekKelas()) return ambilObjekKelas(v)->namaKelas;
    if (v.isRefKelas()) return "class";
    return "function";
}
static vector<string> pecahCodepoint(const string& s) {
    vector<string> out;
    for (size_t i = 0; i < s.size();) {
        size_t start = i++;
        while (i < s.size() && (static_cast<unsigned char>(s[i]) & 0xC0) == 0x80) i++;
        out.push_back(s.substr(start, i - start));
    }
    return out;
}
static string reprNilai(const Nilai& v, bool nested) {
    if (v.isNull()) return "null";
    if (v.isBool()) return v.asBoolRaw() ? "true" : "false";
    if (v.isInt()) return to_string(v.asIntRaw());
    if (v.isFloat()) return formatDouble(v.asFloatRaw());
    if (v.isString()) {
        const string& s = v.asStringRaw();
        if (!nested) return s;
        string out = "\"";
        for (char c : s) {
            if (c == '"') out += "\\\"";
            else if (c == '\\') out += "\\\\";
            else if (c == '\n') out += "\\n";
            else if (c == '\t') out += "\\t";
            else if (c == '\r') out += "\\r";
            else out += c;
        }
        return out + "\"";
    }
    if (v.isList()) {
        string out = "[";
        bool first = true;
        for (auto& e : v.asList()) {
            if (!first) out += ", ";
            first = false;
            out += reprNilai(e, true);
        }
        return out + "]";
    }
    if (v.isMap()) {
        string out = "{";
        bool first = true;
        for (auto& kv : v.asMap()) {
            if (!first) out += ", ";
            first = false;
            const string& k = kv.first;
            bool ident = !k.empty() && (isalpha((unsigned char)k[0]) || k[0] == '_');
            for (char c : k) ident = ident && (isalnum((unsigned char)c) || c == '_');
            out += ident ? k : reprNilai(Nilai(k), true);
            out += ": " + reprNilai(kv.second, true);
        }
        return out + "}";
    }
    if (v.isTask()) return "<task>";
    if (v.isSaluran()) return "<saluran>";
    if (v.isObjekKelas()) return "<" + ambilObjekKelas(v)->namaKelas + ">";
    if (v.isRefKelas()) return "<kelas " + ambilRefKelas(v)->namaKelas + ">";
    return "<fungsi>";
}
static string teksNilai(const Nilai& v) { return reprNilai(v, false); }
static bool kebenaran(const Nilai& v) {
    if (v.isNull() || (v.isBool() && !v.asBoolRaw())) return false;
    if (v.isInt()) return v.asIntRaw() != 0;
    if (v.isFloat()) return v.asFloatRaw() != 0;
    if (v.isString()) return !v.asStringRaw().empty();
    if (v.isList()) return !v.asList().empty();
    if (v.isMap()) return !v.asMap().empty();
    return true;
}
static double keDouble(const Nilai& v) {
    if (v.isInt()) return (double)v.asIntRaw();
    if (v.isFloat()) return v.asFloatRaw();
    gagal("Operasi membutuhkan angka, mendapat " + tipeNama(v));
}
static long long keIntStrict(const Nilai& v) {
    if (v.isInt()) return v.asIntRaw();
    if (v.isFloat()) {
        double d = v.asFloatRaw();
        if (isfinite(d) && trunc(d) == d && d >= -9.0e18 && d <= 9.0e18)
            return (long long)d;
    }
    gagal("Diharapkan int, mendapat " + tipeNama(v) + " (" + teksNilai(v) + ")");
}
static inline long long keBulatStrict(const Nilai& v) {
    if (v.isInt()) return v.asIntRaw();
    gagal("Tipe tidak cocok: diharapkan bulat, mendapat " + tipeNama(v) +
          " (nilai: " + reprNilai(v, true) + ")");
}
static inline double kePecahanStrict(const Nilai& v) {
    if (v.isFloat()) return v.asFloatRaw();
    if (v.isInt()) return (double)v.asIntRaw();
    gagal("Tipe tidak cocok: diharapkan pecahan, mendapat " + tipeNama(v) +
          " (nilai: " + reprNilai(v, true) + ")");
}
static inline bool keLogikaStrict(const Nilai& v) {
    if (v.isBool()) return v.asBoolRaw();
    gagal("Tipe tidak cocok: diharapkan logika, mendapat " + tipeNama(v) +
          " (nilai: " + reprNilai(v, true) + ")");
}
static inline long long ns_mod_i64(long long x, long long y) {
    if (y == 0) gagal("Modulo dengan nol");
    long long r = y == -1 ? 0 : x % y;  // LLONG_MIN % -1
    if (r != 0 && ((r < 0) != (y < 0))) r += y;
    return r;
}
static inline double ns_div_f64(double x, double y) {
    if (y == 0.0) gagal("Pembagian dengan nol");
    return x / y;
}
static inline long long ns_shl_i64(long long a, long long b) {
    if (b < 0 || b >= 64) gagal("Jumlah geser bit '<<' harus di antara 0 dan 63");
    return static_cast<long long>(static_cast<uint64_t>(a) << static_cast<unsigned>(b));
}
static inline long long ns_shr_i64(long long a, long long b) {
    if (b < 0 || b >= 64) gagal("Jumlah geser bit '>>' harus di antara 0 dan 63");
    return a >> static_cast<unsigned>(b);
}
static inline long long ns_wrap_add_i64(long long a, long long b) {
    return static_cast<long long>(static_cast<uint64_t>(a) + static_cast<uint64_t>(b));
}
static inline long long ns_wrap_sub_i64(long long a, long long b) {
    return static_cast<long long>(static_cast<uint64_t>(a) - static_cast<uint64_t>(b));
}
static inline long long ns_wrap_mul_i64(long long a, long long b) {
    return static_cast<long long>(static_cast<uint64_t>(a) * static_cast<uint64_t>(b));
}
static inline bool dalamRentang(const Nilai& v, const Nilai& lo, const Nilai& hi) {
    if (!lo.isNumber() || !hi.isNumber())
        gagal("Rentang pola '..' membutuhkan batas angka");
    if (!v.isNumber()) return false;
    double dv = keDouble(v);
    return dv >= keDouble(lo) && dv <= keDouble(hi);
}
static string kunciTeks(const Nilai& v) {
    if (v.isString()) return v.asStringRaw();
    if (v.isBool()) return v.asBoolRaw() ? "true" : "false";
    if (v.isNull()) return "null";
    if (v.isInt()) return to_string(v.asIntRaw());
    if (v.isFloat()) return formatDouble(v.asFloatRaw());
    gagal("Kunci map harus string/angka/bool, mendapat " + tipeNama(v));
}
static void cekArity(const string& nama, size_t n, size_t minA, size_t maxA = SIZE_MAX) {
    if (n < minA)
        gagal("Fungsi '" + nama + "' membutuhkan minimal " + to_string(minA) +
              " argumen, diberikan " + to_string(n));
    if (n > maxA)
        gagal("Fungsi '" + nama + "' menerima maksimal " + to_string(maxA) +
              " argumen, diberikan " + to_string(n));
}
static Nilai cekTipe(const Nilai& v, const string& raw) {
    string k = raw;
    for (char& c : k) c = (char)tolower((unsigned char)c);
    bool ok = true;
    if (k == "int" || k == "integer" || k == "bulat") ok = v.isInt();
    else if (k == "float" || k == "pecahan") ok = v.isFloat() || v.isInt();
    else if (k == "number" || k == "angka") ok = v.isNumber();
    else if (k == "string" || k == "teks" || k == "str") ok = v.isString();
    else if (k == "bool" || k == "boolean" || k == "logika") ok = v.isBool();
    else if (k == "list" || k == "array" || k == "daftar") ok = v.isList();
    else if (k == "map" || k == "dict" || k == "objek") ok = v.isMap();
    else if (k == "null" || k == "nil" || k == "kosong") ok = v.isNull();
    else if (k == "tugas" || k == "fn" || k == "fungsi" || k == "function") ok = v.isFunction() || v.isRefKelas();
    else if (k == "any" || k == "semua") ok = true;
    else gagal("Nama tipe tidak dikenal: '" + raw + "'");
    if (!ok)
        gagal("Tipe tidak cocok: diharapkan " + raw + ", mendapat " + tipeNama(v) +
              " (nilai: " + reprNilai(v, true) + ")");
    return v;
}
static Nilai cekTipeKelas(const Nilai& v, const string& targetId, const string& label) {
    if (v.isObjekKelas() && adalahSubkelasId(ambilObjekKelas(v)->idKelas, targetId))
        return v;
    gagal("Tipe tidak cocok: diharapkan " + label + ", mendapat " + tipeNama(v) +
          " (nilai: " + reprNilai(v, true) + ")");
}
static Nilai memenuhiSifat(const Nilai& obj, const string& sifat) {
    if (!obj.isObjekKelas()) return Nilai(false);
    auto& reg = registriKelas();
    string id = ambilObjekKelas(obj)->idKelas;
    for (size_t i = 0; i < reg.size() && !id.empty(); ++i) {
        auto it = reg.find(id);
        if (it == reg.end()) break;
        if (it->second.sifat.count(sifat)) return Nilai(true);
        id = it->second.idInduk;
    }
    return Nilai(false);
}
static Nilai cekSifat(const Nilai& obj, const string& sifat) {
    if (!memenuhiSifat(obj, sifat).asBoolRaw()) gagal("Tipe tidak memenuhi sifat " + sifat);
    return obj;
}
static Nilai ns_adalah(const vector<Nilai>& args) {
    cekArity("adalah", args.size(), 2, 2);
    if (!args[1].isRefKelas())
        gagal("Argumen kedua adalah() harus berupa kelas");
    if (!args[0].isObjekKelas()) return Nilai(false);
    return Nilai(adalahSubkelasId(
        ambilObjekKelas(args[0])->idKelas,
        ambilRefKelas(args[1])->idKelas));
}
static long long ulangHitung(const Nilai& v) {
    if (!v.isNumber()) gagal("'ulangi' butuh jumlah angka");
    long long n = 0;
    if (v.isInt()) {
        n = v.asIntRaw();
    } else {
        double d = v.asFloatRaw();
        if (!isfinite(d) || d < -9.0e18 || d > 9.0e18)
            gagal("'ulangi' butuh jumlah angka valid");
        n = (long long)d;
    }
    if (n < 0) gagal("'ulangi' butuh jumlah >= 0");
    return n;
}
static long long rentangAngka(const Nilai& v, const char* msg) {
    if (!v.isNumber()) gagal(msg);
    if (v.isInt()) return v.asIntRaw();
    double d = v.asFloatRaw();
    if (!isfinite(d) || d < -9.0e18 || d > 9.0e18) gagal(msg);
    return (long long)d;
}
static bool samaNilai(const Nilai& a, const Nilai& b) {
    if (a.isList() && b.isList() &&
        get<shared_ptr<vector<Nilai>>>(a.data) ==
        get<shared_ptr<vector<Nilai>>>(b.data)) return true;
    if (a.isMap() && b.isMap() &&
        get<shared_ptr<map<string, Nilai>>>(a.data) ==
        get<shared_ptr<map<string, Nilai>>>(b.data)) return true;
    if (a.isNumber() && b.isNumber()) {
        long double x = a.isInt() ? (long double)a.asIntRaw()
                                  : (long double)a.asFloatRaw();
        long double y = b.isInt() ? (long double)b.asIntRaw()
                                  : (long double)b.asFloatRaw();
        return x == y;
    }
    if (a.tagEkstra != 0 || b.tagEkstra != 0)
        return a.tagEkstra == b.tagEkstra &&
               get<shared_ptr<void>>(a.data) ==
               get<shared_ptr<void>>(b.data);
    if (a.jenis() != b.jenis()) return false;
    if (a.isNull()) return true;
    if (a.isBool()) return a.asBoolRaw() == b.asBoolRaw();
    if (a.isString()) return a.asStringRaw() == b.asStringRaw();
    if (a.isList()) {
        if (a.asList().size() != b.asList().size()) return false;
        for (size_t i = 0; i < a.asList().size(); i++)
            if (!samaNilai(a.asList()[i], b.asList()[i])) return false;
        return true;
    }
    if (a.isMap()) {
        if (a.asMap().size() != b.asMap().size()) return false;
        for (auto& kv : a.asMap()) {
            auto it = b.asMap().find(kv.first);
            if (it == b.asMap().end() || !samaNilai(kv.second, it->second)) return false;
        }
        return true;
    }
    return false;
}
static int bandingNilai(const Nilai& a, const Nilai& b) {
    if (a.isNumber() && b.isNumber()) {
        long double x = a.isInt() ? (long double)a.asIntRaw() : (long double)a.asFloatRaw();
        long double y = b.isInt() ? (long double)b.asIntRaw() : (long double)b.asFloatRaw();
        return x < y ? -1 : (x > y ? 1 : 0);
    }
    if (a.isString() && b.isString()) {
        int c = a.asStringRaw().compare(b.asStringRaw());
        return c < 0 ? -1 : (c > 0 ? 1 : 0);
    }
    gagal("Perbandingan tidak mendukung tipe " + tipeNama(a) + " dan " + tipeNama(b));
}
static inline bool ltNilai(const Nilai& a, const Nilai& b) {
    if (a.isInt() && b.isInt()) [[likely]] return a.asIntRaw() < b.asIntRaw();
    return bandingNilai(a, b) < 0;
}
static inline bool leNilai(const Nilai& a, const Nilai& b) {
    if (a.isInt() && b.isInt()) [[likely]] return a.asIntRaw() <= b.asIntRaw();
    return bandingNilai(a, b) <= 0;
}
static inline bool gtNilai(const Nilai& a, const Nilai& b) {
    if (a.isInt() && b.isInt()) [[likely]] return a.asIntRaw() > b.asIntRaw();
    return bandingNilai(a, b) > 0;
}
static inline bool geNilai(const Nilai& a, const Nilai& b) {
    if (a.isInt() && b.isInt()) [[likely]] return a.asIntRaw() >= b.asIntRaw();
    return bandingNilai(a, b) >= 0;
}
static bool bandingkan(const Nilai& a, const Nilai& b, const string& op) {
    int c = bandingNilai(a, b);
    if (op == "<") return c < 0;
    if (op == "<=") return c <= 0;
    if (op == ">") return c > 0;
    return c >= 0;
}
static bool mengandung(const Nilai& container, const Nilai& item) {
    if (container.isList()) {
        for (auto& e : container.asList()) if (samaNilai(e, item)) return true;
        return false;
    }
    if (container.isMap()) {
        if (!item.isString() && !item.isNumber() && !item.isBool() && !item.isNull())
            gagal("Kunci map tidak valid");
        return container.asMap().count(kunciTeks(item)) > 0;
    }
    if (container.isString()) {
        if (!item.isString()) gagal("Pencarian di dalam string membutuhkan string");
        return container.asStringRaw().find(item.asStringRaw()) != string::npos;
    }
    gagal("Operator 'in' tidak mendukung tipe " + tipeNama(container));
}
static inline Nilai tambah(const Nilai& a, const Nilai& b) {
    if (a.isInt() && b.isInt()) [[likely]] return Nilai(a.asIntRaw() + b.asIntRaw());
    if (a.isNumber() && b.isNumber()) return Nilai(keDouble(a) + keDouble(b));
    if (a.isString() || b.isString()) return Nilai(teksNilai(a) + teksNilai(b));
    if (a.isList() && b.isList()) {
        vector<Nilai> out = a.asList();
        out.insert(out.end(), b.asList().begin(), b.asList().end());
        return Nilai::daftar(move(out));
    }
    gagal("Operator '+' tidak mendukung tipe " + tipeNama(a) + " dan " + tipeNama(b));
}
static inline Nilai kurang(const Nilai& a, const Nilai& b) {
    if (a.isInt() && b.isInt()) [[likely]] return Nilai(a.asIntRaw() - b.asIntRaw());
    if (a.isNumber() && b.isNumber()) return Nilai(keDouble(a) - keDouble(b));
    gagal("Operator '-' membutuhkan angka");
}
static inline Nilai kali(const Nilai& a, const Nilai& b) {
    if (a.isInt() && b.isInt()) [[likely]] return Nilai(a.asIntRaw() * b.asIntRaw());
    if (a.isNumber() && b.isNumber()) return Nilai(keDouble(a) * keDouble(b));
    if (a.isString() && b.isInt()) {
        string out; long long n = max<long long>(b.asIntRaw(), 0);
        for (long long i = 0; i < n; i++) out += a.asStringRaw();
        return Nilai(out);
    }
    if (a.isInt() && b.isString()) return kali(b, a);
    if (a.isList() && b.isInt()) {
        vector<Nilai> out; long long n = max<long long>(b.asIntRaw(), 0);
        for (long long i = 0; i < n; i++)
            out.insert(out.end(), a.asList().begin(), a.asList().end());
        return Nilai::daftar(move(out));
    }
    if (a.isInt() && b.isList()) return kali(b, a);
    gagal("Operator '*' tidak mendukung tipe " + tipeNama(a) + " dan " + tipeNama(b));
}
static Nilai bagi(const Nilai& a, const Nilai& b) {
    if (!a.isNumber() || !b.isNumber()) gagal("Pembagian membutuhkan angka");
    if (keDouble(b) == 0) gagal("Pembagian dengan nol");
    return Nilai(keDouble(a) / keDouble(b));
}
static Nilai modulo(const Nilai& a, const Nilai& b) {
    if (a.isInt() && b.isInt()) {
        long long x = a.asIntRaw(), y = b.asIntRaw();
        if (y == 0) gagal("Modulo dengan nol");
        long long r = y == -1 ? 0 : x % y;  // LLONG_MIN % -1
        if (r != 0 && ((r < 0) != (y < 0))) r += y;
        return Nilai(r);
    }
    if (a.isNumber() && b.isNumber()) {
        double x = keDouble(a), y = keDouble(b);
        if (y == 0) gagal("Modulo dengan nol");
        double r = fmod(x, y);
        if (r != 0 && ((r < 0) != (y < 0))) r += y;
        return Nilai(r);
    }
    gagal("Modulo membutuhkan angka");
}
static Nilai pangkat(const Nilai& a, const Nilai& b) {
    if (!a.isNumber() || !b.isNumber()) gagal("Pangkat membutuhkan angka");
    if (keDouble(a) == 0.0 && keDouble(b) < 0.0)
        gagal("Tidak dapat menghitung 0 ** pangkat negatif");
#ifdef __SIZEOF_INT128__
    if (a.isInt() && b.isInt() && b.asIntRaw() >= 0) {
        __int128 hasil = 1;
        __int128 base = a.asIntRaw();
        long long e = b.asIntRaw();
        bool overflow = false;
        while (e > 0) {
            if (e & 1) {
                if (base != 0 && (hasil > LLONG_MAX || hasil < LLONG_MIN ||
                    (hasil != 0 && (base > LLONG_MAX || base < LLONG_MIN)))) {
                    overflow = true; break;
                }
                __int128 next = hasil * base;
                if (next < LLONG_MIN || next > LLONG_MAX) { overflow = true; break; }
                hasil = next;
            }
            e >>= 1;
            if (e > 0) {
                if (base > 3037000499LL || base < -3037000499LL) {
                    overflow = true; break;
                }
                base *= base;
            }
        }
        if (!overflow) return Nilai((long long)hasil);
    }
#endif
    double da = keDouble(a), db = keDouble(b);
    double r = pow(da, db);
    if (isnan(r)) gagal("Hasil pangkat bukan bilangan real");
    if (isinf(r) && isfinite(da) && isfinite(db)) gagal("Hasil pangkat terlalu besar (overflow)");
    return Nilai(r);
}
static Nilai negasi(const Nilai& a) {
    if (a.isInt()) return Nilai(static_cast<long long>(0ULL - static_cast<uint64_t>(a.asIntRaw())));
    if (a.isFloat()) return Nilai(-a.asFloatRaw());
    gagal("Unary '-' membutuhkan angka");
}
static Nilai positif(const Nilai& a) {
    if (a.isNumber()) return a;
    gagal("Unary '+' membutuhkan angka");
}
static inline Nilai bitNot(const Nilai& a) {
    if (!a.isInt()) gagal("Unary '~' membutuhkan bilangan bulat");
    return Nilai(static_cast<long long>(~static_cast<uint64_t>(a.asIntRaw())));
}
static inline Nilai bitDan(const Nilai& a, const Nilai& b) {
    if (!a.isInt() || !b.isInt()) gagal("Operator '&' membutuhkan bilangan bulat");
    return Nilai(static_cast<long long>(static_cast<uint64_t>(a.asIntRaw()) & static_cast<uint64_t>(b.asIntRaw())));
}
static inline Nilai bitAtau(const Nilai& a, const Nilai& b) {
    if (!a.isInt() || !b.isInt()) gagal("Operator '|' membutuhkan bilangan bulat");
    return Nilai(static_cast<long long>(static_cast<uint64_t>(a.asIntRaw()) | static_cast<uint64_t>(b.asIntRaw())));
}
static inline Nilai bitXor(const Nilai& a, const Nilai& b) {
    if (!a.isInt() || !b.isInt()) gagal("Operator '^' membutuhkan bilangan bulat");
    return Nilai(static_cast<long long>(static_cast<uint64_t>(a.asIntRaw()) ^ static_cast<uint64_t>(b.asIntRaw())));
}
static inline Nilai bitGeserKiri(const Nilai& a, const Nilai& b) {
    if (!a.isInt() || !b.isInt()) gagal("Operator '<<' membutuhkan bilangan bulat");
    return Nilai(ns_shl_i64(a.asIntRaw(), b.asIntRaw()));
}
static inline Nilai bitGeserKanan(const Nilai& a, const Nilai& b) {
    if (!a.isInt() || !b.isInt()) gagal("Operator '>>' membutuhkan bilangan bulat");
    return Nilai(ns_shr_i64(a.asIntRaw(), b.asIntRaw()));
}
static inline Nilai bungkusTambah(const Nilai& a, const Nilai& b) {
    if (!a.isInt() || !b.isInt()) gagal("Operator '+%' membutuhkan bilangan bulat");
    return Nilai(ns_wrap_add_i64(a.asIntRaw(), b.asIntRaw()));
}
static inline Nilai bungkusKurang(const Nilai& a, const Nilai& b) {
    if (!a.isInt() || !b.isInt()) gagal("Operator '-%' membutuhkan bilangan bulat");
    return Nilai(ns_wrap_sub_i64(a.asIntRaw(), b.asIntRaw()));
}
static inline Nilai bungkusKali(const Nilai& a, const Nilai& b) {
    if (!a.isInt() || !b.isInt()) gagal("Operator '*%' membutuhkan bilangan bulat");
    return Nilai(ns_wrap_mul_i64(a.asIntRaw(), b.asIntRaw()));
}
static inline Nilai incDecAngka(const Nilai& a, long long delta) {
    if (a.isInt()) return Nilai(a.asIntRaw() + delta);
    if (a.isFloat()) return Nilai(a.asFloatRaw() + static_cast<double>(delta));
    gagal("Operator '++/--' membutuhkan angka");
}
static long long indeksNormal(long long idx, long long len, const string& label) {
    long long pos = idx >= 0 ? idx : len + idx;
    if (pos < 0 || pos >= len)
        gagal("Indeks " + to_string(idx) + " di luar jangkauan " + label +
              " (panjang " + to_string(len) + ")");
    return pos;
}
static Nilai ambilIndeks(const Nilai& obj, const Nilai& idx) {
    if (obj.isList()) {
        long long i = keIntStrict(idx);
        return obj.asList()[indeksNormal(i, (long long)obj.asList().size(), "list")];
    }
    if (obj.isString()) {
        long long i = keIntStrict(idx);
        auto chars = pecahCodepoint(obj.asStringRaw());
        return Nilai(chars[indeksNormal(i, (long long)chars.size(), "string")]);
    }
    if (obj.isMap()) {
        string key = kunciTeks(idx);
        auto it = obj.asMap().find(key);
        if (it == obj.asMap().end()) gagal("Kunci " + key + " tidak ditemukan pada map");
        return it->second;
    }
    gagal("Tipe " + tipeNama(obj) + " tidak dapat diindeks");
}
static Nilai tetapkanIndeks(const Nilai& obj, const Nilai& idx, const Nilai& val) {
    if (obj.isList()) {
        long long i = keIntStrict(idx);
        obj.asList()[indeksNormal(i, (long long)obj.asList().size(), "list")] = val;
        return val;
    }
    if (obj.isString()) gagal("String bersifat immutable dan tidak dapat diubah melalui indeks");
    if (obj.isMap()) { obj.asMap()[kunciTeks(idx)] = val; return val; }
    gagal("Tipe " + tipeNama(obj) + " tidak dapat ditetapkan melalui indeks");
}
static vector<Nilai> daftarItem(const Nilai& obj) {
    if (obj.isList()) return obj.asList();
    if (obj.isString()) {
        vector<Nilai> out;
        for (auto& c : pecahCodepoint(obj.asStringRaw())) out.push_back(Nilai(c));
        return out;
    }
    if (obj.isMap()) {
        vector<Nilai> out;
        for (auto& kv : obj.asMap()) out.push_back(Nilai(kv.first));
        return out;
    }
    gagal("Tipe " + tipeNama(obj) + " tidak dapat diulang (gunakan list, string, atau map)");
}
static inline Nilai panggilNilai(const Nilai& callee, const vector<Nilai>& args) {
    if (callee.isRefKelas()) return ambilRefKelas(callee)->ctor(args);
    if (!callee.isFunction()) gagal(teksNilai(callee) + " (tipe " + tipeNama(callee) + ") tidak dapat dipanggil");
    return (*get<Nilai::FnPtr>(callee.data))(args);
}
static Nilai panggilMethod(const Nilai& obj, const string& name, const vector<Nilai>& args);
static bool adalahMethod(const Nilai& obj, const string& name) {
    static const set<string> listM = {
        "push","pop","len","length","contains","includes","index","join",
        "peta","map","saring","filter","lipat","reduce","urut","sort",
        "balik","reverse","irisan","slice","jumlah","sum"
    };
    static const set<string> strM = {"upper","lower","trim","len","length","split","contains","includes","replace","ganti","potong","startswith","endswith"};
    static const set<string> mapM = {"keys","values","get","len","length","contains","includes"};
    static const set<string> taskM = {"tunggu","wait","join","hasil","result","selesai","done","isSelesai","batal","cancel","galat","error"};
    static const set<string> salM = {"kirim","send","masukkan","terima","recv","ambil","cobaKirim","cobaTerima","tutup","close","panjang","size","ukuran"};
    if (obj.isList()) return listM.count(name) > 0;
    if (obj.isString()) return strM.count(name) > 0;
    if (obj.isMap()) return mapM.count(name) > 0;
    if (obj.isTask()) return taskM.count(name) > 0;
    if (obj.isSaluran()) return salM.count(name) > 0;
    return false;
}
static Nilai ambilAnggota(const Nilai& obj, const string& name) {
    if (obj.isObjekKelas()) {
        auto o = ambilObjekKelas(obj);
        auto it = o->fields.find(name);
        if (it != o->fields.end()) return it->second;
        if (auto fn = cariMetodeKelas(o->idKelas, name)) {
            MetodeKelasFn mfn = *fn;
            return Nilai(function<Nilai(const vector<Nilai>&)>(
                [obj, mfn](const vector<Nilai>& a) { return mfn(obj, a); }));
        }
        gagal("Anggota '" + name + "' tidak ditemukan pada " + o->namaKelas);
    }
    if (obj.isMap()) {
        auto it = obj.asMap().find(name);
        if (it != obj.asMap().end()) return it->second;
        if (adalahMethod(obj, name))
            return Nilai(function<Nilai(const vector<Nilai>&)>(
                [obj, name](const vector<Nilai>& a) { return panggilMethod(obj, name, a); }));
        gagal("Kunci '" + name + "' tidak ditemukan pada map");
    }
    if (obj.isSaluran()) {
        auto s = ambilSaluran(obj);
        if (name == "kapasitas" || name == "capacity") return Nilai((long long)s->cap);
        if (name == "ditutup" || name == "closed") {
            lock_guard<mutex> lk(s->m);
            return Nilai(s->closed);
        }
        if (name == "ukuran" || name == "size") {
            lock_guard<mutex> lk(s->m);
            return Nilai((long long)s->q.size());
        }
    }
    if (adalahMethod(obj, name))
        return Nilai(function<Nilai(const vector<Nilai>&)>(
            [obj, name](const vector<Nilai>& a) { return panggilMethod(obj, name, a); }));
    gagal("Tipe " + tipeNama(obj) + " tidak memiliki anggota '" + name + "'");
}
static Nilai tetapkanAnggota(const Nilai& obj, const string& name, const Nilai& val) {
    if (obj.isObjekKelas()) { ambilObjekKelas(obj)->fields[name] = val; return val; }
    if (obj.isMap()) { obj.asMap()[name] = val; return val; }
    gagal("Tidak dapat menetapkan anggota pada tipe " + tipeNama(obj));
}
static string trimStr(const string& s) {
    size_t a = s.find_first_not_of(" \t\r\n");
    if (a == string::npos) return "";
    size_t b = s.find_last_not_of(" \t\r\n");
    return s.substr(a, b - a + 1);
}
static vector<string> splitStr(const string& s, const string& sep) {
    vector<string> out;
    if (sep.empty()) return pecahCodepoint(s);
    size_t pos = 0;
    while (true) {
        size_t hit = s.find(sep, pos);
        if (hit == string::npos) { out.push_back(s.substr(pos)); break; }
        out.push_back(s.substr(pos, hit - pos));
        pos = hit + sep.size();
    }
    return out;
}
static Nilai panggilMethod(const Nilai& obj, const string& name, const vector<Nilai>& args) {
    if (obj.isObjekKelas()) {
        auto o = ambilObjekKelas(obj);
        auto fit = o->fields.find(name);
        if (fit != o->fields.end() && (fit->second.isFunction() || fit->second.isRefKelas()))
            return panggilNilai(fit->second, args);
        if (auto fn = cariMetodeKelas(o->idKelas, name))
            return (*fn)(obj, args);
        gagal("Method '" + name + "' tidak tersedia untuk tipe " + o->namaKelas);
    }
    if (obj.isTask()) {
        auto t = ambilTask(obj);
        if (name == "tunggu" || name == "wait" || name == "join" ||
            name == "hasil" || name == "result") {
            t->gabung();
            if (t->galat) {
                t->galatDitangani = true;
                rethrow_exception(t->galat);
            }
            return t->hasil;
        }
        if (name == "selesai" || name == "done" || name == "isSelesai")
            return Nilai(t->selesai.load());
        if (name == "batal" || name == "cancel") {
            t->dibatalkan = true;
            return Nilai(true);
        }
        if (name == "galat" || name == "error") {
            if (!t->selesai.load() || !t->galat) return Nilai();
            t->galatDitangani = true;
            try { rethrow_exception(t->galat); }
            catch (const std::exception& e) { return Nilai(string(e.what())); }
            catch (...) { return Nilai(string("error latar")); }
        }
        gagal("Method task '" + name + "' tidak dikenal");
    }
    if (obj.isSaluran()) {
        auto s = ambilSaluran(obj);
        if (name == "kirim" || name == "send" || name == "masukkan") {
            if (args.empty()) gagal("saluran.kirim(value) butuh nilai");
            return Nilai(s->kirimNilai(args[0]));
        }
        if (name == "terima" || name == "recv" || name == "ambil")
            return s->terimaNilai();
        if (name == "cobaKirim") {
            if (args.empty()) return Nilai(false);
            lock_guard<mutex> lk(s->m);
            if (s->closed || (s->cap > 0 && s->q.size() >= s->cap))
                return Nilai(false);
            s->q.push(args[0]);
            s->cv.notify_all();
            return Nilai(true);
        }
        if (name == "cobaTerima") {
            lock_guard<mutex> lk(s->m);
            if (s->q.empty()) return Nilai();
            Nilai v = s->q.front(); s->q.pop();
            s->cv.notify_all();
            return v;
        }
        if (name == "tutup" || name == "close") {
            { lock_guard<mutex> lk(s->m); s->closed = true; }
            s->cv.notify_all();
            return Nilai(true);
        }
        if (name == "panjang" || name == "size" || name == "ukuran") {
            lock_guard<mutex> lk(s->m);
            return Nilai((long long)s->q.size());
        }
        gagal("Method saluran '" + name + "' tidak dikenal");
    }
    if (obj.isList()) {
        if (name == "push") {
            if (args.empty()) gagal("Method 'push' membutuhkan minimal 1 argumen");
            for (auto& a : args) obj.asList().push_back(a);
            return obj;
        }
        if (name == "pop") {
            if (obj.asList().empty()) gagal("pop dari list kosong");
            long long i = args.empty() ? -1 : keIntStrict(args[0]);
            long long pos = indeksNormal(i, (long long)obj.asList().size(), "list");
            Nilai v = obj.asList()[pos];
            obj.asList().erase(obj.asList().begin() + pos);
            return v;
        }
        if (name == "len" || name == "length") return Nilai((long long)obj.asList().size());
        if (name == "contains" || name == "includes") {
            if (args.size() < 1) gagal("Method 'contains' butuh argumen");
            for (auto& e : obj.asList()) if (samaNilai(e, args[0])) return Nilai(true);
            return Nilai(false);
        }
        if (name == "index") {
            if (args.size() < 1) gagal("Method 'index' butuh argumen");
            for (size_t i = 0; i < obj.asList().size(); i++)
                if (samaNilai(obj.asList()[i], args[0])) return Nilai((long long)i);
            return Nilai(-1LL);
        }
        if (name == "join") {
            string sep = args.empty() ? ", " : teksNilai(args[0]);
            string out; bool first = true;
            for (auto& e : obj.asList()) { if (!first) out += sep; first = false; out += teksNilai(e); }
            return Nilai(out);
        }
        if (name == "peta" || name == "map") {
            if (args.size() != 1) gagal("Method 'peta' membutuhkan 1 argumen fungsi");
            vector<Nilai> out;
            out.reserve(obj.asList().size());
            for (const auto& e : obj.asList()) out.push_back(panggilNilai(args[0], {e}));
            return Nilai::daftar(move(out));
        }
        if (name == "saring" || name == "filter") {
            if (args.size() != 1) gagal("Method 'saring' membutuhkan 1 argumen fungsi");
            vector<Nilai> out;
            for (const auto& e : obj.asList()) if (kebenaran(panggilNilai(args[0], {e}))) out.push_back(e);
            return Nilai::daftar(move(out));
        }
        if (name == "lipat" || name == "reduce") {
            if (args.empty() || args.size() > 2) gagal("Method 'lipat' membutuhkan 1 atau 2 argumen");
            const auto& xs = obj.asList();
            Nilai acc;
            size_t start = 0;
            if (args.size() == 2) { acc = args[1]; }
            else {
                if (xs.empty()) gagal("lipat/reduce pada list kosong membutuhkan nilai awal");
                acc = xs[0];
                start = 1;
            }
            for (size_t i = start; i < xs.size(); i++) acc = panggilNilai(args[0], {acc, xs[i]});
            return acc;
        }
        if (name == "urut" || name == "sort") {
            vector<Nilai> out = obj.asList();
            if (args.size() == 1) {
                sort(out.begin(), out.end(), [&](const Nilai& a, const Nilai& b) {
                    return bandingNilai(panggilNilai(args[0], {a}), panggilNilai(args[0], {b})) < 0;
                });
            } else {
                sort(out.begin(), out.end(), [](const Nilai& a, const Nilai& b) {
                    return bandingNilai(a, b) < 0;
                });
            }
            return Nilai::daftar(move(out));
        }
        if (name == "balik" || name == "reverse") {
            vector<Nilai> out(obj.asList().rbegin(), obj.asList().rend());
            return Nilai::daftar(move(out));
        }
        if (name == "irisan" || name == "slice") {
            if (args.empty() || args.size() > 2) gagal("Method 'irisan' membutuhkan 1 atau 2 argumen");
            long long sz = (long long)obj.asList().size();
            long long a = keIntStrict(args[0]);
            long long b = args.size() == 2 ? keIntStrict(args[1]) : sz;
            if (a < 0) a = max(0LL, sz + a);
            if (b < 0) b = max(0LL, sz + b);
            a = min(sz, max(0LL, a));
            b = min(sz, max(0LL, b));
            vector<Nilai> out;
            for (long long i = a; i < b; i++) out.push_back(obj.asList()[(size_t)i]);
            return Nilai::daftar(move(out));
        }
        if (name == "jumlah" || name == "sum") {
            Nilai total(0LL);
            for (const auto& e : obj.asList()) {
                if (!e.isNumber()) gagal("jumlah/sum membutuhkan daftar angka");
                total = tambah(total, e);
            }
            return total;
        }
    }
    if (obj.isString()) {
        const string& s = obj.asStringRaw();
        if (name == "upper") { string o = s; for (char& c : o) c = toupper((unsigned char)c); return Nilai(o); }
        if (name == "lower") { string o = s; for (char& c : o) c = tolower((unsigned char)c); return Nilai(o); }
        if (name == "trim") return Nilai(trimStr(s));
        if (name == "len" || name == "length") return Nilai((long long)pecahCodepoint(s).size());
        if (name == "split") {
            vector<Nilai> out;
            if (args.empty()) {
                stringstream ss(s); string tok;
                while (ss >> tok) out.push_back(Nilai(tok));
            } else {
                if (!args[0].isString()) gagal("Pemisah split harus string");
                for (auto& p : splitStr(s, args[0].asStringRaw())) out.push_back(Nilai(p));
            }
            return Nilai::daftar(move(out));
        }
        if (name == "contains" || name == "includes") {
            if (args.empty() || !args[0].isString()) gagal("Pencarian string membutuhkan string");
            return Nilai(s.find(args[0].asStringRaw()) != string::npos);
        }
        if (name == "potong") {
            if (args.empty() || args.size() > 2) gagal("potong membutuhkan 1-2 indeks int");
            auto chars = pecahCodepoint(s);
            long long n = (long long)chars.size();
            auto normal = [&](long long v, long long def) {
                long long x = v < 0 ? n + v : v;
                if (x < 0) x = 0;
                if (x > n) x = n;
                (void)def;
                return x;
            };
            long long a = normal(keIntStrict(args[0]), 0);
            long long b = args.size() > 1 ? normal(keIntStrict(args[1]), n) : n;
            string out;
            for (long long i = a; i < b; i++) out += chars[(size_t)i];
            return Nilai(out);
        }
        if (name == "replace" || name == "ganti") {
            if (args.size() < 2 || !args[0].isString() || !args[1].isString()) gagal("replace/ganti membutuhkan 2 string");
            const string& lama = args[0].asStringRaw();
            const string& baru = args[1].asStringRaw();
            if (lama.empty()) {
                string out = baru;
                for (auto& ch : pecahCodepoint(s)) out += ch + baru;
                return Nilai(out);
            }
            string out; size_t pos = 0;
            while (true) {
                size_t hit = s.find(lama, pos);
                if (hit == string::npos) { out += s.substr(pos); break; }
                out += s.substr(pos, hit - pos) + baru;
                pos = hit + lama.size();
            }
            return Nilai(out);
        }
        if (name == "startswith") {
            if (args.empty()) gagal("startswith butuh awalan");
            string p = teksNilai(args[0]);
            return Nilai(s.rfind(p, 0) == 0);
        }
        if (name == "endswith") {
            if (args.empty()) gagal("endswith butuh akhiran");
            string p = teksNilai(args[0]);
            return Nilai(s.size() >= p.size() && s.compare(s.size() - p.size(), p.size(), p) == 0);
        }
    }
    if (obj.isMap()) {
        auto it = obj.asMap().find(name);
        if (it != obj.asMap().end() && (it->second.isFunction() || it->second.isRefKelas()))
            return panggilNilai(it->second, args);
        if (name == "keys") { vector<Nilai> o; for (auto& kv : obj.asMap()) o.push_back(Nilai(kv.first)); return Nilai::daftar(move(o)); }
        if (name == "values") { vector<Nilai> o; for (auto& kv : obj.asMap()) o.push_back(kv.second); return Nilai::daftar(move(o)); }
        if (name == "get") {
            if (args.empty()) gagal("Method 'get' butuh kunci");
            string key = kunciTeks(args[0]);
            auto it = obj.asMap().find(key);
            if (it != obj.asMap().end()) return it->second;
            return args.size() > 1 ? args[1] : Nilai();
        }
        if (name == "len" || name == "length") return Nilai((long long)obj.asMap().size());
        if (name == "contains" || name == "includes") {
            if (args.empty()) gagal("Method 'contains' butuh kunci");
            return Nilai(obj.asMap().count(kunciTeks(args[0])) > 0);
        }
    }
    gagal("Method '" + name + "' tidak tersedia untuk tipe " + tipeNama(obj));
}
static double parseDoubleStrict(const string& raw, const string& apa) {
    string s = trimStr(raw);
    string cleaned;
    for (char c : s) if (c != '_') cleaned += c;
    try {
        size_t pos = 0;
        double v = stod(cleaned, &pos);
        if (pos != cleaned.size()) throw invalid_argument("sisa");
        return v;
    } catch (...) {
        gagal("Tidak dapat mengubah string '" + raw + "' menjadi " + apa);
    }
}
static Nilai ns_cetak(const vector<Nilai>& args) {
    for (size_t i = 0; i < args.size(); i++) {
        if (i) cout << ' ';
        cout << teksNilai(args[i]);
    }
    cout << "\n";
    return Nilai();
}
static Nilai ns_len(const vector<Nilai>& args) {
    cekArity("len", args.size(), 1, 1);
    const Nilai& v = args[0];
    if (v.isString()) return Nilai((long long)pecahCodepoint(v.asStringRaw()).size());
    if (v.isList()) return Nilai((long long)v.asList().size());
    if (v.isMap()) return Nilai((long long)v.asMap().size());
    gagal("len membutuhkan string/list/map, mendapat " + tipeNama(v));
}
static Nilai ns_type(const vector<Nilai>& args) { cekArity("type", args.size(), 1, 1); return Nilai(tipeNama(args[0])); }
static Nilai ns_teks(const vector<Nilai>& args) { cekArity("str", args.size(), 1, 1); return Nilai(teksNilai(args[0])); }
static Nilai ns_int(const vector<Nilai>& args) {
    cekArity("int", args.size(), 1, 1);
    const Nilai& v = args[0];
    if (v.isInt()) return v;
    if (v.isFloat()) {
        double d = v.asFloatRaw();
        if (!isfinite(d)) gagal("int tidak dapat mengubah nilai tak hingga/NaN");
        return Nilai((long long)d);
    }
    if (v.isString()) {
        double d = parseDoubleStrict(v.asStringRaw(), "int");
        if (!isfinite(d)) gagal("Tidak dapat mengubah string '" + v.asStringRaw() + "' menjadi int");
        return Nilai((long long)d);
    }
    gagal("int tidak mendukung tipe " + tipeNama(v));
}
static Nilai ns_float(const vector<Nilai>& args) {
    cekArity("float", args.size(), 1, 1);
    const Nilai& v = args[0];
    if (v.isNumber()) return Nilai(keDouble(v));
    if (v.isString()) return Nilai(parseDoubleStrict(v.asStringRaw(), "float"));
    gagal("float tidak mendukung tipe " + tipeNama(v));
}
static Nilai ns_bool(const vector<Nilai>& args) { cekArity("bool", args.size(), 1, 1); return Nilai(kebenaran(args[0])); }
static Nilai ns_input(const vector<Nilai>& args) {
    cekArity("input", args.size(), 0, 1);
    if (!args.empty()) cout << teksNilai(args[0]) << flush;
    string line;
    if (!std::getline(cin, line)) gagal("Input berakhir (EOF)");
    return Nilai(line);
}
static Nilai ns_range(const vector<Nilai>& args) {
    cekArity("range", args.size(), 1, 3);
    long long start = 0, stop, step = 1;
    if (args.size() == 1) stop = keIntStrict(args[0]);
    else if (args.size() == 2) { start = keIntStrict(args[0]); stop = keIntStrict(args[1]); }
    else { start = keIntStrict(args[0]); stop = keIntStrict(args[1]); step = keIntStrict(args[2]); }
    if (step == 0) gagal("Langkah range tidak boleh nol");
    vector<Nilai> out;
    if (step > 0) for (long long i = start; i < stop; i += step) out.push_back(Nilai(i));
    else for (long long i = start; i > stop; i += step) out.push_back(Nilai(i));
    return Nilai::daftar(move(out));
}
static Nilai ns_abs(const vector<Nilai>& args) {
    cekArity("abs", args.size(), 1, 1);
    if (args[0].isInt()) return Nilai(llabs(args[0].asIntRaw()));
    if (args[0].isFloat()) return Nilai(fabs(args[0].asFloatRaw()));
    gagal("abs membutuhkan angka");
}
static Nilai ns_minmax(const vector<Nilai>& args, bool isMin) {
    cekArity(isMin ? "min" : "max", args.size(), 1);
    vector<Nilai> vals;
    if (args.size() == 1 && args[0].isList()) vals = args[0].asList();
    else vals = args;
    if (vals.empty()) gagal("min/max membutuhkan setidaknya 1 nilai");
    Nilai best = vals[0];
    for (size_t i = 1; i < vals.size(); i++) {
        int c = bandingNilai(vals[i], best);
        if ((isMin && c < 0) || (!isMin && c > 0)) best = vals[i];
    }
    return best;
}
static Nilai ns_min(const vector<Nilai>& a) { return ns_minmax(a, true); }
static Nilai ns_max(const vector<Nilai>& a) { return ns_minmax(a, false); }
static Nilai ns_sqrt(const vector<Nilai>& args) {
    cekArity("sqrt", args.size(), 1, 1);
    if (!args[0].isNumber()) gagal("sqrt membutuhkan angka");
    double v = sqrt(keDouble(args[0]));
    if (isnan(v)) gagal("sqrt gagal: domain error");
    return Nilai(v);
}
static Nilai ns_floor(const vector<Nilai>& args) {
    cekArity("floor", args.size(), 1, 1);
    if (!args[0].isNumber()) gagal("floor membutuhkan angka");
    return Nilai((long long)floor(keDouble(args[0])));
}
static Nilai ns_ceil(const vector<Nilai>& args) {
    cekArity("ceil", args.size(), 1, 1);
    if (!args[0].isNumber()) gagal("ceil membutuhkan angka");
    return Nilai((long long)ceil(keDouble(args[0])));
}
static Nilai ns_round(const vector<Nilai>& args) {
    cekArity("round", args.size(), 1, 2);
    if (!args[0].isNumber()) gagal("round membutuhkan angka");
    if (args.size() < 2) return Nilai((long long)nearbyint(keDouble(args[0])));
    long long d = keIntStrict(args[1]);
    double f = pow(10.0, (double)d);
    return Nilai(nearbyint(keDouble(args[0]) * f) / f);
}
static Nilai ns_pow(const vector<Nilai>& args) { cekArity("pow", args.size(), 2, 2); return pangkat(args[0], args[1]); }
static Nilai ns_push(const vector<Nilai>& args) {
    cekArity("push", args.size(), 2);
    if (!args[0].isList()) gagal("push membutuhkan list");
    for (size_t i = 1; i < args.size(); i++) args[0].asList().push_back(args[i]);
    return args[0];
}
static Nilai ns_pop(const vector<Nilai>& args) {
    cekArity("pop", args.size(), 1, 2);
    if (!args[0].isList()) gagal("pop membutuhkan list sebagai argumen pertama");
    vector<Nilai> rest(args.begin() + 1, args.end());
    return panggilMethod(args[0], "pop", rest);
}
static Nilai ns_keys(const vector<Nilai>& args) {
    cekArity("keys", args.size(), 1, 1);
    if (!args[0].isMap()) gagal("keys membutuhkan map");
    return panggilMethod(args[0], "keys", {});
}
static Nilai ns_values(const vector<Nilai>& args) {
    cekArity("values", args.size(), 1, 1);
    if (!args[0].isMap()) gagal("values membutuhkan map");
    return panggilMethod(args[0], "values", {});
}
static Nilai ns_contains(const vector<Nilai>& args) {
    cekArity("contains", args.size(), 2, 2);
    return Nilai(mengandung(args[0], args[1]));
}
static Nilai ns_upper(const vector<Nilai>& args) { cekArity("upper", args.size(), 1, 1); return panggilMethod(args[0], "upper", {}); }
static Nilai ns_lower(const vector<Nilai>& args) { cekArity("lower", args.size(), 1, 1); return panggilMethod(args[0], "lower", {}); }
static Nilai ns_trim(const vector<Nilai>& args) { cekArity("trim", args.size(), 1, 1); return panggilMethod(args[0], "trim", {}); }
static Nilai ns_split(const vector<Nilai>& args) {
    cekArity("split", args.size(), 1, 2);
    vector<Nilai> rest(args.begin() + 1, args.end());
    return panggilMethod(args[0], "split", rest);
}
static Nilai ns_join(const vector<Nilai>& args) {
    cekArity("join", args.size(), 1, 2);
    if (!args[0].isList()) gagal("join membutuhkan list sebagai argumen pertama");
    string sep = args.size() > 1 ? teksNilai(args[1]) : "";
    string out; bool first = true;
    for (auto& e : args[0].asList()) { if (!first) out += sep; first = false; out += teksNilai(e); }
    return Nilai(out);
}
static mt19937_64& rngNs() {
    static thread_local mt19937_64 rng(
        random_device{}() ^ (unsigned long long)chrono::steady_clock::now()
            .time_since_epoch().count());
    return rng;
}
static Nilai ns_randint(const vector<Nilai>& args) {
    cekArity("acakInt", args.size(), 2, 2);
    long long lo = keIntStrict(args[0]), hi = keIntStrict(args[1]);
    if (lo > hi) gagal("Batas acakInt terbalik");
    uniform_int_distribution<long long> dist(lo, hi);
    return Nilai(dist(rngNs()));
}
static Nilai ns_random(const vector<Nilai>& args) {
    cekArity("acak", args.size(), 0, 0);
    uniform_real_distribution<double> dist(0.0, 1.0);
    return Nilai(dist(rngNs()));
}
static Nilai ns_memoriMB(const vector<Nilai>&) {
#ifdef _WIN32
    PROCESS_MEMORY_COUNTERS pmc{};
    pmc.cb = sizeof(pmc);
    if (GetProcessMemoryInfo(GetCurrentProcess(), &pmc, sizeof(pmc)))
        return Nilai((double)pmc.PeakWorkingSetSize / (1024.0 * 1024.0));
    return Nilai(0.0);
#else
#ifdef __linux__
    // ru_maxrss dapat mewarisi puncak proses pemanggil sebelum exec().
    // VmHWM hanya mengukur ruang alamat program yang sedang berjalan.
    std::ifstream status("/proc/self/status");
    std::string baris;
    while (std::getline(status, baris)) {
        if (!baris.starts_with("VmHWM:")) continue;
        std::istringstream angka(baris.substr(6));
        double kib = 0;
        if (angka >> kib && kib > 0) return Nilai(kib / 1024.0);
        break;
    }
#endif
    struct rusage ru{};
    if (getrusage(RUSAGE_SELF, &ru) == 0) {
#ifdef __APPLE__
        return Nilai((double)ru.ru_maxrss / (1024.0 * 1024.0));
#else
        return Nilai((double)ru.ru_maxrss / 1024.0);
#endif
    }
    return Nilai(0.0);
#endif
}
static Nilai ns_kumpul_memori(const vector<Nilai>& args) {
    cekArity("kumpulMemori", args.size(), 0, 0);
    size_t dibersihkan = bersihkanRegistryLatar();
    arenaMohede().reset();
    return Nilai(static_cast<long long>(dibersihkan));
}
static Nilai ns_assert(const vector<Nilai>& args) {
    cekArity("assert", args.size(), 1, 2);
    if (!kebenaran(args[0]))
        gagal(args.size() > 1 ? teksNilai(args[1]) : string("Asersi gagal"));
    return Nilai(true);
}
static Nilai ns_saluran(const vector<Nilai>& args) {
    cekArity("saluran", args.size(), 0, 1);
    long long cap = args.empty() ? 0 : keIntStrict(args[0]);
    if (cap < 0) gagal("Kapasitas saluran harus int >= 0");
    auto s = make_shared<SaluranMohede>();
    s->cap = (size_t)cap;
    return nilaiSaluran(s);
}
static const Nilai* cariField(const Nilai& obj, const string& key) {
    if (!obj.isMap()) return nullptr;
    auto it = obj.asMap().find(key);
    return it == obj.asMap().end() ? nullptr : &it->second;
}
static bool fieldAda(const Nilai& obj, initializer_list<const char*> keys) {
    for (auto k : keys) if (cariField(obj, k)) return true;
    return false;
}
static double fieldAngka(const Nilai& obj, initializer_list<const char*> keys, double def = 0) {
    for (auto k : keys) if (auto p = cariField(obj, k)) return keDouble(*p);
    return def;
}
static bool ns_tabrakan(const Nilai& a, const Nilai& b) {
    bool aCirc = fieldAda(a, {"r", "radius", "jari"}) && !fieldAda(a, {"w", "lebar", "width"});
    bool bCirc = fieldAda(b, {"r", "radius", "jari"}) && !fieldAda(b, {"w", "lebar", "width"});
    double ax = fieldAngka(a, {"x"}), ay = fieldAngka(a, {"y"});
    double bx = fieldAngka(b, {"x"}), by = fieldAngka(b, {"y"});
    if (aCirc && bCirc) {
        double ra = fieldAngka(a, {"r", "radius", "jari"});
        double rb = fieldAngka(b, {"r", "radius", "jari"});
        return hypot(ax - bx, ay - by) <= ra + rb;
    }
    if (aCirc || bCirc) {
        const Nilai& c = aCirc ? a : b;
        const Nilai& r = aCirc ? b : a;
        double cx = fieldAngka(c, {"x"}), cy = fieldAngka(c, {"y"});
        double rad = fieldAngka(c, {"r", "radius", "jari"});
        double rx = fieldAngka(r, {"x"}), ry = fieldAngka(r, {"y"});
        double rw = fieldAngka(r, {"w", "lebar", "width"});
        double rh = fieldAngka(r, {"h", "tinggi", "height"});
        double nx = min(max(cx, rx), rx + rw);
        double ny = min(max(cy, ry), ry + rh);
        return hypot(cx - nx, cy - ny) <= rad;
    }
    double aw = fieldAngka(a, {"w", "lebar", "width"});
    double ah = fieldAngka(a, {"h", "tinggi", "height"});
    double bw = fieldAngka(b, {"w", "lebar", "width"});
    double bh = fieldAngka(b, {"h", "tinggi", "height"});
    return ax < bx + bw && ax + aw > bx && ay < by + bh && ay + ah > by;
}
// --- v1.1.0: Fungsional, Paralel Multi-Core (bebas GIL), Waktu & Berkas Native ---
static Nilai ns_peta(const vector<Nilai>& args) {
    cekArity("peta", args.size(), 2, 2);
    if (!args[0].isList()) gagal("peta membutuhkan daftar sebagai argumen pertama");
    return panggilMethod(args[0], "peta", {args[1]});
}
static Nilai ns_saring(const vector<Nilai>& args) {
    cekArity("saring", args.size(), 2, 2);
    if (!args[0].isList()) gagal("saring membutuhkan daftar sebagai argumen pertama");
    return panggilMethod(args[0], "saring", {args[1]});
}
static Nilai ns_lipat(const vector<Nilai>& args) {
    cekArity("lipat", args.size(), 2, 3);
    if (!args[0].isList()) gagal("lipat membutuhkan daftar sebagai argumen pertama");
    vector<Nilai> rest(args.begin() + 1, args.end());
    return panggilMethod(args[0], "lipat", rest);
}
static Nilai ns_inti_cpu(const vector<Nilai>& args) {
    cekArity("intiCPU", args.size(), 0, 0);
    unsigned hc = thread::hardware_concurrency();
    return Nilai((long long)(hc ? hc : 1u));
}
static Nilai ns_paralel_peta(const vector<Nilai>& args) {
    cekArity("paralelPeta", args.size(), 2, 2);
    if (!args[0].isList()) gagal("paralelPeta membutuhkan daftar sebagai argumen pertama");
    if (!args[1].isFunction()) gagal("paralelPeta membutuhkan fungsi sebagai argumen kedua");
    const auto& src = args[0].asList();
    size_t n = src.size();
    vector<Nilai> out(n);
    if (n == 0) return Nilai::daftar(move(out));
    unsigned hw = thread::hardware_concurrency();
    size_t workers = min<size_t>(n, max<unsigned>(1u, hw ? hw : 4u));
    if (workers <= 1 || n < 2) {
        for (size_t i = 0; i < n; i++) out[i] = panggilNilai(args[1], {src[i]});
        return Nilai::daftar(move(out));
    }
    exception_ptr firstErr = nullptr;
    mutex errMu;
    vector<thread> threads;
    threads.reserve(workers);
    size_t chunk = (n + workers - 1) / workers;
    for (size_t t = 0; t < workers; t++) {
        size_t lo = t * chunk;
        size_t hi = min(n, lo + chunk);
        if (lo >= hi) break;
        threads.emplace_back([&, lo, hi]() {
            try {
                for (size_t i = lo; i < hi; i++) {
                    out[i] = panggilNilai(args[1], {src[i]});
                }
            } catch (...) {
                lock_guard<mutex> lk(errMu);
                if (!firstErr) firstErr = current_exception();
            }
        });
    }
    for (auto& th : threads) th.join();
    if (firstErr) rethrow_exception(firstErr);
    return Nilai::daftar(move(out));
}
static Nilai ns_waktu_sekarang(const vector<Nilai>& args) {
    cekArity("Waktu.sekarang", args.size(), 0, 0);
    auto dur = chrono::system_clock::now().time_since_epoch();
    return Nilai(chrono::duration<double>(dur).count());
}
static Nilai ns_waktu_ms(const vector<Nilai>& args) {
    cekArity("Waktu.ms", args.size(), 0, 0);
    auto dur = chrono::steady_clock::now().time_since_epoch();
    return Nilai(chrono::duration<double, milli>(dur).count());
}
static Nilai ns_waktu_tidur(const vector<Nilai>& args) {
    cekArity("Waktu.tidur", args.size(), 1, 1);
    double s = keDouble(args[0]);
    if (s < 0) gagal("Waktu.tidur membutuhkan angka detik >= 0");
    this_thread::sleep_for(chrono::duration<double>(s));
    return Nilai();
}
static Nilai ns_waktu_tidur_asinkron(const vector<Nilai>& args) {
    cekArity("Waktu.tidurAsinkron", args.size(), 1, 1);
    double s = keDouble(args[0]);
    if (s < 0) gagal("Waktu.tidurAsinkron membutuhkan angka detik >= 0");
    return ns_jalankan_latar([s]() -> Nilai {
        this_thread::sleep_for(chrono::duration<double>(s));
        return Nilai(true);
    });
}
static Nilai ns_waktu_ukur(const vector<Nilai>& args) {
    cekArity("Waktu.ukur", args.size(), 1, 1);
    auto t0 = chrono::steady_clock::now();
    Nilai hasil = panggilNilai(args[0], {});
    auto t1 = chrono::steady_clock::now();
    double ms = chrono::duration<double, milli>(t1 - t0).count();
    return Nilai::peta({{"hasil", hasil}, {"ms", Nilai(ms)}});
}
static filesystem::path u8PathMohede(const string& p) {
    return filesystem::path(u8string(
        reinterpret_cast<const char8_t*>(p.data()), p.size()));
}
static Nilai ns_berkas_baca_teks(const vector<Nilai>& args) {
    cekArity("Berkas.bacaTeks", args.size(), 1, 1);
    string p = teksNilai(args[0]);
    ifstream f(u8PathMohede(p), ios::binary);
    if (!f) gagal("Berkas tidak ditemukan: " + p);
    ostringstream ss;
    ss << f.rdbuf();
    return Nilai(ss.str());
}
static Nilai ns_berkas_tulis_teks(const vector<Nilai>& args) {
    cekArity("Berkas.tulisTeks", args.size(), 2, 2);
    string p = teksNilai(args[0]);
    auto fp = u8PathMohede(p);
    if (fp.has_parent_path()) filesystem::create_directories(fp.parent_path());
    ofstream f(fp, ios::binary | ios::trunc);
    if (!f) gagal("Gagal menulis berkas: " + p);
    f << teksNilai(args[1]);
    return Nilai(true);
}
static Nilai ns_berkas_tambah_teks(const vector<Nilai>& args) {
    cekArity("Berkas.tambahTeks", args.size(), 2, 2);
    string p = teksNilai(args[0]);
    auto fp = u8PathMohede(p);
    if (fp.has_parent_path()) filesystem::create_directories(fp.parent_path());
    ofstream f(fp, ios::binary | ios::app);
    if (!f) gagal("Gagal menambah berkas: " + p);
    f << teksNilai(args[1]);
    return Nilai(true);
}
static Nilai ns_berkas_ada(const vector<Nilai>& args) {
    cekArity("Berkas.ada", args.size(), 1, 1);
    return Nilai(filesystem::exists(u8PathMohede(teksNilai(args[0]))));
}
static Nilai ns_berkas_hapus(const vector<Nilai>& args) {
    cekArity("Berkas.hapus", args.size(), 1, 1);
    string p = teksNilai(args[0]);
    error_code ec;
    auto fp = u8PathMohede(p);
    if (!filesystem::exists(fp, ec)) gagal("File tidak ditemukan: '" + p + "'");
    bool ok = filesystem::remove(fp, ec);
    if (ec || !ok) gagal("Gagal menghapus '" + p + "': " + ec.message());
    return Nilai(true);
}
static Nilai ns_berkas_env(const vector<Nilai>& args) {
    cekArity("Berkas.env", args.size(), 1, 2);
    const char* v = getenv(teksNilai(args[0]).c_str());
    if (v != nullptr) return Nilai(string(v));
    return args.size() > 1 ? args[1] : Nilai(string(""));
}
static Nilai ns_berkas_cwd(const vector<Nilai>& args) {
    cekArity("Berkas.direktoriKerja", args.size(), 0, 0);
    auto u8 = filesystem::current_path().u8string();
    return Nilai(string(reinterpret_cast<const char*>(u8.data()), u8.size()));
}
static string jsonKutipString(const string& s) {
    string out = "\"";
    for (unsigned char c : s) {
        if (c == '"') out += "\\\"";
        else if (c == '\\') out += "\\\\";
        else if (c == '\n') out += "\\n";
        else if (c == '\r') out += "\\r";
        else if (c == '\t') out += "\\t";
        else if (c < 0x20) {
            char buf[8];
            snprintf(buf, sizeof(buf), "\\u%04x", c);
            out += buf;
        } else out += (char)c;
    }
    return out + "\"";
}
static string tulisJsonNilai(const Nilai& v) {
    if (v.isNull()) return "null";
    if (v.isBool()) return v.asBoolRaw() ? "true" : "false";
    if (v.isInt()) return to_string(v.asIntRaw());
    if (v.isFloat()) {
        double d = v.asFloatRaw();
        if (!isfinite(d)) return string("null");
        string s = formatDouble(d);
        if (s.find('.') == string::npos && s.find('e') == string::npos && s.find('E') == string::npos)
            s += ".0";
        return s;
    }
    if (v.isString()) return jsonKutipString(v.asStringRaw());
    if (v.isList()) {
        string out = "[";
        bool first = true;
        for (auto& e : v.asList()) {
            if (!first) out += ",";
            first = false;
            out += tulisJsonNilai(e);
        }
        return out + "]";
    }
    if (v.isMap()) {
        string out = "{";
        bool first = true;
        for (auto& kv : v.asMap()) {
            if (!first) out += ",";
            first = false;
            out += jsonKutipString(kv.first) + ":" + tulisJsonNilai(kv.second);
        }
        return out + "}";
    }
    gagal("Nilai bertipe " + tipeNama(v) + " tidak dapat ditulis sebagai JSON");
}
struct JsonParserMohede {
    const string& s;
    size_t i = 0;
    explicit JsonParserMohede(const string& str) : s(str) {}
    void ws() { while (i < s.size() && isspace((unsigned char)s[i])) i++; }
    char peek() { ws(); return i < s.size() ? s[i] : '\0'; }
    void expect(char c) {
        ws();
        if (i >= s.size() || s[i] != c) gagal(string("JSON tidak valid: diharapkan '") + c + "'");
        i++;
    }
    static void utf8Append(string& out, unsigned int cp) {
        if (cp < 0x80) out += (char)cp;
        else if (cp < 0x800) {
            out += (char)(0xC0 | (cp >> 6));
            out += (char)(0x80 | (cp & 0x3F));
        } else if (cp < 0x10000) {
            out += (char)(0xE0 | (cp >> 12));
            out += (char)(0x80 | ((cp >> 6) & 0x3F));
            out += (char)(0x80 | (cp & 0x3F));
        } else {
            out += (char)(0xF0 | (cp >> 18));
            out += (char)(0x80 | ((cp >> 12) & 0x3F));
            out += (char)(0x80 | ((cp >> 6) & 0x3F));
            out += (char)(0x80 | (cp & 0x3F));
        }
    }
    unsigned int hex4() {
        if (i + 4 > s.size()) gagal("JSON tidak valid: \\u tidak lengkap");
        unsigned int v = 0;
        for (int k = 0; k < 4; k++) {
            char c = s[i++];
            v <<= 4;
            if (c >= '0' && c <= '9') v += (unsigned int)(c - '0');
            else if (c >= 'a' && c <= 'f') v += (unsigned int)(c - 'a' + 10);
            else if (c >= 'A' && c <= 'F') v += (unsigned int)(c - 'A' + 10);
            else gagal("JSON tidak valid: digit hex buruk");
        }
        return v;
    }
    string parseStringRaw() {
        expect('"');
        string out;
        while (i < s.size()) {
            char c = s[i++];
            if (c == '"') return out;
            if (static_cast<unsigned char>(c) < 0x20)
                gagal("JSON tidak valid: karakter kontrol tanpa escape dalam string");
            if (c == '\\') {
                if (i >= s.size()) break;
                char e = s[i++];
                if (e == '"' || e == '\\' || e == '/') out += e;
                else if (e == 'n') out += '\n';
                else if (e == 't') out += '\t';
                else if (e == 'r') out += '\r';
                else if (e == 'b') out += '\b';
                else if (e == 'f') out += '\f';
                else if (e == 'u') {
                    unsigned int cp = hex4();
                    if (cp >= 0xD800 && cp <= 0xDBFF &&
                        i + 1 < s.size() && s[i] == '\\' && s[i + 1] == 'u') {
                        size_t save = i;
                        i += 2;
                        unsigned int lo = hex4();
                        if (lo >= 0xDC00 && lo <= 0xDFFF)
                            cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00);
                        else
                            i = save;
                    }
                    utf8Append(out, cp);
                } else {
                    gagal(string("JSON tidak valid: escape tidak dikenal '\\") + e + "'");
                }
                continue;
            }
            out += c;
        }
        gagal("JSON tidak valid: string tidak ditutup");
    }
    Nilai parseValue() {
        char c = peek();
        if (c == '{') {
            i++;
            map<string, Nilai> m;
            if (peek() == '}') { i++; return Nilai::peta(move(m)); }
            while (true) {
                string key = parseStringRaw();
                expect(':');
                m[key] = parseValue();
                char nxt = peek();
                if (nxt == ',') { i++; continue; }
                if (nxt == '}') { i++; break; }
                gagal("JSON tidak valid: diharapkan ',' atau '}'");
            }
            return Nilai::peta(move(m));
        }
        if (c == '[') {
            i++;
            vector<Nilai> arr;
            if (peek() == ']') { i++; return Nilai::daftar(move(arr)); }
            while (true) {
                arr.push_back(parseValue());
                char nxt = peek();
                if (nxt == ',') { i++; continue; }
                if (nxt == ']') { i++; break; }
                gagal("JSON tidak valid: diharapkan ',' atau ']'");
            }
            return Nilai::daftar(move(arr));
        }
        if (c == '"') return Nilai(parseStringRaw());
        if (s.compare(i, 4, "true") == 0) { i += 4; return Nilai(true); }
        if (s.compare(i, 5, "false") == 0) { i += 5; return Nilai(false); }
        if (s.compare(i, 4, "null") == 0) { i += 4; return Nilai(); }
        size_t start = i;
        bool isFloat = false;
        if (i < s.size() && s[i] == '-') i++;
        if (i >= s.size() || !isdigit((unsigned char)s[i]))
            gagal("JSON tidak valid pada posisi " + to_string(start));
        if (s[i] == '0') {
            i++;
            if (i < s.size() && isdigit((unsigned char)s[i]))
                gagal("JSON tidak valid: nol di depan angka");
        } else {
            while (i < s.size() && isdigit((unsigned char)s[i])) i++;
        }
        if (i < s.size() && s[i] == '.') {
            isFloat = true;
            i++;
            if (i >= s.size() || !isdigit((unsigned char)s[i]))
                gagal("JSON tidak valid: pecahan tanpa digit");
            while (i < s.size() && isdigit((unsigned char)s[i])) i++;
        }
        if (i < s.size() && (s[i] == 'e' || s[i] == 'E')) {
            isFloat = true;
            i++;
            if (i < s.size() && (s[i] == '+' || s[i] == '-')) i++;
            if (i >= s.size() || !isdigit((unsigned char)s[i]))
                gagal("JSON tidak valid: eksponen tanpa digit");
            while (i < s.size() && isdigit((unsigned char)s[i])) i++;
        }
        string num = s.substr(start, i - start);
        try {
            size_t pos = 0;
            if (!isFloat) {
                long long iv = stoll(num, &pos);
                if (pos == num.size()) return Nilai(iv);
            }
            double dv = stod(num, &pos);
            if (pos != num.size() || !isfinite(dv))
                gagal("JSON tidak valid: angka '" + num + "'");
            return Nilai(dv);
        } catch (const std::exception&) {
            gagal("JSON tidak valid: angka '" + num + "'");
        }
    }
};
static string bacaSeluruhBerkas(const string& p) {
    ifstream f(u8PathMohede(p), ios::binary);
    if (!f) gagal("Berkas tidak ditemukan: " + p);
    ostringstream ss;
    ss << f.rdbuf();
    return ss.str();
}
static Nilai ns_berkas_baca_json(const vector<Nilai>& args) {
    cekArity("Berkas.bacaJSON", args.size(), 1, 1);
    string text = bacaSeluruhBerkas(teksNilai(args[0]));
    JsonParserMohede parser(text);
    Nilai v = parser.parseValue();
    parser.ws();
    if (parser.i != text.size()) gagal("JSON tidak valid: sisa setelah nilai");
    return v;
}
static Nilai ns_berkas_tulis_json(const vector<Nilai>& args) {
    cekArity("Berkas.tulisJSON", args.size(), 2, 2);
    string p = teksNilai(args[0]);
    auto fp = u8PathMohede(p);
    if (fp.has_parent_path()) filesystem::create_directories(fp.parent_path());
    ofstream f(fp, ios::binary | ios::trunc);
    if (!f) gagal("Gagal menulis JSON ke: " + p);
    f << tulisJsonNilai(args[1]);
    return Nilai(true);
}
static Nilai ns_berkas_baca_teks_asinkron(const vector<Nilai>& args) {
    cekArity("Berkas.bacaTeksAsinkron", args.size(), 1, 1);
    vector<Nilai> copy = args;
    return ns_jalankan_latar([copy]() -> Nilai { return ns_berkas_baca_teks(copy); });
}
static Nilai ns_berkas_tulis_teks_asinkron(const vector<Nilai>& args) {
    cekArity("Berkas.tulisTeksAsinkron", args.size(), 2, 2);
    vector<Nilai> copy = args;
    return ns_jalankan_latar([copy]() -> Nilai { return ns_berkas_tulis_teks(copy); });
}
static Nilai ns_berkas_baca_json_asinkron(const vector<Nilai>& args) {
    cekArity("Berkas.bacaJSONAsinkron", args.size(), 1, 1);
    vector<Nilai> copy = args;
    return ns_jalankan_latar([copy]() -> Nilai { return ns_berkas_baca_json(copy); });
}
static Nilai ns_berkas_tulis_json_asinkron(const vector<Nilai>& args) {
    cekArity("Berkas.tulisJSONAsinkron", args.size(), 2, 2);
    vector<Nilai> copy = args;
    return ns_jalankan_latar([copy]() -> Nilai { return ns_berkas_tulis_json(copy); });
}
static Nilai ns_berkas_daftar_file(const vector<Nilai>& args) {
    cekArity("Berkas.daftarFile", args.size(), 1, 1);
    string p = teksNilai(args[0]);
    vector<Nilai> out;
    std::error_code ec;
    for (auto& entry : filesystem::directory_iterator(
             u8PathMohede(p), ec)) {
        auto name = entry.path().filename().u8string();
        out.push_back(Nilai(string(
            reinterpret_cast<const char*>(name.data()), name.size())));
    }
    if (ec) gagal("Gagal membaca folder '" + p + "': " + ec.message());
    sort(out.begin(), out.end(), [](const Nilai& a, const Nilai& b) {
        return a.asStringRaw() < b.asStringRaw();
    });
    return Nilai::daftar(move(out));
}
static Nilai ns_berkas_gabung_path(const vector<Nilai>& args) {
    if (args.empty()) gagal("gabungPath membutuhkan minimal 1 argumen");
    filesystem::path result = u8PathMohede(teksNilai(args[0]));
    for (size_t i = 1; i < args.size(); i++)
        result /= u8PathMohede(teksNilai(args[i]));
    auto u8 = result.u8string();
    return Nilai(string(reinterpret_cast<const char*>(u8.data()), u8.size()));
}

// --- Native JSON & Kripto.sha256 (v2.1) ---
static string tulisJsonMohede(const Nilai& v, bool rapi, int depth = 0) {
    if (v.isNull()) return "null";
    if (v.isBool()) return v.asBoolRaw() ? "true" : "false";
    if (v.isInt()) return to_string(v.asIntRaw());
    if (v.isFloat()) {
        double d = v.asFloatRaw();
        if (!isfinite(d)) return string("null");
        string s = formatDouble(d);
        if (s.find('.') == string::npos && s.find('e') == string::npos && s.find('E') == string::npos)
            s += ".0";
        return s;
    }
    if (v.isString()) return jsonKutipString(v.asStringRaw());
    if (v.isList()) {
        const auto& xs = v.asList();
        if (xs.empty()) return "[]";
        if (!rapi) {
            string out = "[";
            for (size_t i = 0; i < xs.size(); i++) {
                if (i) out += ", ";
                out += tulisJsonMohede(xs[i], false, 0);
            }
            return out + "]";
        }
        string padIn(depth + 2, ' ');
        string padOut(depth, ' ');
        string out = "[\n";
        for (size_t i = 0; i < xs.size(); i++) {
            if (i) out += ",\n";
            out += padIn + tulisJsonMohede(xs[i], true, depth + 2);
        }
        return out + "\n" + padOut + "]";
    }
    if (v.isMap()) {
        const auto& mp = v.asMap();
        if (mp.empty()) return "{}";
        if (!rapi) {
            string out = "{";
            bool first = true;
            for (const auto& kv : mp) {
                if (!first) out += ", ";
                first = false;
                out += jsonKutipString(kv.first) + ": " + tulisJsonMohede(kv.second, false, 0);
            }
            return out + "}";
        }
        string padIn(depth + 2, ' ');
        string padOut(depth, ' ');
        string out = "{\n";
        bool first = true;
        for (const auto& kv : mp) {
            if (!first) out += ",\n";
            first = false;
            out += padIn + jsonKutipString(kv.first) + ": " + tulisJsonMohede(kv.second, true, depth + 2);
        }
        return out + "\n" + padOut + "}";
    }
    gagal("Nilai bertipe " + tipeNama(v) + " tidak dapat ditulis sebagai JSON");
}
static Nilai ns_json_urai(const vector<Nilai>& args) {
    cekArity("JSON.urai", args.size(), 1, 1);
    string text = teksNilai(args[0]);
    JsonParserMohede parser(text);
    Nilai v = parser.parseValue();
    parser.ws();
    if (parser.i != text.size()) gagal("JSON.urai gagal: sisa setelah nilai");
    return v;
}
static Nilai ns_json_teks(const vector<Nilai>& args) {
    cekArity("JSON.teks", args.size(), 1, 2);
    bool rapi = args.size() > 1 ? kebenaran(args[1]) : false;
    return Nilai(tulisJsonMohede(args[0], rapi, 0));
}
static Nilai ns_kripto_sha256(const vector<Nilai>& args) {
    cekArity("Kripto.sha256", args.size(), 1, 1);
    string msg = teksNilai(args[0]);
    static const uint32_t K[64] = {
        0x428a2f98u,0x71374491u,0xb5c0fbcfu,0xe9b5dba5u,0x3956c25bu,0x59f111f1u,0x923f82a4u,0xab1c5ed5u,
        0xd807aa98u,0x12835b01u,0x243185beu,0x550c7dc3u,0x72be5d74u,0x80deb1feu,0x9bdc06a7u,0xc19bf174u,
        0xe49b69c1u,0xefbe4786u,0x0fc19dc6u,0x240ca1ccu,0x2de92c6fu,0x4a7484aau,0x5cb0a9dcu,0x76f988dau,
        0x983e5152u,0xa831c66du,0xb00327c8u,0xbf597fc7u,0xc6e00bf3u,0xd5a79147u,0x06ca6351u,0x14292967u,
        0x27b70a85u,0x2e1b2138u,0x4d2c6dfcu,0x53380d13u,0x650a7354u,0x766a0abbu,0x81c2c92eu,0x92722c85u,
        0xa2bfe8a1u,0xa81a664bu,0xc24b8b70u,0xc76c51a3u,0xd192e819u,0xd6990624u,0xf40e3585u,0x106aa070u,
        0x19a4c116u,0x1e376c08u,0x2748774cu,0x34b0bcb5u,0x391c0cb3u,0x4ed8aa4au,0x5b9cca4fu,0x682e6ff3u,
        0x748f82eeu,0x78a5636fu,0x84c87814u,0x8cc70208u,0x90befffau,0xa4506cebu,0xbef9a3f7u,0xc67178f2u
    };
    auto rotr = [](uint32_t x, uint32_t n) -> uint32_t { return (x >> n) | (x << (32 - n)); };
    uint32_t H[8] = {
        0x6a09e667u, 0xbb67ae85u, 0x3c6ef372u, 0xa54ff53au,
        0x510e527fu, 0x9b05688cu, 0x1f83d9abu, 0x5be0cd19u
    };
    vector<uint8_t> buf(msg.begin(), msg.end());
    uint64_t bitLen = static_cast<uint64_t>(buf.size()) * 8ULL;
    buf.push_back(0x80u);
    while ((buf.size() % 64) != 56) buf.push_back(0x00u);
    for (int i = 7; i >= 0; --i) buf.push_back(static_cast<uint8_t>((bitLen >> (i * 8)) & 0xFFu));
    for (size_t off = 0; off < buf.size(); off += 64) {
        uint32_t w[64];
        for (int i = 0; i < 16; ++i) {
            w[i] = (static_cast<uint32_t>(buf[off + i * 4]) << 24) |
                   (static_cast<uint32_t>(buf[off + i * 4 + 1]) << 16) |
                   (static_cast<uint32_t>(buf[off + i * 4 + 2]) << 8) |
                   (static_cast<uint32_t>(buf[off + i * 4 + 3]));
        }
        for (int i = 16; i < 64; ++i) {
            uint32_t s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3);
            uint32_t s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16] + s0 + w[i - 7] + s1;
        }
        uint32_t a = H[0], b = H[1], c = H[2], d = H[3], e = H[4], f = H[5], g = H[6], h = H[7];
        for (int i = 0; i < 64; ++i) {
            uint32_t S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
            uint32_t ch = (e & f) ^ ((~e) & g);
            uint32_t t1 = h + S1 + ch + K[i] + w[i];
            uint32_t S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
            uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
            uint32_t t2 = S0 + maj;
            h = g; g = f; f = e; e = d + t1;
            d = c; c = b; b = a; a = t1 + t2;
        }
        H[0] += a; H[1] += b; H[2] += c; H[3] += d;
        H[4] += e; H[5] += f; H[6] += g; H[7] += h;
    }
    char hex[65];
    for (int i = 0; i < 8; ++i) snprintf(hex + i * 8, 9, "%08x", H[i]);
    hex[64] = '\0';
    return Nilai(string(hex, 64));
}
'''

BUILTIN_MAP = {
    "print": "ns_cetak", "cetak": "ns_cetak", "tampilkan": "ns_cetak",
    "tulis": "ns_cetak", "ucapkan": "ns_cetak", "bilang": "ns_cetak",
    "len": "ns_len", "panjang": "ns_len",
    "type": "ns_type", "tip": "ns_type", "tipe": "ns_type",
    "str": "ns_teks", "teks": "ns_teks",
    "int": "ns_int", "float": "ns_float", "bool": "ns_bool",
    "input": "ns_input", "masukan": "ns_input", "tanya": "ns_input",
    "range": "ns_range", "rentang": "ns_range", "abs": "ns_abs",
    "min": "ns_min", "minimum": "ns_min",
    "max": "ns_max", "maksimum": "ns_max",
    "sqrt": "ns_sqrt", "akar": "ns_sqrt",
    "floor": "ns_floor", "ceil": "ns_ceil",
    "round": "ns_round", "bulatkan": "ns_round",
    "pow": "ns_pow", "pangkat": "ns_pow",
    "push": "ns_push", "pop": "ns_pop",
    "keys": "ns_keys", "values": "ns_values",
    "contains": "ns_contains",
    "upper": "ns_upper", "lower": "ns_lower", "trim": "ns_trim",
    "split": "ns_split", "join": "ns_join",
    "randint": "ns_randint", "acakInt": "ns_randint",
    "random": "ns_random", "acak": "ns_random",
    "assert": "ns_assert",
    "adalah": "ns_adalah", "isinstance": "ns_adalah",
    "memoriMB": "ns_memoriMB", "memoryMB": "ns_memoriMB",
    "kumpulMemori": "ns_kumpul_memori", "gc": "ns_kumpul_memori",
    "saluran": "ns_saluran", "buatSaluran": "ns_saluran",
    "channel": "ns_saluran",
    "cekTabrakan": "ns_tabrakan2", "tabrakan": "ns_tabrakan2",
    "peta": "ns_peta", "map": "ns_peta",
    "saring": "ns_saring", "filter": "ns_saring",
    "lipat": "ns_lipat", "reduce": "ns_lipat",
    "paralelPeta": "ns_paralel_peta", "parallelMap": "ns_paralel_peta",
    "intiCPU": "ns_inti_cpu", "cpuCount": "ns_inti_cpu",
}

NATIVE_MODULE_CALLS = {
    ("Waktu", "sekarang"): "ns_waktu_sekarang",
    ("Waktu", "now"): "ns_waktu_sekarang",
    ("Waktu", "ms"): "ns_waktu_ms",
    ("Waktu", "tidur"): "ns_waktu_tidur",
    ("Waktu", "sleep"): "ns_waktu_tidur",
    ("Waktu", "tidurAsinkron"): "ns_waktu_tidur_asinkron",
    ("Waktu", "sleepAsync"): "ns_waktu_tidur_asinkron",
    ("Waktu", "ukur"): "ns_waktu_ukur",
    ("Waktu", "measure"): "ns_waktu_ukur",
    ("Time", "sekarang"): "ns_waktu_sekarang",
    ("Time", "now"): "ns_waktu_sekarang",
    ("Time", "ms"): "ns_waktu_ms",
    ("Time", "tidur"): "ns_waktu_tidur",
    ("Time", "sleep"): "ns_waktu_tidur",
    ("Time", "tidurAsinkron"): "ns_waktu_tidur_asinkron",
    ("Time", "sleepAsync"): "ns_waktu_tidur_asinkron",
    ("Time", "ukur"): "ns_waktu_ukur",
    ("Time", "measure"): "ns_waktu_ukur",
    ("Berkas", "bacaTeks"): "ns_berkas_baca_teks",
    ("Berkas", "readText"): "ns_berkas_baca_teks",
    ("Berkas", "baca"): "ns_berkas_baca_teks",
    ("Berkas", "tulisTeks"): "ns_berkas_tulis_teks",
    ("Berkas", "writeText"): "ns_berkas_tulis_teks",
    ("Berkas", "tulis"): "ns_berkas_tulis_teks",
    ("Berkas", "tambahTeks"): "ns_berkas_tambah_teks",
    ("Berkas", "appendText"): "ns_berkas_tambah_teks",
    ("Berkas", "bacaJSON"): "ns_berkas_baca_json",
    ("Berkas", "bacaJson"): "ns_berkas_baca_json",
    ("Berkas", "readJSON"): "ns_berkas_baca_json",
    ("Berkas", "tulisJSON"): "ns_berkas_tulis_json",
    ("Berkas", "tulisJson"): "ns_berkas_tulis_json",
    ("Berkas", "writeJSON"): "ns_berkas_tulis_json",
    ("Berkas", "bacaTeksAsinkron"): "ns_berkas_baca_teks_asinkron",
    ("Berkas", "readTextAsync"): "ns_berkas_baca_teks_asinkron",
    ("Berkas", "tulisTeksAsinkron"): "ns_berkas_tulis_teks_asinkron",
    ("Berkas", "writeTextAsync"): "ns_berkas_tulis_teks_asinkron",
    ("Berkas", "bacaJSONAsinkron"): "ns_berkas_baca_json_asinkron",
    ("Berkas", "readJSONAsync"): "ns_berkas_baca_json_asinkron",
    ("Berkas", "tulisJSONAsinkron"): "ns_berkas_tulis_json_asinkron",
    ("Berkas", "writeJSONAsync"): "ns_berkas_tulis_json_asinkron",
    ("Berkas", "ada"): "ns_berkas_ada",
    ("Berkas", "exists"): "ns_berkas_ada",
    ("Berkas", "hapus"): "ns_berkas_hapus",
    ("Berkas", "remove"): "ns_berkas_hapus",
    ("Berkas", "delete"): "ns_berkas_hapus",
    ("Berkas", "daftarFile"): "ns_berkas_daftar_file",
    ("Berkas", "listFiles"): "ns_berkas_daftar_file",
    ("Berkas", "daftar"): "ns_berkas_daftar_file",
    ("Berkas", "env"): "ns_berkas_env",
    ("Berkas", "ambilEnv"): "ns_berkas_env",
    ("Berkas", "getEnv"): "ns_berkas_env",
    ("Berkas", "gabungPath"): "ns_berkas_gabung_path",
    ("Berkas", "joinPath"): "ns_berkas_gabung_path",
    ("Berkas", "direktoriKerja"): "ns_berkas_cwd",
    ("Berkas", "currentDir"): "ns_berkas_cwd",
    ("File", "bacaTeks"): "ns_berkas_baca_teks",
    ("File", "readText"): "ns_berkas_baca_teks",
    ("File", "baca"): "ns_berkas_baca_teks",
    ("File", "tulisTeks"): "ns_berkas_tulis_teks",
    ("File", "writeText"): "ns_berkas_tulis_teks",
    ("File", "tulis"): "ns_berkas_tulis_teks",
    ("File", "tambahTeks"): "ns_berkas_tambah_teks",
    ("File", "appendText"): "ns_berkas_tambah_teks",
    ("File", "bacaJSON"): "ns_berkas_baca_json",
    ("File", "bacaJson"): "ns_berkas_baca_json",
    ("File", "readJSON"): "ns_berkas_baca_json",
    ("File", "tulisJSON"): "ns_berkas_tulis_json",
    ("File", "tulisJson"): "ns_berkas_tulis_json",
    ("File", "writeJSON"): "ns_berkas_tulis_json",
    ("File", "bacaTeksAsinkron"): "ns_berkas_baca_teks_asinkron",
    ("File", "readTextAsync"): "ns_berkas_baca_teks_asinkron",
    ("File", "tulisTeksAsinkron"): "ns_berkas_tulis_teks_asinkron",
    ("File", "writeTextAsync"): "ns_berkas_tulis_teks_asinkron",
    ("File", "bacaJSONAsinkron"): "ns_berkas_baca_json_asinkron",
    ("File", "readJSONAsync"): "ns_berkas_baca_json_asinkron",
    ("File", "tulisJSONAsinkron"): "ns_berkas_tulis_json_asinkron",
    ("File", "writeJSONAsync"): "ns_berkas_tulis_json_asinkron",
    ("File", "ada"): "ns_berkas_ada",
    ("File", "exists"): "ns_berkas_ada",
    ("File", "hapus"): "ns_berkas_hapus",
    ("File", "remove"): "ns_berkas_hapus",
    ("File", "delete"): "ns_berkas_hapus",
    ("File", "daftarFile"): "ns_berkas_daftar_file",
    ("File", "listFiles"): "ns_berkas_daftar_file",
    ("File", "daftar"): "ns_berkas_daftar_file",
    ("File", "env"): "ns_berkas_env",
    ("File", "ambilEnv"): "ns_berkas_env",
    ("File", "getEnv"): "ns_berkas_env",
    ("File", "gabungPath"): "ns_berkas_gabung_path",
    ("File", "joinPath"): "ns_berkas_gabung_path",
    ("File", "direktoriKerja"): "ns_berkas_cwd",
    ("File", "currentDir"): "ns_berkas_cwd",
    ("JSON", "urai"): "ns_json_urai",
    ("JSON", "parse"): "ns_json_urai",
    ("JSON", "teks"): "ns_json_teks",
    ("JSON", "stringify"): "ns_json_teks",
    ("Kripto", "sha256"): "ns_kripto_sha256",
    ("Crypto", "sha256"): "ns_kripto_sha256",
}

MODULE_NAMES = {
    "Server", "Http", "Layanan", "Web", "UI", "Tampilan", "Berkas", "Lumbung", "Inti", "Dunia3D", "Pentas3D",
    "File", "DB", "Database", "BasisData", "Game", "Kanvas",
    "Permainan", "KlienHTTP", "Ambil", "Fetch", "Waktu", "Time",
    "Kripto", "Crypto", "Regex", "Pola", "JSON", "Akal", "AI",
    "Jendela", "Window",
}


class UnsupportedFeature(Exception):
    def __init__(self, feature, node=None):
        self.feature = feature
        self.node = node
        line = f" (baris {node.line})" if node is not None else ""
        super().__init__(
            f"Fitur tidak didukung backend native: {feature}{line}")


def _cpp_string(text):
    return json.dumps(text, ensure_ascii=False)


_PRIM_UTYPE = {
    "bulat": "i64", "int": "i64", "integer": "i64",
    "pecahan": "f64", "float": "f64",
    "logika": "bool", "bool": "bool", "boolean": "bool",
}
_CPP_UTYPE = {"i64": "long long", "f64": "double", "bool": "bool"}
_UNBOX_FN = {"i64": "keBulatStrict", "f64": "kePecahanStrict", "bool": "keLogikaStrict"}
_DEFAULT_UVAL = {"i64": "0LL", "f64": "0.0", "bool": "false"}


def _prim_utype(type_name):
    if not type_name:
        return None
    return _PRIM_UTYPE.get(type_name.lower())


class Transpiler:
    def __init__(self, program, source_path=None, enable_unbox=True):
        self.program = program
        self.source_path = source_path
        self.enable_unbox = enable_unbox
        self.globals = {"PI": ("NS_PI", True), "E": ("NS_E", True)}
        self.globals_declared = []
        self.functions = {}
        self.fn_map = {}
        self.fn_nodes = []
        self.scopes = []
        self._scope_utypes = []
        self._scope_decl_types = []
        self._global_utypes = {}
        self._global_decl_types = {}
        self._unboxed_fns = {}       # fn_name -> (cpp_u, ret_u, [param_us])
        self._unbox_plan_stack = []  # stack of dict[var_name -> utype]
        self._main_unboxed_vars = {}  # top-level main var_name -> utype
        self._current_fn_utype = None
        self._unit_prefix = ""
        self._unit_traits = {}
        self._type_bounds = {}
        self._unit_classes = {}      # name -> {"id", "cpp", "node", "parent_id"}
        self._unit_imports = {}      # alias -> mod_info
        self._unit_top_globals = {}  # name -> (cpp, is_const)
        self._current_class_parent_id = ""
        self._current_class_ini_cpp = ""
        self._modules_cache = {}     # resolved Path -> mod_info
        self._import_stack = set()   # resolved Paths currently compiling
        self._mod_counter = 0
        self._all_global_decls = []
        self._all_protos = []
        self._all_defs = []
        self.in_function = False
        self.loop_depth = 0
        self.temp = 0
        self._ident_cache = {}
        self._used_cpp_names = set()

    # ---------------------------------------------------------- nama
    def cpp_name(self, ns_name, prefix="n_"):
        key = (prefix, ns_name)
        if key in self._ident_cache:
            return self._ident_cache[key]
        out = []
        for ch in ns_name:
            if ch.isascii() and (ch.isalnum() or ch == "_"):
                out.append(ch)
            else:
                for byte in ch.encode("utf-8"):
                    out.append(f"_x{byte:02x}")
        cleaned = "".join(out) or "x"
        if cleaned[0].isdigit():
            cleaned = "_" + cleaned
        candidate = prefix + cleaned
        result = candidate
        suffix = 2
        while result in self._used_cpp_names:
            result = f"{candidate}_{suffix}"
            suffix += 1
        self._used_cpp_names.add(result)
        self._ident_cache[key] = result
        return result

    def fresh(self, base):
        self.temp += 1
        return f"_{base}{self.temp}"

    # ---------------------------------------------------------- scope
    def _push_scope(self):
        self.scopes.append({})
        self._scope_utypes.append({})
        self._scope_decl_types.append({})

    def _pop_scope(self):
        self.scopes.pop()
        self._scope_utypes.pop()
        self._scope_decl_types.pop()

    def _current_unbox_plan(self):
        return self._unbox_plan_stack[-1] if self._unbox_plan_stack else {}

    def _current_env_utypes(self):
        env = {}
        for name in self.globals:
            u = self._global_utypes.get(name)
            if u:
                env[name] = u
        for scope, uscope in zip(self.scopes, self._scope_utypes):
            for name in scope:
                if name in uscope:
                    env[name] = uscope[name]
                else:
                    env.pop(name, None)
        return env

    def declare(self, name, is_const=False, utype=None, decl_type=None,
                fresh_if_shadow=False):
        if not self.scopes and name in self._unit_top_globals:
            cpp = self._unit_top_globals[name][0]
        elif not self.scopes and self._unit_prefix:
            cpp = self.cpp_name(name, f"n_{self._unit_prefix}")
        elif fresh_if_shadow and self.scopes and name not in self.scopes[-1] \
                and self.lookup(name) is not None:
            cpp = self.fresh(self.cpp_name(name))
        else:
            cpp = self.cpp_name(name)
        entry = (cpp, is_const)
        if self.scopes:
            self.scopes[-1][name] = entry
            if utype:
                self._scope_utypes[-1][name] = utype
            else:
                self._scope_utypes[-1].pop(name, None)
            if decl_type:
                self._scope_decl_types[-1][name] = decl_type
            else:
                self._scope_decl_types[-1].pop(name, None)
        else:
            self.globals[name] = entry
            if utype:
                self._global_utypes[name] = utype
            else:
                self._global_utypes.pop(name, None)
            if decl_type:
                self._global_decl_types[name] = decl_type
            else:
                self._global_decl_types.pop(name, None)
        return cpp

    def lookup(self, name):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return self.globals.get(name)

    def lookup_utype(self, name):
        for scope, uscope in zip(reversed(self.scopes),
                                 reversed(self._scope_utypes)):
            if name in scope:
                return uscope.get(name)
        if name in self.globals:
            return self._global_utypes.get(name)
        return None

    def lookup_decl_type(self, name):
        for scope, dscope in zip(reversed(self.scopes),
                                 reversed(self._scope_decl_types)):
            if name in scope:
                return dscope.get(name)
        if name in self.globals:
            return self._global_decl_types.get(name)
        return None

    def lookup_local(self, name):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return None

    def is_module_name(self, name):
        return name in MODULE_NAMES and self.lookup(name) is None

    def _resolve_class_type_id(self, type_name):
        if not type_name:
            return None
        if "." in type_name:
            mod_alias, cls_name = type_name.split(".", 1)
            minfo = self._unit_imports.get(mod_alias)
            if minfo is not None:
                return minfo["classes_by_name"].get(cls_name)
            return None
        meta = self._unit_classes.get(type_name)
        return meta["id"] if meta is not None else None

    @contextlib.contextmanager
    def _generic_scope(self, decl):
        old = self._type_bounds
        self._type_bounds = dict(old)
        try:
            for name in getattr(decl, "type_params", ()):
                self._type_bounds[name] = decl.type_bounds.get(name, ())
            yield
        finally:
            self._type_bounds = old

    def _wrap_type_check(self, value_cpp, type_name):
        if not type_name:
            return value_cpp
        if type_name in self._type_bounds:
            for bound in self._type_bounds[type_name]:
                if bound not in self._unit_traits:
                    raise UnsupportedFeature(f"batas generik eksternal '{bound}'")
                value_cpp = f"cekSifat({value_cpp}, {_cpp_string(bound)})"
            return value_cpp
        if type_name in self._unit_traits:
            return f"cekSifat({value_cpp}, {_cpp_string(type_name)})"
        if type_name.lower() in ("semua", "any"):
            return value_cpp
        cls_id = self._resolve_class_type_id(type_name)
        if cls_id is not None:
            return (f"cekTipeKelas({value_cpp}, {_cpp_string(cls_id)}, "
                    f"{_cpp_string(type_name)})")
        return f"cekTipe({value_cpp}, {_cpp_string(type_name)})"

    # ------------------------------------------------- analisis unboxed
    def _collect_captured_and_writes(self, node, captured, writes,
                                     shadowed=frozenset()):
        if node is None:
            return
        if isinstance(node, (ast.Lambda, ast.BackgroundExpr, ast.BackgroundStmt)):
            captured.update(self._collect_free_vars(node, set(shadowed)))
            return
        if isinstance(node, ast.Block):
            inner_sh = set(shadowed)
            for st in node.statements:
                if isinstance(st, ast.LetDecl):
                    self._collect_captured_and_writes(
                        st.value, captured, writes, frozenset(inner_sh))
                    inner_sh.add(st.name)
                else:
                    self._collect_captured_and_writes(
                        st, captured, writes, frozenset(inner_sh))
            return
        if isinstance(node, ast.ForInStmt):
            self._collect_captured_and_writes(
                node.iterable, captured, writes, shadowed)
            inner_sh = set(shadowed) | {node.var_name}
            self._collect_captured_and_writes(
                node.body, captured, writes, frozenset(inner_sh))
            return
        if isinstance(node, ast.ForRangeStmt):
            self._collect_captured_and_writes(
                node.start, captured, writes, shadowed)
            self._collect_captured_and_writes(
                node.end, captured, writes, shadowed)
            if node.step is not None:
                self._collect_captured_and_writes(
                    node.step, captured, writes, shadowed)
            inner_sh = set(shadowed) | {node.var_name}
            self._collect_captured_and_writes(
                node.body, captured, writes, frozenset(inner_sh))
            return
        if isinstance(node, ast.ForStmt):
            inner_sh = set(shadowed)
            if isinstance(node.init, ast.LetDecl):
                self._collect_captured_and_writes(
                    node.init.value, captured, writes, frozenset(inner_sh))
                inner_sh.add(node.init.name)
            elif node.init is not None:
                self._collect_captured_and_writes(
                    node.init, captured, writes, frozenset(inner_sh))
            sh = frozenset(inner_sh)
            self._collect_captured_and_writes(node.condition, captured, writes, sh)
            self._collect_captured_and_writes(node.step, captured, writes, sh)
            self._collect_captured_and_writes(node.body, captured, writes, sh)
            return
        if isinstance(node, ast.TryStmt):
            self._collect_captured_and_writes(node.body, captured, writes, shadowed)
            inner_sh = set(shadowed)
            if node.catch_var:
                inner_sh.add(node.catch_var)
            self._collect_captured_and_writes(
                node.catch_body, captured, writes, frozenset(inner_sh))
            return
        if isinstance(node, ast.MatchExpr):
            self._collect_captured_and_writes(node.subject, captured, writes, shadowed)
            for arm in node.arms:
                inner_sh = set(shadowed)
                for pat in arm.patterns:
                    if pat.kind == "bind" and pat.value:
                        inner_sh.add(pat.value)
                sh = frozenset(inner_sh)
                self._collect_captured_and_writes(arm.guard, captured, writes, sh)
                self._collect_captured_and_writes(arm.body, captured, writes, sh)
            return
        if isinstance(node, ast.AssignExpr):
            if isinstance(node.target, ast.Var) and node.target.name not in shadowed:
                # Jika RHS merujuk variabel yang di-shadow di blok dalam, tandai tak pasti
                rhs = node.value
                if shadowed and (self._collect_free_vars(rhs, set()) & shadowed):
                    rhs = ast.Var("__shadowed_unknown__")
                writes.setdefault(node.target.name, []).append((node.op, rhs))
            self._collect_captured_and_writes(node.target, captured, writes, shadowed)
            self._collect_captured_and_writes(node.value, captured, writes, shadowed)
            return
        if isinstance(node, ast.UpdateExpr):
            if isinstance(node.target, ast.Var) and node.target.name not in shadowed:
                writes.setdefault(node.target.name, []).append((node.op, None))
            self._collect_captured_and_writes(node.target, captured, writes, shadowed)
            return
        if isinstance(node, (list, tuple)):
            for item in node:
                self._collect_captured_and_writes(item, captured, writes, shadowed)
            return
        if hasattr(node, "__dataclass_fields__"):
            for fname in node.__dataclass_fields__:
                if fname not in ("line", "col"):
                    self._collect_captured_and_writes(
                        getattr(node, fname), captured, writes, shadowed)

    def _infer_utype(self, node, env_u):
        if node is None:
            return None
        if isinstance(node, ast.Literal):
            v = node.value
            if isinstance(v, bool):
                return "bool"
            if isinstance(v, int):
                if -9223372036854775808 <= v <= 9223372036854775807:
                    return "i64"
                return None
            if isinstance(v, float):
                return "f64"
            return None
        if isinstance(node, ast.Var):
            return env_u.get(node.name)
        if isinstance(node, ast.Unary):
            t = self._infer_utype(node.operand, env_u)
            if node.op == "!":
                return "bool"
            if node.op == "~" and t == "i64":
                return "i64"
            if node.op == "-" and isinstance(node.operand, ast.Literal) \
                    and type(node.operand.value) is int \
                    and node.operand.value == 9223372036854775808:
                return "i64"
            if node.op in ("-", "+") and t in ("i64", "f64"):
                return t
            return None
        if isinstance(node, ast.Binary):
            lt = self._infer_utype(node.left, env_u)
            rt = self._infer_utype(node.right, env_u)
            op = node.op
            if op in ("&&", "||"):
                return "bool"
            if op in ("<", "<=", ">", ">=", "==", "!="):
                if lt in ("i64", "f64") and rt in ("i64", "f64"):
                    return "bool"
                if op in ("==", "!=") and lt == "bool" and rt == "bool":
                    return "bool"
                return None
            if op in ("&", "|", "^", "<<", ">>", "+%", "-%", "*%"):
                if lt == "i64" and rt == "i64":
                    return "i64"
                return None
            if op in ("+", "-", "*"):
                if lt == "i64" and rt == "i64":
                    return "i64"
                if lt in ("i64", "f64") and rt in ("i64", "f64"):
                    return "f64"
                return None
            if op == "%":
                if lt == "i64" and rt == "i64":
                    return "i64"
                return None
            if op == "/":
                if lt in ("i64", "f64") and rt in ("i64", "f64"):
                    return "f64"
                return None
            return None
        if isinstance(node, ast.Ternary):
            t1 = self._infer_utype(node.then_expr, env_u)
            t2 = self._infer_utype(node.else_expr, env_u)
            if t1 and t1 == t2:
                return t1
            return None
        if isinstance(node, ast.Call) and isinstance(node.callee, ast.Var):
            ufn = self._unboxed_fns.get(node.callee.name)
            if ufn is not None and len(node.args) == len(ufn[2]):
                return ufn[1]
            return None
        if isinstance(node, ast.UpdateExpr) and isinstance(node.target, ast.Var):
            t = env_u.get(node.target.name)
            return t if t in ("i64", "f64") else None
        if isinstance(node, ast.AssignExpr) and isinstance(node.target, ast.Var):
            return env_u.get(node.target.name)
        return None

    def _analyze_stmts_unboxed(self, stmts, outer_u, forbidden=()):
        """Analisis fixed-point konservatif: kembalikan dict[var_name -> utype] aman di-unbox."""
        if not self.enable_unbox:
            return {}
        captured = set()
        writes = {}
        self._collect_captured_and_writes(stmts, captured, writes)
        decl_counts = {}
        for st in stmts:
            if isinstance(st, ast.LetDecl):
                decl_counts[st.name] = decl_counts.get(st.name, 0) + 1

        chosen = {}
        explicit_set = set()
        init_exprs = {}
        # Fase 1: Kumpulkan kandidat awal (eksplisit & inferensi optimistik dari inisializer)
        for _pass in range(4):
            changed = False
            env_u = dict(outer_u)
            env_u.update(chosen)
            for st in stmts:
                if not isinstance(st, ast.LetDecl):
                    continue
                name = st.name
                if name in chosen or name in forbidden or name in captured:
                    continue
                if getattr(st, "reactive", False) or getattr(st, "persistent", False):
                    continue
                if decl_counts.get(name, 0) != 1:
                    continue
                if st.value is None:
                    # Deklarasi tanpa nilai awal tetap boxed agar cekTipe menangkap null
                    continue
                explicit = _prim_utype(st.type_name)
                if explicit is not None:
                    ok = True
                    for op, _rhs in writes.get(name, []):
                        if explicit == "i64" and op == "/=":
                            ok = False
                        elif explicit == "f64" and op in ("%=", "&=", "|=", "^=", "<<=", ">>="):
                            ok = False
                        elif explicit == "bool" and op != "=":
                            ok = False
                    if ok:
                        chosen[name] = explicit
                        explicit_set.add(name)
                        changed = True
                elif st.type_name is None:
                    cand = self._infer_utype(st.value, env_u)
                    if cand is not None:
                        chosen[name] = cand
                        init_exprs[name] = st.value
                        changed = True
            if not changed:
                break

        # Fase 2: Pemangkasan fixed-point untuk variabel terinferensi (aman untuk
        # rekurensi seperti `acc = (acc * 31 + i) % M` & re-validasi inisializer)
        while True:
            removed = False
            env_u = dict(outer_u)
            env_u.update(chosen)
            for name in list(chosen.keys()):
                if name in explicit_set:
                    continue
                cand = chosen[name]
                ok = True
                init_e = init_exprs.get(name)
                if init_e is not None and self._infer_utype(init_e, env_u) != cand:
                    ok = False
                if ok:
                    for op, rhs in writes.get(name, []):
                        if cand == "i64":
                            if op not in ("=", "+=", "-=", "*=", "%=",
                                          "&=", "|=", "^=", "<<=", ">>=",
                                          "++", "--"):
                                ok = False
                                break
                            if rhs is not None and self._infer_utype(rhs, env_u) != "i64":
                                ok = False
                                break
                        elif cand == "f64":
                            if op not in ("=", "+=", "-=", "*=", "/=", "++", "--"):
                                ok = False
                                break
                            if rhs is not None and self._infer_utype(rhs, env_u) not in ("i64", "f64"):
                                ok = False
                                break
                        elif cand == "bool":
                            if op != "=" or self._infer_utype(rhs, env_u) != "bool":
                                ok = False
                                break
                if not ok:
                    del chosen[name]
                    removed = True
            if not removed:
                break
        return chosen

    def _discover_unboxed_functions(self):
        self._unboxed_fns = {}
        if not self.enable_unbox:
            return
        for fn in self.fn_nodes:
            if getattr(fn, "is_async", False):
                continue
            if getattr(fn, "izin", None) is not None:
                continue
            ret_u = _prim_utype(getattr(fn, "return_type", None))
            if ret_u is None:
                continue
            pt = getattr(fn, "param_types", None) or {}
            param_us = []
            ok = True
            for pname, _default in fn.params:
                pu = _prim_utype(pt.get(pname))
                if pu is None:
                    ok = False
                    break
                param_us.append(pu)
            if not ok:
                continue
            # Jangan unbox bila parameter ditangkap lambda/latar, dideklarasi ulang,
            # atau dimutasi dengan operator yang tidak didukung tipe unboxed
            captured = set()
            writes = {}
            self._collect_captured_and_writes(fn.body.statements, captured, writes)
            redeclared = {
                st.name for st in fn.body.statements
                if isinstance(st, ast.LetDecl)
            }
            bad_param = False
            for (pname, _), pu in zip(fn.params, param_us):
                if pname in captured or pname in redeclared:
                    bad_param = True
                    break
                for op, _rhs in writes.get(pname, []):
                    if pu == "i64" and op == "/=":
                        bad_param = True
                        break
                    if pu == "f64" and op in ("%=", "&=", "|=", "^=", "<<=", ">>="):
                        bad_param = True
                        break
                    if pu == "bool" and op != "=":
                        bad_param = True
                        break
                if bad_param:
                    break
            if bad_param:
                continue
            self._unboxed_fns[fn.name] = (
                self.functions[fn.name] + "__u", ret_u, param_us)

    # ---------------------------------------------------------- utama
    def _compile_unit(self, program, unit_path, unit_prefix, is_main):
        saved = (
            self.functions, self.fn_map, self.fn_nodes, self._unboxed_fns,
            self._unit_classes, self._unit_traits, self._unit_imports, self._unit_top_globals,
            self._unit_prefix, self.globals, self.globals_declared,
            self._global_utypes, self._global_decl_types,
            self.scopes, self._scope_utypes, self._scope_decl_types,
            self._unbox_plan_stack, self._main_unboxed_vars,
            self.in_function, self._current_fn_utype, self.loop_depth,
            self._current_class_parent_id, self._current_class_ini_cpp,
        )
        self.functions = {}
        self.fn_map = {}
        self.fn_nodes = []
        self._unboxed_fns = {}
        self._unit_traits = {}
        self._unit_classes = {}
        self._unit_imports = {}
        self._unit_top_globals = {}
        self._unit_prefix = unit_prefix
        self.globals = {"PI": ("NS_PI", True), "E": ("NS_E", True)}
        self.globals_declared = []
        self._global_utypes = {}
        self._global_decl_types = {}
        self.scopes = []
        self._scope_utypes = []
        self._scope_decl_types = []
        self._unbox_plan_stack = []
        self._main_unboxed_vars = {}
        self.in_function = False
        self._current_fn_utype = None
        self.loop_depth = 0
        self._current_class_parent_id = ""
        self._current_class_ini_cpp = ""
        try:
            # Pass 0: resolusi & kompilasi rekursif semua `impor`/`gunakan`
            current_dir = unit_path.parent if unit_path is not None else Path.cwd()
            import_bindings = {}  # id(stmt) -> (alias, mod_info)
            import_aliases = []   # [(alias, mod_info)]
            for stmt in program.statements:
                if isinstance(stmt, ast.ImportStmt):
                    resolved, _tried = resolve_import_path(stmt.path, current_dir)
                    if resolved is None:
                        raise MohedeError(
                            f"Berkas impor '{stmt.path}' tidak ditemukan",
                            stmt.line, stmt.col,
                            str(unit_path or "<native>"))
                    resolved = resolved.resolve()
                    if resolved in self._import_stack:
                        raise MohedeError(
                            f"Impor melingkar terdeteksi: '{resolved.name}'",
                            stmt.line, stmt.col,
                            str(unit_path or "<native>"))
                    if resolved not in self._modules_cache:
                        from .lexer import Lexer
                        from .parser import Parser
                        src_text = resolved.read_text(encoding="utf-8-sig")
                        tokens = Lexer(src_text, str(resolved)).tokenize()
                        mod_prog = Parser(tokens, str(resolved), src_text).parse()
                        self._mod_counter += 1
                        mid = self._mod_counter
                        self._import_stack.add(resolved)
                        try:
                            minfo = self._compile_unit(
                                mod_prog, resolved, f"m{mid}_", is_main=False)
                        finally:
                            self._import_stack.discard(resolved)
                        self._modules_cache[resolved] = minfo
                    minfo = self._modules_cache[resolved]
                    alias = stmt.alias or Path(stmt.path).stem
                    self._unit_imports[alias] = minfo
                    import_bindings[id(stmt)] = (alias, minfo)
                    import_aliases.append((alias, minfo))

            # Pass 1: kumpulkan deklarasi fungsi, kelas, dan nama global level-atas.
            seen_fn = set()
            class_order = []
            for stmt in program.statements:
                if isinstance(stmt, (ast.ComponentDecl, ast.ModuleDecl)):
                    raise UnsupportedFeature(
                        "komponen/modul (pakai mode interpreter)", stmt)
                if isinstance(stmt, ast.ViewDecl):
                    raise UnsupportedFeature(
                        "komponen tampilan v4 (pakai mode interpreter)", stmt)
                if isinstance(stmt, ast.FnDecl):
                    if getattr(stmt, "izin", None) is not None:
                        raise UnsupportedFeature(
                            f"izin pada fungsi '{stmt.name}' "
                            f"(mode interpreter)", stmt)
                    if stmt.name in seen_fn:
                        raise UnsupportedFeature(
                            f"redefinisi fungsi '{stmt.name}'", stmt)
                    seen_fn.add(stmt.name)
                    self.functions[stmt.name] = self.cpp_name(
                        stmt.name, f"f_{unit_prefix}")
                    self.fn_map[stmt.name] = stmt
                    self.fn_nodes.append(stmt)
                elif isinstance(stmt, ast.ClassDecl):
                    if stmt.name in self._unit_classes:
                        raise UnsupportedFeature(
                            f"redefinisi kelas '{stmt.name}'", stmt)
                    cls_id = f"cls_{unit_prefix}{stmt.name}"
                    cls_cpp = self.cpp_name(stmt.name, f"c_{unit_prefix}")
                    meta = {
                        "id": cls_id, "cpp": cls_cpp,
                        "node": stmt, "parent_id": "",
                    }
                    self._unit_classes[stmt.name] = meta
                    class_order.append(meta)

            # Gabungkan metode dari `terapkan` (ImplDecl) & metode bawaan `sifat` (TraitDecl) ke kelas
            self._unit_traits = {
                st.name: st for st in program.statements
                if isinstance(st, ast.TraitDecl)
            }
            for st in program.statements:
                if isinstance(st, ast.ImplDecl):
                    meta = self._unit_classes.get(st.target_name)
                    if meta is None:
                        raise UnsupportedFeature(
                            f"terapkan untuk target eksternal/tak dikenal '{st.target_name}'", st)
                    cnode = meta["node"]
                    existing = {m.name: idx for idx, m in enumerate(cnode.methods)}
                    merged_methods = list(cnode.methods)
                    for m in st.methods:
                        if m.name in existing:
                            merged_methods[existing[m.name]] = m
                        else:
                            existing[m.name] = len(merged_methods)
                            merged_methods.append(m)
                    if st.trait_name:
                        tnode = self._unit_traits.get(st.trait_name)
                        if tnode is None:
                            raise UnsupportedFeature(f"sifat eksternal atau tidak dikenal '{st.trait_name}'", st)
                        meta.setdefault("traits", []).append(st.trait_name)
                        for tm in tnode.methods:
                            if tm.name not in existing and tm.default_body is None:
                                raise UnsupportedFeature(
                                    f"perlu memeriksa metode wajib atau warisan '{tm.name}' di interpreter", st)
                            if tm.name not in existing and tm.default_body is not None:
                                merged_methods.append(ast.FnDecl(
                                    name=tm.name, params=tm.params,
                                    body=tm.default_body,
                                    param_types=tm.param_types,
                                    return_type=tm.return_type,
                                    is_async=tm.is_async,
                                    line=tm.line, col=tm.col))
                    meta["node"] = replace(cnode, methods=merged_methods)

            # Resolusi induk kelas (lokal atau lintas modul `Mod.Induk`)
            for meta in class_order:
                cnode = meta["node"]
                if cnode.parent:
                    pid = self._resolve_class_type_id(cnode.parent)
                    if not pid:
                        raise MohedeError(
                            f"Kelas induk '{cnode.parent}' tidak ditemukan",
                            cnode.line, cnode.col,
                            str(unit_path or "<native>"))
                    if pid == meta["id"]:
                        raise MohedeError(
                            f"Kelas '{cnode.name}' tidak boleh mewarisi dirinya sendiri",
                            cnode.line, cnode.col,
                            str(unit_path or "<native>"))
                    meta["parent_id"] = pid

            top_global_decls = {}  # name -> (cpp, is_const_everywhere)
            plain_top_globals = []  # [(name, cpp)]
            exported_vars = []      # [name]
            for alias, _minfo in import_aliases:
                if alias not in top_global_decls:
                    acpp = self.cpp_name(alias, f"n_{unit_prefix}")
                    top_global_decls[alias] = (acpp, True)
                    plain_top_globals.append((alias, acpp))
                    exported_vars.append(alias)
            for meta in class_order:
                cname = meta["node"].name
                top_global_decls[cname] = (meta["cpp"], True)
                plain_top_globals.append((cname, meta["cpp"]))
            for stmt in program.statements:
                if isinstance(stmt, ast.LetDecl):
                    if stmt.name in ("PI", "E"):
                        raise UnsupportedFeature(
                            f"mendefinisikan ulang konstanta '{stmt.name}'", stmt)
                    if stmt.name not in top_global_decls:
                        cpp = self.cpp_name(stmt.name, f"n_{unit_prefix}")
                        top_global_decls[stmt.name] = (cpp, stmt.is_const)
                        plain_top_globals.append((stmt.name, cpp))
                        self.globals_declared.append(stmt.name)
                        exported_vars.append(stmt.name)
                    else:
                        cpp, prev_const = top_global_decls[stmt.name]
                        if prev_const:
                            raise UnsupportedFeature(
                                f"mendefinisikan ulang konstanta '{stmt.name}'",
                                stmt)
                        top_global_decls[stmt.name] = (cpp, stmt.is_const)

            comptime_decl_lines = []
            saved_prog = self.program
            self.program = program
            try:
                comptime_globals = self._execute_compile_blocks(
                    top_global_decls, comptime_decl_lines)
            finally:
                self.program = saved_prog
            for cname in comptime_globals:
                if cname not in exported_vars:
                    exported_vars.append(cname)

            # Analisis spesialisasi unboxed C++23 untuk fungsi bertipe & variabel lokal main()
            self._discover_unboxed_functions()
            used_in_fns = set()
            for fn in self.fn_nodes:
                bound = {p for p, _ in fn.params}
                seen_p = set()
                for pname, default in fn.params:
                    if default is not None:
                        used_in_fns.update(self._collect_free_vars(default, seen_p))
                    seen_p.add(pname)
                used_in_fns.update(self._collect_free_vars(fn.body, bound))
                if getattr(fn, "syarat", None) is not None:
                    used_in_fns.update(self._collect_free_vars(fn.syarat, bound))
                if getattr(fn, "jamin", None) is not None:
                    used_in_fns.update(
                        self._collect_free_vars(fn.jamin, bound | {"hasil"}))
            for meta in class_order:
                cnode = meta["node"]
                for fdecl in cnode.fields:
                    if fdecl.value is not None:
                        used_in_fns.update(self._collect_free_vars(fdecl.value, set()))
                for m in cnode.methods:
                    bound = {p for p, _ in m.params} | {"ini", "this", "self", "induk", "super"}
                    seen_p = set()
                    for pname, default in m.params:
                        if default is not None:
                            used_in_fns.update(self._collect_free_vars(default, seen_p))
                        seen_p.add(pname)
                    used_in_fns.update(self._collect_free_vars(m.body, bound))

            exec_stmts = [
                s for s in program.statements
                if not isinstance(s, (ast.FnDecl, ast.KompilasiStmt, ast.ClassDecl, ast.TraitDecl, ast.ImplDecl))
            ]
            if is_main:
                forbid_unbox = (
                    used_in_fns | set(comptime_globals) | {"PI", "E"}
                    | set(self._unit_classes.keys())
                    | {a for a, _ in import_aliases}
                )
                self._main_unboxed_vars = self._analyze_stmts_unboxed(
                    exec_stmts, {}, forbidden=forbid_unbox)
            else:
                self._main_unboxed_vars = {}

            unit_global_decls = [
                f"Nilai {cpp};"
                for name, cpp in plain_top_globals
                if name not in self._main_unboxed_vars
            ] + comptime_decl_lines
            for uname in self._main_unboxed_vars:
                top_global_decls.pop(uname, None)
            self._unit_top_globals = dict(top_global_decls)

            # Prototipe fungsi & kelas untuk unit ini
            unit_protos = []
            for meta in class_order:
                cid = meta["id"]
                unit_protos.append(f"static void initFields_{cid}(const Nilai&);")
                unit_protos.append(f"static void daftarKelas_{cid}();")
            for fn in self.fn_nodes:
                if fn.name in self._unboxed_fns:
                    u_name, ret_u, param_us = self._unboxed_fns[fn.name]
                    u_sig = ", ".join(_CPP_UTYPE[pu] for pu in param_us)
                    unit_protos.append(
                        f"static {_CPP_UTYPE[ret_u]} {u_name}({u_sig});")
                sig = ", ".join("Nilai" for _ in fn.params)
                unit_protos.append(f"Nilai {self.functions[fn.name]}({sig});")
                required = self._required_prefix(fn)
                for k in range(required, len(fn.params)):
                    sig_k = ", ".join("Nilai" for _ in fn.params[:k])
                    unit_protos.append(
                        f"Nilai {self.functions[fn.name]}({sig_k});")

            # Pass 2: generate kelas, fungsi & overload dengan visibilitas penuh global.
            fn_globals = {"PI": ("NS_PI", True), "E": ("NS_E", True)}
            fn_globals.update(top_global_decls)
            self.globals = fn_globals
            self._global_utypes = {}
            self._global_decl_types = {}
            unit_defs = []
            for meta in class_order:
                with self._generic_scope(meta["node"]):
                    unit_defs.append(self._gen_class(meta))
            for fn in self.fn_nodes:
                with self._generic_scope(fn):
                    unit_defs.append(self.gen_function(fn))
            for fn in self.fn_nodes:
                with self._generic_scope(fn):
                    unit_defs.extend(self.gen_overloads(fn))

            # Pass 3: generate body unit (main() atau init_mod_<N>())
            self.globals = {"PI": ("NS_PI", True), "E": ("NS_E", True)}
            self.globals.update(comptime_globals)
            for meta in class_order:
                self.globals[meta["node"].name] = (meta["cpp"], True)
            self._global_utypes = {}
            self._global_decl_types = {}
            self.scopes = []
            self._scope_utypes = []
            self._scope_decl_types = []
            self._unbox_plan_stack = [dict(self._main_unboxed_vars)]
            self.in_function = False
            self._current_fn_utype = None
            self.loop_depth = 0
            body_indent = 2 if is_main else 1
            pad = "    " * body_indent
            body_lines = [
                f"{pad}daftarKelas_{meta['id']}();"
                for meta in class_order
            ]
            try:
                for stmt in exec_stmts:
                    if isinstance(stmt, ast.ImportStmt):
                        alias, minfo = import_bindings[id(stmt)]
                        acpp = top_global_decls[alias][0]
                        self.globals[alias] = (acpp, True)
                        body_lines.append(
                            f"{pad}{acpp} = {minfo['init_fn']}();")
                    else:
                        body_lines.append(self.gen_stmt(stmt, body_indent))
            finally:
                self._unbox_plan_stack.pop()

            self._all_global_decls.extend(unit_global_decls)
            self._all_protos.extend(unit_protos)
            self._all_defs.extend(unit_defs)

            if not is_main:
                init_fn = f"init_mod_{unit_prefix}"
                exp_lines = ["    std::map<std::string, Nilai> _exp;"]
                for vname in exported_vars:
                    if vname in top_global_decls:
                        exp_lines.append(
                            f"    _exp[{_cpp_string(vname)}] = {top_global_decls[vname][0]};")
                for fn in self.fn_nodes:
                    exp_lines.append(
                        f"    _exp[{_cpp_string(fn.name)}] = {self._gen_fn_value(fn.name)};")
                for meta in class_order:
                    cname = meta["node"].name
                    exp_lines.append(
                        f"    _exp[{_cpp_string(cname)}] = {meta['cpp']};")
                self._all_protos.append(f"static Nilai {init_fn}();")
                self._all_defs.append(
                    f"static Nilai {init_fn}() {{\n"
                    f"    static bool _inited = false;\n"
                    f"    static Nilai _exports;\n"
                    f"    if (_inited) return _exports;\n"
                    f"    _inited = true;\n"
                    + ("\n".join(body_lines) + "\n" if body_lines else "")
                    + "\n".join(exp_lines) + "\n"
                    f"    _exports = Nilai::peta(std::move(_exp));\n"
                    f"    return _exports;\n}}")
                return {
                    "init_fn": init_fn,
                    "classes_by_name": {
                        name: meta["id"]
                        for name, meta in self._unit_classes.items()
                    },
                }

            return "\n".join(body_lines)
        finally:
            (
                self.functions, self.fn_map, self.fn_nodes, self._unboxed_fns,
                self._unit_classes, self._unit_traits, self._unit_imports, self._unit_top_globals,
                self._unit_prefix, self.globals, self.globals_declared,
                self._global_utypes, self._global_decl_types,
                self.scopes, self._scope_utypes, self._scope_decl_types,
                self._unbox_plan_stack, self._main_unboxed_vars,
                self.in_function, self._current_fn_utype, self.loop_depth,
                self._current_class_parent_id, self._current_class_ini_cpp,
            ) = saved

    def _gen_class_method(self, cls_meta, method):
        cls_id = cls_meta["id"]
        cls_name = cls_meta["node"].name
        if getattr(method, "izin", None) is not None:
            raise UnsupportedFeature(
                f"izin pada method '{cls_name}.{method.name}' (mode interpreter)",
                method)
        is_async = getattr(method, "is_async", False)
        parent_id = cls_meta["parent_id"]
        m_cpp = self.cpp_name(method.name, f"mth_{cls_id}_")
        ini_cpp = self.fresh("ini")
        margs = self.fresh("ma")
        required = self._required_prefix(method)
        total = len(method.params)
        pt = getattr(method, "param_types", None) or {}
        raw_ret = getattr(method, "return_type", None)
        checked_ret = raw_ret if (
            raw_ret and raw_ret.lower() not in ("semua", "any")) else None
        has_jamin = getattr(method, "jamin", None) is not None

        saved_scopes = (self.scopes, self._scope_utypes, self._scope_decl_types)
        saved_ctx = (
            self.in_function, self._current_fn_utype, self.loop_depth,
            self._current_class_parent_id, self._current_class_ini_cpp,
        )
        self.scopes = []
        self._scope_utypes = []
        self._scope_decl_types = []
        self._push_scope()
        self.in_function = True
        self._current_fn_utype = None
        self.loop_depth = 0
        self._current_class_parent_id = parent_id
        self._current_class_ini_cpp = ini_cpp
        try:
            self.scopes[-1]["ini"] = (ini_cpp, True)
            self.scopes[-1]["this"] = (ini_cpp, True)
            self.scopes[-1]["self"] = (ini_cpp, True)
            bind_lines = [
                f"    cekArity({_cpp_string(cls_name + '.' + method.name)}, "
                f"{margs}.size(), {required}, {total});"
            ]
            param_cpps = []
            for idx, (pname, default) in enumerate(method.params):
                ptype = pt.get(pname)
                pcpp = self.declare(pname, False, decl_type=ptype)
                param_cpps.append((pname, pcpp))
                if default is None:
                    init_v = f"{margs}[{idx}]"
                else:
                    def_cpp = self.gen_expr(default)
                    init_v = (f"({margs}.size() > {idx}) "
                              f"? {margs}[{idx}] : ({def_cpp})")
                if ptype and ptype.lower() not in ("semua", "any"):
                    init_v = self._wrap_type_check(init_v, ptype)
                bind_lines.append(f"    Nilai {pcpp} = {init_v};")

            syarat = getattr(method, "syarat", None)
            if syarat is not None:
                cond = self.gen_bool_cond(syarat)
                bind_lines.append(
                    f"    if (!({cond})) gagal("
                    f"{_cpp_string('Pra-kondisi (syarat) method ' + repr(method.name) + ' dilanggar')});")

            local_plan = self._analyze_stmts_unboxed(
                method.body.statements, self._current_env_utypes(),
                forbidden={p for p, _ in method.params} | {"ini", "this", "self"})
            self._unbox_plan_stack.append(local_plan)
            try:
                body_stmts = [
                    self.gen_stmt(st, 1) for st in method.body.statements]
            finally:
                self._unbox_plan_stack.pop()

            if checked_ret is not None or has_jamin:
                res_cpp = self.fresh("mRes")
                inner = "\n".join(body_stmts)
                exec_lines = [
                    f"    Nilai {res_cpp} = ([&]() -> Nilai {{\n{inner}\n"
                    f"        return Nilai();\n    }}());"
                ]
                if checked_ret is not None:
                    exec_lines.append(
                        f"    {res_cpp} = {self._wrap_type_check(res_cpp, checked_ret)};")
                if has_jamin:
                    self.scopes[-1]["hasil"] = (res_cpp, False)
                    jcond = self.gen_bool_cond(method.jamin)
                    exec_lines.append(
                        f"    if (!({jcond})) gagal("
                        f"{_cpp_string('Pasca-kondisi (jamin) method ' + repr(method.name) + ' dilanggar (hasil: ')} "
                        f"+ teksNilai({res_cpp}) + \")\");")
                exec_lines.append(f"    return {res_cpp};")
            else:
                exec_lines = body_stmts + ["    return Nilai();"]

            if is_async:
                async_inner = "\n".join(exec_lines)
                full_body = "\n".join(bind_lines + [
                    f"    return ns_jalankan_latar([=]() mutable -> Nilai {{\n{async_inner}\n    }});"
                ])
            else:
                full_body = "\n".join(bind_lines + exec_lines)
        finally:
            self.scopes, self._scope_utypes, self._scope_decl_types = saved_scopes
            (
                self.in_function, self._current_fn_utype, self.loop_depth,
                self._current_class_parent_id, self._current_class_ini_cpp,
            ) = saved_ctx

        code = (f"static Nilai {m_cpp}(const Nilai& {ini_cpp}, "
                f"const vector<Nilai>& {margs}) {{\n"
                f"    KedalamanRekursiGuard _kg;\n{full_body}\n}}")
        return m_cpp, code

    def _gen_class(self, cls_meta):
        cnode = cls_meta["node"]
        cls_id = cls_meta["id"]
        cls_cpp = cls_meta["cpp"]
        parent_id = cls_meta["parent_id"]
        parts = []

        # 1. initFields_<cls_id>
        ini_cpp = self.fresh("ini")
        field_lines = []
        if parent_id:
            field_lines.append(f"    initFields_{parent_id}({ini_cpp});")
        for fdecl in cnode.fields:
            val = self.gen_expr(fdecl.value) if fdecl.value is not None else "Nilai()"
            val = self._wrap_type_check(val, fdecl.type_name)
            field_lines.append(
                f"    ambilObjekKelas({ini_cpp})->fields[{_cpp_string(fdecl.name)}] = {val};")
        parts.append(
            f"static void initFields_{cls_id}(const Nilai& {ini_cpp}) {{\n"
            + ("\n".join(field_lines) + "\n" if field_lines else "")
            + "}")

        # 2. Semua method kelas
        method_map = []
        for m in cnode.methods:
            with self._generic_scope(m):
                m_cpp, m_code = self._gen_class_method(cls_meta, m)
            parts.append(m_code)
            method_map.append((m.name, m_cpp))

        # 3. Konstruktor buat_<cls_id>
        ctor_fn = f"buat_{cls_id}"
        parts.append(
            f"static Nilai {ctor_fn}(const vector<Nilai>& _cargs) {{\n"
            f"    KedalamanRekursiGuard _kg;\n"
            f"    auto _obj = make_shared<ObjekKelasMohede>();\n"
            f"    _obj->namaKelas = {_cpp_string(cnode.name)};\n"
            f"    _obj->idKelas = {_cpp_string(cls_id)};\n"
            f"    Nilai _inst = nilaiObjekKelas(_obj);\n"
            f"    initFields_{cls_id}(_inst);\n"
            f"    if (auto _ct = cariMetodeKelas({_cpp_string(cls_id)}, \"baru\")) {{ (*_ct)(_inst, _cargs); }}\n"
            f"    else if (auto _ct2 = cariMetodeKelas({_cpp_string(cls_id)}, \"init\")) {{ (*_ct2)(_inst, _cargs); }}\n"
            f"    else if (auto _ct3 = cariMetodeKelas({_cpp_string(cls_id)}, \"constructor\")) {{ (*_ct3)(_inst, _cargs); }}\n"
            f"    else if (!_cargs.empty()) {{\n"
            f"        gagal({_cpp_string('Kelas ' + repr(cnode.name) + ' tidak memiliki konstruktor baru(...) tetapi diberi ')} + to_string(_cargs.size()) + \" argumen\");\n"
            f"    }}\n"
            f"    return _inst;\n}}")

        # 4. Pendaftaran metadata kelas daftarKelas_<cls_id>
        reg_lines = [
            f"    auto& _info = registriKelas()[{_cpp_string(cls_id)}];",
            f"    _info.namaKelas = {_cpp_string(cnode.name)};",
            f"    _info.idInduk = {_cpp_string(parent_id)};",
        ]
        for trait in cls_meta.get("traits", []):
            reg_lines.append(f"    _info.sifat.insert({_cpp_string(trait)});")
        for mname, m_cpp in method_map:
            reg_lines.append(
                f"    _info.metode[{_cpp_string(mname)}] = {m_cpp};")
        reg_lines.append(
            f"    {cls_cpp} = nilaiRefKelas({_cpp_string(cnode.name)}, "
            f"{_cpp_string(cls_id)}, {ctor_fn});")
        parts.append(
            f"static void daftarKelas_{cls_id}() {{\n"
            + "\n".join(reg_lines) + "\n}")
        return "\n".join(parts)

    def generate(self):
        self._all_global_decls = []
        self._all_protos = []
        self._all_defs = []
        self._modules_cache = {}
        self._import_stack = set()
        self._mod_counter = 0

        root_path = Path(self.source_path).resolve() if self.source_path else None
        if root_path is not None:
            self._import_stack.add(root_path)
        try:
            main_body = self._compile_unit(
                self.program, root_path, "", is_main=True)
        finally:
            if root_path is not None:
                self._import_stack.discard(root_path)

        parts = [CPP_PRELUDE.strip(),
                 "const Nilai NS_PI = 3.141592653589793;",
                 "const Nilai NS_E = 2.718281828459045;"]
        parts.append(
            "static Nilai ns_tabrakan2(const vector<Nilai>& a) { "
            "cekArity(\"cekTabrakan\", a.size(), 2, 2); "
            "return Nilai(ns_tabrakan(a[0], a[1])); }")
        if getattr(self, "_pakai_lumbung", False):
            parts.append(Path(__file__).with_name("lumbung.hpp").read_text(encoding="utf-8"))
            parts.append(r"""
static Nilai ns_lumbung(const string& nama, const vector<Nilai>& args) {
    return lumbung::operasi(nama, args, [](const Nilai& v) -> const string& {
        if (!v.isString()) gagal("argumen Lumbung wajib teks");
        return v.asStringRaw();
    }, [](const auto& x) { return Nilai(x); });
}
""")
        parts.extend(self._all_global_decls)
        parts.extend(self._all_protos)
        parts.extend(self._all_defs)
        parts.append(
            "int main() {\n"
            "    ios::sync_with_stdio(false);\n"
            "    cin.tie(nullptr);\n"
            "    try {\n"
            + (main_body + "\n" if main_body else "")
            + "    tungguSemuaLatar();\n"
            + "    } catch (const std::exception& e) {\n"
            "        cerr << \"Error Runtime: \" << e.what() << \"\\n\";\n"
            "        return 1;\n"
            "    }\n"
            "    return 0;\n"
            "}")
        return "\n\n".join(parts) + "\n"

    def _cpp_literal_from_python(self, value, node=None):
        if value is None:
            return "Nilai()"
        if value is True:
            return "Nilai(true)"
        if value is False:
            return "Nilai(false)"
        if isinstance(value, int):
            if value == -9223372036854775808:
                return "Nilai((-9223372036854775807LL - 1LL))"
            if -9223372036854775807 <= value <= 9223372036854775807:
                return f"Nilai({value}LL)"
            if 9223372036854775807 < value <= 18446744073709551615:
                raise UnsupportedFeature(
                    "Literal bulat unsigned > INT64_MAX memerlukan interpreter atau profil inti",
                    node)
            raise UnsupportedFeature(f"literal bulat di luar 64-bit: {value}", node)
        if isinstance(value, float):
            text = repr(value)
            if "." not in text and "e" not in text and "E" not in text:
                text += ".0"
            return f"Nilai({text})"
        if isinstance(value, str):
            return f"Nilai(string({_cpp_string(value)}))"
        if isinstance(value, list):
            items = ", ".join(
                self._cpp_literal_from_python(v, node) for v in value)
            return f"Nilai::daftar(std::vector<Nilai>{{{items}}})"
        if isinstance(value, dict):
            pairs = ", ".join(
                "{" + _cpp_string(str(k)) + ", "
                + self._cpp_literal_from_python(v, node) + "}"
                for k, v in value.items())
            return ("Nilai::peta(std::map<std::string, Nilai>"
                    f"{{{pairs}}})")
        raise UnsupportedFeature(
            f"nilai kompilasi bertipe {type(value).__name__}", node)

    def _execute_compile_blocks(self, top_global_decls, global_decl_lines):
        """Jalankan blok `kompilasi {}` saat transpilasi (compile-time).

        Variabel baru yang didefinisikan blok menjadi global C++ yang
        diinisialisasi dari nilai hasil eksekusi kompilasi.
        """
        comptime_globals = {}
        if not any(isinstance(s, ast.KompilasiStmt)
                   for s in self.program.statements):
            return comptime_globals
        from .errors import MohedeError, ReturnSignal
        from .interpreter import Interpreter
        interp = Interpreter()
        env = interp.make_global_env()
        for stmt in self.program.statements:
            if isinstance(stmt, ast.LetDecl):
                try:
                    with contextlib.redirect_stdout(io.StringIO()):
                        interp.exec_stmt(stmt, env)
                except Exception:
                    pass
            elif isinstance(stmt, ast.KompilasiStmt):
                try:
                    with contextlib.redirect_stdout(io.StringIO()):
                        interp._exec_statements(
                            stmt.body.statements, env)
                except ReturnSignal:
                    pass
                except MohedeError:
                    raise
                for name, value in list(env.vars.items()):
                    if id(value) in interp._builtin_value_ids:
                        continue
                    if type(value).__name__ in (
                            "Namespace", "MohedeFunction",
                            "BuiltinFunction", "BoundMethod",
                            "NSBoundMethod", "MohedeClass") \
                            or hasattr(value, "__ns_type__"):
                        continue
                    if name in ("PI", "E") or name in top_global_decls:
                        continue
                    cpp = self.cpp_name(name, f"n_{self._unit_prefix}")
                    entry = (cpp, name in env.consts)
                    top_global_decls[name] = entry
                    comptime_globals[name] = entry
                    literal = self._cpp_literal_from_python(value, stmt)
                    global_decl_lines.append(f"Nilai {cpp} = {literal};")
        return comptime_globals

    def _required_prefix(self, fn):
        return self._required_prefix_params(fn.params, fn)

    def _required_prefix_params(self, params, node):
        trailing_defaults = 0
        for _name, default in reversed(params):
            if default is not None:
                trailing_defaults += 1
            else:
                break
        required = len(params) - trailing_defaults
        # Default hanya boleh di ekor parameter (untuk overload prefix).
        for _name, default in params[:required]:
            if default is not None:
                raise UnsupportedFeature(
                    "parameter wajib setelah parameter ber-default", node)
        return required

    def gen_function(self, fn):
        public_name = self.functions[fn.name]
        pt = getattr(fn, "param_types", None) or {}
        has_jamin = getattr(fn, "jamin", None) is not None
        is_async = getattr(fn, "is_async", False)

        # Jalur 1: Spesialisasi Unboxed C++23 murni + pembungkus Nilai
        if fn.name in self._unboxed_fns:
            u_name, ret_u, param_us = self._unboxed_fns[fn.name]
            ret_cpp = _CPP_UTYPE[ret_u]
            ret_label = getattr(fn, "return_type", None) or ret_u
            self.scopes = []
            self._scope_utypes = []
            self._scope_decl_types = []
            self._push_scope()
            self.in_function = True
            self._current_fn_utype = ret_u
            self._current_fn_ret_label = ret_label
            self.loop_depth = 0
            u_params = []
            param_cpps = []
            for (pname, _default), pu in zip(fn.params, param_us):
                cpp = self.declare(pname, False, utype=pu, decl_type=pt.get(pname))
                param_cpps.append(cpp)
                u_params.append(f"{_CPP_UTYPE[pu]} {cpp}")
            local_plan = self._analyze_stmts_unboxed(
                fn.body.statements, self._current_env_utypes(),
                forbidden={p for p, _ in fn.params})
            self._unbox_plan_stack.append(local_plan)
            syarat_lines = []
            body_lines = []
            falloff_err = (
                f"gagal({_cpp_string('Tipe tidak cocok: diharapkan ' + str(ret_label) + ', mendapat null (nilai: null)')});"
            )
            try:
                syarat = getattr(fn, "syarat", None)
                if syarat is not None:
                    cond = self.gen_bool_cond(syarat)
                    syarat_lines.append(
                        f"    if (!({cond})) gagal("
                        f"{_cpp_string('Pra-kondisi (syarat) fungsi ' + repr(fn.name) + ' dilanggar')});")
                body_lines.extend(
                    self.gen_stmt(stmt, 1) for stmt in fn.body.statements)
            finally:
                self._unbox_plan_stack.pop()
                self._current_fn_utype = None
                self.in_function = False
            if has_jamin:
                hasil_cpp = self.fresh("hasilKontrak")
                self.scopes[-1]["hasil"] = (hasil_cpp, False)
                self._scope_utypes[-1]["hasil"] = ret_u
                try:
                    jamin_cond = self.gen_bool_cond(fn.jamin)
                finally:
                    self._pop_scope()
                inner = "\n".join(body_lines)
                code = (
                    f"static {ret_cpp} {u_name}({', '.join(u_params)}) {{\n"
                    f"    KedalamanRekursiGuard _kg;\n"
                    + ("\n".join(syarat_lines) + "\n" if syarat_lines else "")
                    + f"    {ret_cpp} {hasil_cpp} = ([&]() -> {ret_cpp} {{\n"
                    + f"{inner}\n"
                    + f"        {falloff_err}\n"
                    + f"    }}());\n"
                    + f"    if (!({jamin_cond})) gagal("
                    + f"{_cpp_string('Pasca-kondisi (jamin) fungsi ' + repr(fn.name) + ' dilanggar (hasil: ')} "
                    + f"+ teksNilai(Nilai({hasil_cpp})) + \")\");\n"
                    + f"    return {hasil_cpp};\n}}"
                )
            else:
                self._pop_scope()
                body = "\n".join(syarat_lines + body_lines)
                code = (f"static {ret_cpp} {u_name}({', '.join(u_params)}) {{\n"
                        f"    KedalamanRekursiGuard _kg;\n"
                        f"{body}\n"
                        f"    {falloff_err}\n}}")
            boxed_params = ", ".join(f"Nilai {cpp}" for cpp in param_cpps)
            unbox_args = ", ".join(
                f"{_UNBOX_FN[pu]}({cpp})"
                for cpp, pu in zip(param_cpps, param_us))
            code += (
                f"\nNilai {public_name}({boxed_params}) {{\n"
                f"    return Nilai({u_name}({unbox_args}));\n}}")
            return code

        # Jalur 2: Fungsi Nilai umum (dengan cekTipe parameter/return + lokal unboxed)
        raw_ret = getattr(fn, "return_type", None)
        checked_ret = raw_ret if (
            raw_ret and raw_ret.lower() not in ("semua", "any")) else None
        need_sync_wrap = has_jamin or (checked_ret is not None)
        sync_name = public_name + "__sync" if is_async else public_name
        self.scopes = []
        self._scope_utypes = []
        self._scope_decl_types = []
        self._push_scope()
        self.in_function = True
        self._current_fn_utype = None
        self.loop_depth = 0
        params = []
        param_cpps = []
        head_lines = []
        body_lines = []
        for pname, _default in fn.params:
            ptype = pt.get(pname)
            cpp = self.declare(pname, False, decl_type=ptype)
            param_cpps.append(cpp)
            params.append(f"Nilai {cpp}")
            if ptype and ptype.lower() not in ("semua", "any"):
                head_lines.append(
                    f"    {cpp} = {self._wrap_type_check(cpp, ptype)};")
        local_plan = self._analyze_stmts_unboxed(
            fn.body.statements, self._current_env_utypes(),
            forbidden={p for p, _ in fn.params})
        self._unbox_plan_stack.append(local_plan)
        try:
            syarat = getattr(fn, "syarat", None)
            if syarat is not None:
                cond = self.gen_bool_cond(syarat)
                head_lines.append(
                    f"    if (!({cond})) gagal("
                    f"{_cpp_string('Pra-kondisi (syarat) fungsi ' + repr(fn.name) + ' dilanggar')});")
            body_lines.extend(
                self.gen_stmt(stmt, 1) for stmt in fn.body.statements)
        finally:
            self._unbox_plan_stack.pop()
            self.in_function = False
        if need_sync_wrap:
            hasil_cpp = self.fresh("hasilKontrak")
            inner = "\n".join(body_lines)
            wrap_lines = list(head_lines) + [
                f"    Nilai {hasil_cpp} = ([&]() -> Nilai {{\n{inner}\n"
                f"        return Nilai();\n    }}());",
            ]
            if checked_ret is not None:
                wrap_lines.append(
                    f"    {hasil_cpp} = {self._wrap_type_check(hasil_cpp, checked_ret)};")
            if has_jamin:
                self.scopes[-1]["hasil"] = (hasil_cpp, False)
                try:
                    jamin_cond = self.gen_bool_cond(fn.jamin)
                finally:
                    self._pop_scope()
                wrap_lines.append(
                    f"    if (!({jamin_cond})) gagal("
                    f"{_cpp_string('Pasca-kondisi (jamin) fungsi ' + repr(fn.name) + ' dilanggar (hasil: ')} "
                    f"+ teksNilai({hasil_cpp}) + \")\");")
            else:
                self._pop_scope()
            wrap_lines.append(f"    return {hasil_cpp};")
            code = (
                f"Nilai {sync_name}({', '.join(params)}) {{\n"
                f"    KedalamanRekursiGuard _kg;\n"
                + "\n".join(wrap_lines) + "\n}")
        else:
            self._pop_scope()
            body = "\n".join(head_lines + body_lines)
            code = (f"Nilai {sync_name}({', '.join(params)}) {{\n"
                    f"    KedalamanRekursiGuard _kg;\n{body}\n"
                    f"    return Nilai();\n}}")
        call_args = ", ".join(param_cpps)
        if is_async:
            code += (
                f"\nNilai {public_name}({', '.join(params)}) {{\n"
                f"    return ns_jalankan_latar([=]() -> Nilai {{ "
                f"return {sync_name}({call_args}); }});\n}}")
        return code

    def gen_overloads(self, fn):
        results = []
        required = self._required_prefix(fn)
        if required == len(fn.params):
            return results
        full = self.functions[fn.name]
        param_cpps = [self.cpp_name(p) for p, _ in fn.params]
        saved_scopes = self.scopes
        saved_utypes = self._scope_utypes
        saved_dtypes = self._scope_decl_types
        self.scopes = []
        self._scope_utypes = []
        self._scope_decl_types = []
        self._push_scope()
        self.in_function = False
        try:
            defaults = []
            for pname, default in fn.params:
                defaults.append(
                    self.gen_expr(default) if default is not None
                    else None)
                self.scopes[-1][pname] = (self.cpp_name(pname), False)
        finally:
            self.scopes = saved_scopes
            self._scope_utypes = saved_utypes
            self._scope_decl_types = saved_dtypes
        for k in range(required, len(fn.params)):
            sig = ", ".join(f"Nilai {c}" for c in param_cpps[:k])
            call_args = list(param_cpps[:k]) + defaults[k:]
            results.append(
                f"Nilai {full}({sig}) {{\n"
                f"    KedalamanRekursiGuard _kg;\n"
                f"    return {full}({', '.join(call_args)});\n}}")
        return results

    # ---------------------------------------------------------- blok
    def _indent(self, text, level):
        pad = "    " * level
        return "\n".join(pad + line if line.strip() else line
                         for line in text.splitlines())

    def gen_block(self, block, indent):
        self._push_scope()
        plan = self._analyze_stmts_unboxed(
            block.statements, self._current_env_utypes())
        self._unbox_plan_stack.append(plan)
        try:
            inner = "\n".join(
                self.gen_stmt(stmt, 0) for stmt in block.statements)
        finally:
            self._unbox_plan_stack.pop()
            self._pop_scope()
        if not inner.strip():
            return "{\n" + "    " * indent + "}"
        return "{\n" + self._indent(inner, indent + 1) + \
            "\n" + "    " * indent + "}"

    def gen_block_in_scope(self, block, indent):
        plan = self._analyze_stmts_unboxed(
            block.statements, self._current_env_utypes())
        self._unbox_plan_stack.append(plan)
        try:
            inner = "\n".join(
                self.gen_stmt(stmt, 0) for stmt in block.statements)
        finally:
            self._unbox_plan_stack.pop()
        if not inner.strip():
            return "{\n" + "    " * indent + "}"
        return "{\n" + self._indent(inner, indent + 1) + \
            "\n" + "    " * indent + "}"

    # ---------------------------------------------------------- statement
    def gen_stmt(self, node, indent=0):
        pad = "    " * indent
        if isinstance(node, ast.LetDecl):
            if getattr(node, "reactive", False):
                raise UnsupportedFeature(
                    "variabel reaktif (mode interpreter)", node)
            if getattr(node, "persistent", False):
                raise UnsupportedFeature(
                    "variabel kekal (mode interpreter)", node)
            plan_u = self._current_unbox_plan().get(node.name)
            if plan_u is not None:
                val_u = self._gen_coerced_u(node.value, plan_u) \
                    if node.value is not None else _DEFAULT_UVAL[plan_u]
                cpp = self.declare(
                    node.name, node.is_const,
                    utype=plan_u, decl_type=node.type_name,
                    fresh_if_shadow=True)
                prefix = f"const {_CPP_UTYPE[plan_u]} " if node.is_const \
                    else f"{_CPP_UTYPE[plan_u]} "
                return f"{pad}{prefix}{cpp} = {val_u};"
            value = self.gen_expr(node.value) \
                if node.value is not None else "Nilai()"
            value = self._wrap_type_check(value, node.type_name)
            if not self.scopes:
                # Top-level di main(): variabel sudah dideklarasikan di file scope.
                existing = self.globals.get(node.name)
                if existing is not None and existing[1]:
                    raise UnsupportedFeature(
                        f"mendefinisikan ulang konstanta '{node.name}'", node)
                cpp = self.declare(
                    node.name, node.is_const, decl_type=node.type_name)
                return f"{pad}{cpp} = {value};"
            if node.name in self.scopes[-1]:
                cpp, prev_const = self.scopes[-1][node.name]
                if prev_const:
                    raise UnsupportedFeature(
                        f"mendefinisikan ulang konstanta '{node.name}'", node)
                self.scopes[-1][node.name] = (cpp, node.is_const)
                self._scope_utypes[-1].pop(node.name, None)
                if node.type_name:
                    self._scope_decl_types[-1][node.name] = node.type_name
                else:
                    self._scope_decl_types[-1].pop(node.name, None)
                return f"{pad}{cpp} = {value};"
            cpp = self.declare(
                node.name, node.is_const, decl_type=node.type_name,
                fresh_if_shadow=True)
            prefix = "const Nilai " if node.is_const else "Nilai "
            return f"{pad}{prefix}{cpp} = {value};"
        if isinstance(node, ast.BackgroundStmt):
            return f"{pad}{self._gen_background(node)};"
        if isinstance(node, ast.IzinBlockStmt):
            raise UnsupportedFeature(
                "blok izin(...) (mode interpreter)", node)
        if isinstance(node, ast.KompilasiStmt):
            raise UnsupportedFeature(
                "blok kompilasi di dalam fungsi/blok (mode interpreter)",
                node)
        if isinstance(node, ast.ExprStmt):
            if isinstance(node.expr, ast.MatchExpr):
                return self._gen_match_stmt(node.expr, indent)
            if isinstance(node.expr, (ast.AssignExpr, ast.UpdateExpr, ast.Call)):
                u_expr, ut = self.gen_expr_u(node.expr)
                if ut is not None:
                    return f"{pad}{u_expr};"
            return f"{pad}{self.gen_expr(node.expr)};"
        if isinstance(node, ast.Block):
            return self.gen_block(node, indent)
        if isinstance(node, ast.IfStmt):
            return self._gen_if(node, indent)
        if isinstance(node, ast.WhileStmt):
            cond = self.gen_bool_cond(node.condition)
            self.loop_depth += 1
            try:
                body = self.gen_block(node.body, indent)
            finally:
                self.loop_depth -= 1
            return f"{pad}while ({cond}) {body}"
        if isinstance(node, ast.RepeatStmt):
            count_cpp = self.fresh("ulang")
            index_cpp = self.fresh("i")
            u_cnt, u_ct = self.gen_expr_u(node.count)
            if u_ct == "i64":
                count_init = (f"long long {count_cpp} = ({u_cnt}); "
                              f"if ({count_cpp} < 0) gagal(\"'ulangi' butuh jumlah >= 0\");")
            else:
                count_expr = self.gen_expr(node.count)
                count_init = f"long long {count_cpp} = ulangHitung({count_expr});"
            self.loop_depth += 1
            try:
                body = self.gen_block(node.body, indent)
            finally:
                self.loop_depth -= 1
            return (f"{pad}{{\n"
                    f"{pad}    {count_init}\n"
                    f"{pad}    for (long long {index_cpp} = 0; "
                    f"{index_cpp} < {count_cpp}; ++{index_cpp}) "
                    f"{body}\n"
                    f"{pad}}}")
        if isinstance(node, ast.ForInStmt):
            iter_cpp = self.fresh("daftar")
            item_cpp = self.fresh("itemV")
            iterable = self.gen_expr(node.iterable)
            self._push_scope()
            try:
                var_cpp = self.declare(node.var_name, False)
                plan = self._analyze_stmts_unboxed(
                    node.body.statements, self._current_env_utypes(),
                    forbidden={node.var_name})
                self._unbox_plan_stack.append(plan)
                self.loop_depth += 1
                try:
                    inner = "\n".join(
                        self.gen_stmt(s, 0)
                        for s in node.body.statements)
                finally:
                    self.loop_depth -= 1
                    self._unbox_plan_stack.pop()
            finally:
                self._pop_scope()
            inner_indented = self._indent(inner, indent + 2) \
                if inner.strip() else ""
            lines = [
                f"{pad}{{",
                f"{pad}    auto {iter_cpp} = daftarItem({iterable});",
                f"{pad}    for (auto&& {item_cpp} : {iter_cpp}) {{",
                f"{pad}        Nilai {var_cpp} = {item_cpp};",
            ]
            if inner_indented:
                lines.append(inner_indented)
            lines.append(f"{pad}    }}")
            lines.append(f"{pad}}}")
            return "\n".join(lines)
        if isinstance(node, ast.ForStmt):
            return self._gen_for_c(node, indent)
        if isinstance(node, ast.ForRangeStmt):
            return self._gen_for_range(node, indent)
        if isinstance(node, ast.TryStmt):
            body = self.gen_block(node.body, indent)
            err_cpp = self.fresh("e")
            self._push_scope()
            try:
                err_decl = ""
                forbid = set()
                if node.catch_var:
                    var_cpp = self.declare(node.catch_var, False)
                    err_decl = f"Nilai {var_cpp} = Nilai(string({err_cpp}.what())); "
                    forbid.add(node.catch_var)
                plan = self._analyze_stmts_unboxed(
                    node.catch_body.statements, self._current_env_utypes(),
                    forbidden=forbid)
                self._unbox_plan_stack.append(plan)
                try:
                    catch_inner = "\n".join(
                        self.gen_stmt(s, 0)
                        for s in node.catch_body.statements)
                finally:
                    self._unbox_plan_stack.pop()
            finally:
                self._pop_scope()
            catch_body = self._indent(catch_inner, indent + 1) \
                if catch_inner.strip() else ""
            return (f"{pad}try {body} catch (const std::exception& "
                    f"{err_cpp}) {{\n"
                    f"{pad}    {err_decl}\n"
                    + (catch_body + "\n" if catch_body else "")
                    + f"{pad}}}")
        if isinstance(node, ast.ReturnStmt):
            if not self.in_function:
                raise UnsupportedFeature(
                    "'return' di luar fungsi", node)
            if self._current_fn_utype is not None:
                if node.value is None:
                    lbl = getattr(self, "_current_fn_ret_label", self._current_fn_utype)
                    return (
                        f"{pad}gagal("
                        f"{_cpp_string('Tipe tidak cocok: diharapkan ' + str(lbl) + ', mendapat null (nilai: null)')});"
                    )
                val = self._gen_coerced_u(node.value, self._current_fn_utype)
                return f"{pad}return {val};"
            value = self.gen_expr(node.value) \
                if node.value is not None else "Nilai()"
            return f"{pad}return {value};"
        if isinstance(node, ast.BreakStmt):
            if self.loop_depth == 0:
                raise UnsupportedFeature("'break' di luar perulangan", node)
            return f"{pad}break;"
        if isinstance(node, ast.ContinueStmt):
            if self.loop_depth == 0:
                raise UnsupportedFeature(
                    "'continue' di luar perulangan", node)
            return f"{pad}continue;"
        if isinstance(node, ast.FnDecl):
            raise UnsupportedFeature(
                "deklarasi fungsi di dalam blok/fungsi", node)
        if isinstance(node, (ast.ComponentDecl, ast.ModuleDecl)):
            raise UnsupportedFeature(
                "komponen/modul (pakai mode interpreter)", node)
        if isinstance(node, ast.ImportStmt):
            raise UnsupportedFeature(
                "import modul (pakai mode interpreter)", node)
        if isinstance(node, ast.ClassDecl):
            raise UnsupportedFeature(
                "kelas OOP (pakai mode interpreter)", node)
        raise UnsupportedFeature(
            f"pernyataan {type(node).__name__}", node)

    def _gen_if(self, node, indent):
        pad = "    " * indent
        cond = self.gen_bool_cond(node.condition)
        then = self.gen_block(node.then_block, indent)
        text = f"{pad}if ({cond}) {then}"
        if node.else_branch is not None:
            if isinstance(node.else_branch, ast.Block):
                els = self.gen_block(node.else_branch, indent)
                text += f" else {els}"
            else:
                nested = self._gen_if(node.else_branch, indent)
                text += f" else {nested[len(pad):]}"
        return text

    def _gen_for_c(self, node, indent):
        pad = "    " * indent
        self._push_scope()
        init_plan = {}
        if isinstance(node.init, ast.LetDecl):
            probe = [node.init]
            if node.condition is not None:
                probe.append(ast.ExprStmt(node.condition))
            if node.step is not None:
                probe.append(ast.ExprStmt(node.step))
            probe.append(node.body)
            init_plan = self._analyze_stmts_unboxed(
                probe, self._current_env_utypes())
        self._unbox_plan_stack.append(init_plan)
        try:
            if node.init is None:
                init = ""
            elif isinstance(node.init, ast.LetDecl):
                init = self.gen_stmt(node.init, 0).rstrip(";")
            elif isinstance(node.init, ast.ExprStmt):
                u_init, ut = self.gen_expr_u(node.init.expr)
                init = u_init if ut is not None else self.gen_expr(node.init.expr)
            else:
                raise UnsupportedFeature("init for", node.init)
            cond_cpp = self.gen_bool_cond(node.condition) \
                if node.condition is not None else "true"
            if node.step is not None:
                u_step, ust = self.gen_expr_u(node.step)
                step = u_step if ust is not None else self.gen_expr(node.step)
            else:
                step = ""
            self._push_scope()
            body_plan = self._analyze_stmts_unboxed(
                node.body.statements, self._current_env_utypes())
            self._unbox_plan_stack.append(body_plan)
            self.loop_depth += 1
            try:
                inner = "\n".join(
                    self.gen_stmt(s, 0) for s in node.body.statements)
            finally:
                self.loop_depth -= 1
                self._unbox_plan_stack.pop()
                self._pop_scope()
        finally:
            self._unbox_plan_stack.pop()
            self._pop_scope()
        inner_indented = self._indent(inner, indent + 1) \
            if inner.strip() else ""
        return (f"{pad}for ({init}; {cond_cpp}; {step}) {{\n"
                + (inner_indented + "\n" if inner_indented else "")
                + f"{pad}}}")

    def _gen_for_range(self, node, indent):
        pad = "    " * indent
        st_u, st_t = self.gen_expr_u(node.start)
        if st_t == "i64":
            st_expr = st_u
        else:
            st_expr = (
                f"rentangAngka({self.gen_expr(node.start)}, "
                f"\"Perulangan 'hitung/untuk ... sampai ...' butuh angka bulat\")"
            )
        en_u, en_t = self.gen_expr_u(node.end)
        if en_t == "i64":
            en_expr = en_u
        else:
            en_expr = (
                f"rentangAngka({self.gen_expr(node.end)}, "
                f"\"Perulangan 'hitung/untuk ... sampai ...' butuh angka bulat\")"
            )
        st_cpp = self.fresh("rngAwal")
        en_cpp = self.fresh("rngAkhir")
        sp_cpp = self.fresh("rngLangkah")
        cur_cpp = self.fresh("rngCur")
        if node.step is not None:
            sp_u, sp_t = self.gen_expr_u(node.step)
            if sp_t == "i64":
                sp_expr = sp_u
            else:
                sp_expr = (
                    f"rentangAngka({self.gen_expr(node.step)}, "
                    f"\"'langkah' pada perulangan harus berupa angka\")"
                )
        else:
            sp_expr = f"(({st_cpp} <= {en_cpp}) ? 1LL : -1LL)"

        body_captured = set()
        body_writes = {}
        self._collect_captured_and_writes(node.body, body_captured, body_writes)
        unbox_var = (
            self.enable_unbox
            and node.var_name not in body_captured
            and node.var_name not in body_writes
        )
        self._push_scope()
        try:
            var_cpp = self.declare(
                node.var_name, False,
                utype="i64" if unbox_var else None,
                fresh_if_shadow=True)
            self._push_scope()
            plan = self._analyze_stmts_unboxed(
                node.body.statements, self._current_env_utypes())
            self._unbox_plan_stack.append(plan)
            self.loop_depth += 1
            try:
                inner = "\n".join(
                    self.gen_stmt(s, 0) for s in node.body.statements)
            finally:
                self.loop_depth -= 1
                self._unbox_plan_stack.pop()
                self._pop_scope()
        finally:
            self._pop_scope()
        inner_indented = self._indent(inner, indent + 2) \
            if inner.strip() else ""
        bind_line = (
            f"{pad}        long long {var_cpp} = {cur_cpp};"
            if unbox_var else
            f"{pad}        Nilai {var_cpp}({cur_cpp});"
        )
        lines = [
            f"{pad}{{",
            f"{pad}    long long {st_cpp} = {st_expr};",
            f"{pad}    long long {en_cpp} = {en_expr};",
            f"{pad}    long long {sp_cpp} = {sp_expr};",
            f"{pad}    if ({sp_cpp} == 0) gagal(\"'langkah' pada perulangan tidak boleh 0\");",
            f"{pad}    for (long long {cur_cpp} = {st_cpp}; ({sp_cpp} > 0 ? {cur_cpp} <= {en_cpp} : {cur_cpp} >= {en_cpp}); {cur_cpp} += {sp_cpp}) {{",
            bind_line,
        ]
        if inner_indented:
            lines.append(inner_indented)
        lines.append(f"{pad}    }}")
        lines.append(f"{pad}}}")
        return "\n".join(lines)

    # ---------------------------------------------------------- analisis lambda
    def _collect_free_vars(self, node, bound):
        free = set()
        if node is None:
            return free
        if isinstance(node, ast.Var):
            if node.name not in bound:
                free.add(node.name)
            return free
        if isinstance(node, ast.Literal):
            return free
        if isinstance(node, ast.Spread):
            return self._collect_free_vars(node.expr, bound)
        if isinstance(node, ast.Ternary):
            free.update(self._collect_free_vars(node.condition, bound))
            free.update(self._collect_free_vars(node.then_expr, bound))
            free.update(self._collect_free_vars(node.else_expr, bound))
            return free
        if isinstance(node, ast.ListLiteral):
            for e in node.elements:
                free.update(self._collect_free_vars(e, bound))
            return free
        if isinstance(node, ast.MapLiteral):
            for k, v in node.pairs:
                free.update(self._collect_free_vars(k, bound))
                free.update(self._collect_free_vars(v, bound))
            return free
        if isinstance(node, ast.Binary):
            free.update(self._collect_free_vars(node.left, bound))
            free.update(self._collect_free_vars(node.right, bound))
            return free
        if isinstance(node, ast.Unary):
            free.update(self._collect_free_vars(node.operand, bound))
            return free
        if isinstance(node, ast.AssignExpr):
            free.update(self._collect_free_vars(node.target, bound))
            free.update(self._collect_free_vars(node.value, bound))
            return free
        if isinstance(node, ast.UpdateExpr):
            free.update(self._collect_free_vars(node.target, bound))
            return free
        if isinstance(node, ast.Call):
            free.update(self._collect_free_vars(node.callee, bound))
            for a in node.args:
                free.update(self._collect_free_vars(a, bound))
            return free
        if isinstance(node, ast.Index):
            free.update(self._collect_free_vars(node.obj, bound))
            free.update(self._collect_free_vars(node.index, bound))
            return free
        if isinstance(node, ast.Dot):
            free.update(self._collect_free_vars(node.obj, bound))
            return free
        if isinstance(node, ast.Lambda):
            inner_bound = set(bound)
            for pname, default in node.params:
                if default is not None:
                    free.update(self._collect_free_vars(default, inner_bound))
                inner_bound.add(pname)
            free.update(self._collect_free_vars(node.body, inner_bound))
            return free
        if isinstance(node, ast.Block):
            inner_bound = set(bound)
            for stmt in node.statements:
                if isinstance(stmt, ast.LetDecl):
                    free.update(self._collect_free_vars(stmt.value, inner_bound))
                    inner_bound.add(stmt.name)
                else:
                    free.update(self._collect_free_vars(stmt, inner_bound))
            return free
        if isinstance(node, ast.ExprStmt):
            return self._collect_free_vars(node.expr, bound)
        if isinstance(node, ast.ReturnStmt):
            return self._collect_free_vars(node.value, bound)
        if isinstance(node, ast.IfStmt):
            free.update(self._collect_free_vars(node.condition, bound))
            free.update(self._collect_free_vars(node.then_block, bound))
            free.update(self._collect_free_vars(node.else_branch, bound))
            return free
        if isinstance(node, ast.WhileStmt):
            free.update(self._collect_free_vars(node.condition, bound))
            free.update(self._collect_free_vars(node.body, bound))
            return free
        if isinstance(node, ast.RepeatStmt):
            free.update(self._collect_free_vars(node.count, bound))
            free.update(self._collect_free_vars(node.body, bound))
            return free
        if isinstance(node, ast.ForInStmt):
            free.update(self._collect_free_vars(node.iterable, bound))
            inner_bound = set(bound) | {node.var_name}
            free.update(self._collect_free_vars(node.body, inner_bound))
            return free
        if isinstance(node, ast.ForRangeStmt):
            free.update(self._collect_free_vars(node.start, bound))
            free.update(self._collect_free_vars(node.end, bound))
            if node.step is not None:
                free.update(self._collect_free_vars(node.step, bound))
            inner_bound = set(bound) | {node.var_name}
            free.update(self._collect_free_vars(node.body, inner_bound))
            return free
        if isinstance(node, ast.ForStmt):
            inner_bound = set(bound)
            if isinstance(node.init, ast.LetDecl):
                free.update(self._collect_free_vars(node.init.value, inner_bound))
                inner_bound.add(node.init.name)
            elif node.init is not None:
                free.update(self._collect_free_vars(node.init, inner_bound))
            free.update(self._collect_free_vars(node.condition, inner_bound))
            free.update(self._collect_free_vars(node.step, inner_bound))
            free.update(self._collect_free_vars(node.body, inner_bound))
            return free
        if isinstance(node, ast.TryStmt):
            free.update(self._collect_free_vars(node.body, bound))
            inner_bound = set(bound)
            if node.catch_var:
                inner_bound.add(node.catch_var)
            free.update(self._collect_free_vars(node.catch_body, inner_bound))
            return free
        if isinstance(node, ast.AwaitExpr):
            return self._collect_free_vars(node.operand, bound)
        if isinstance(node, (ast.BackgroundExpr, ast.BackgroundStmt)):
            return self._collect_free_vars(node.body, bound)
        if isinstance(node, ast.MatchExpr):
            free.update(self._collect_free_vars(node.subject, bound))
            for arm in node.arms:
                arm_bound = set(bound)
                for pat in arm.patterns:
                    if pat.kind == "literal":
                        free.update(self._collect_free_vars(pat.value, bound))
                    elif pat.kind == "range":
                        free.update(self._collect_free_vars(pat.value[0], bound))
                        free.update(self._collect_free_vars(pat.value[1], bound))
                    elif pat.kind == "bind":
                        arm_bound.add(pat.value)
                if arm.guard is not None:
                    free.update(self._collect_free_vars(arm.guard, arm_bound))
                free.update(self._collect_free_vars(arm.body, arm_bound))
            return free
        return free

    def _gen_fn_value(self, fn_name):
        fn = self.fn_map[fn_name]
        cpp_fn = self.functions[fn_name]
        required = self._required_prefix(fn)
        total = len(fn.params)
        args_v = self.fresh("a")
        cases = []
        for k in range(required, total + 1):
            call_args = ", ".join(f"{args_v}[{i}]" for i in range(k))
            cases.append(
                f"if ({args_v}.size() == {k}) return {cpp_fn}({call_args});")
        body = " ".join(cases)
        return (f"Nilai(std::function<Nilai(const std::vector<Nilai>&)>("
                f"[](const std::vector<Nilai>& {args_v}) -> Nilai {{ "
                f"cekArity({_cpp_string(fn_name)}, {args_v}.size(), "
                f"{required}, {total}); {body} return Nilai(); }}))")

    def _gen_background(self, node):
        saved_in_fn = self.in_function
        saved_loop = self.loop_depth
        saved_ut = self._current_fn_utype
        self.in_function = True
        self.loop_depth = 0
        self._current_fn_utype = None
        try:
            block_code = self.gen_block(node.body, 0)
        finally:
            self.in_function = saved_in_fn
            self.loop_depth = saved_loop
            self._current_fn_utype = saved_ut
        return (f"ns_jalankan_latar([=]() -> Nilai {{ {block_code} "
                f"return Nilai(); }})")

    def _gen_lambda(self, node):
        if getattr(node, "is_async", False):
            raise UnsupportedFeature(
                "lambda asinkron (mode interpreter)", node)
        if getattr(node, "syarat", None) is not None \
                or getattr(node, "jamin", None) is not None \
                or getattr(node, "izin", None) is not None:
            raise UnsupportedFeature(
                "kontrak/izin pada lambda (mode interpreter)", node)
        if node.name:
            raise UnsupportedFeature(
                "lambda bernama (mode interpreter)", node)
        required = self._required_prefix_params(node.params, node)
        bound = {p for p, _ in node.params}
        free_vars = set()
        seen_params = set()
        for pname, default in node.params:
            if default is not None:
                free_vars.update(self._collect_free_vars(default, seen_params))
            seen_params.add(pname)
        free_vars.update(self._collect_free_vars(node.body, bound))

        for var in free_vars:
            if self.is_module_name(var):
                if var in ("Waktu", "Time", "Berkas", "File", "Lumbung",
                           "JSON", "Kripto", "Crypto"):
                    continue
                raise UnsupportedFeature(
                    f"modul '{var}' (mode interpreter)", node)
            local = self.lookup_local(var)
            if local is not None:
                if not local[1]:
                    raise UnsupportedFeature(
                        "closure atas variabel lokal (mode interpreter)", node)
            elif var in self.globals or var in self.functions \
                    or var in BUILTIN_MAP:
                continue
            else:
                raise UnsupportedFeature(
                    f"variabel '{var}' tidak terdaftar", node)

        args_v = self.fresh("la")
        total = len(node.params)
        pt = getattr(node, "param_types", None) or {}
        raw_ret = getattr(node, "return_type", None)
        checked_ret = raw_ret if (
            raw_ret and raw_ret.lower() not in ("semua", "any")) else None
        saved_in_fn = self.in_function
        saved_loop = self.loop_depth
        saved_ut = self._current_fn_utype
        self._push_scope()
        self.in_function = True
        self.loop_depth = 0
        self._current_fn_utype = None
        try:
            bind_lines = [
                f"cekArity(\"<anonim>\", {args_v}.size(), {required}, {total});"
            ]
            for idx, (pname, default) in enumerate(node.params):
                ptype = pt.get(pname)
                pcpp = self.declare(pname, False, decl_type=ptype)
                if default is None:
                    init_v = f"{args_v}[{idx}]"
                else:
                    def_cpp = self.gen_expr(default)
                    init_v = (f"({args_v}.size() > {idx}) "
                              f"? {args_v}[{idx}] : ({def_cpp})")
                if ptype and ptype.lower() not in ("semua", "any"):
                    init_v = self._wrap_type_check(init_v, ptype)
                bind_lines.append(f"Nilai {pcpp} = {init_v};")
            if node.body_is_block:
                plan = self._analyze_stmts_unboxed(
                    node.body.statements, self._current_env_utypes(),
                    forbidden=bound)
                self._unbox_plan_stack.append(plan)
                try:
                    body_lines = [
                        self.gen_stmt(s, 0) for s in node.body.statements]
                finally:
                    self._unbox_plan_stack.pop()
                body_lines.append("return Nilai();")
            else:
                ret_e = self.gen_expr(node.body)
                if checked_ret:
                    ret_e = self._wrap_type_check(ret_e, checked_ret)
                body_lines = [f"return {ret_e};"]
        finally:
            self._pop_scope()
            self.in_function = saved_in_fn
            self.loop_depth = saved_loop
            self._current_fn_utype = saved_ut

        if node.body_is_block and checked_ret:
            inner = " ".join(body_lines)
            all_lines = " ".join(bind_lines) + (
                f" Nilai _lr = ([&]() -> Nilai {{ {inner} }}()); "
                f"return {self._wrap_type_check('_lr', checked_ret)};")
        else:
            all_lines = " ".join(bind_lines + body_lines)
        return (f"Nilai(std::function<Nilai(const std::vector<Nilai>&)>("
                f"[=](const std::vector<Nilai>& {args_v}) -> Nilai {{ "
                f"KedalamanRekursiGuard _kg; {all_lines} }}))")

    # ------------------------------------------------- ekspresi unboxed
    def _gen_coerced_u(self, node, target_u):
        u_expr, ut = self.gen_expr_u(node)
        if ut == target_u:
            return u_expr
        if target_u == "f64" and ut == "i64":
            return f"static_cast<double>({u_expr})"
        return f"{_UNBOX_FN[target_u]}({self.gen_expr(node)})"

    def gen_bool_cond(self, node):
        u_expr, ut = self.gen_expr_u(node)
        if ut == "bool":
            return u_expr
        if ut == "i64":
            return f"(({u_expr}) != 0LL)"
        if ut == "f64":
            return f"(({u_expr}) != 0.0)"
        return f"kebenaran({self.gen_expr(node)})"

    def gen_expr_u(self, node):
        """Bangun ekspresi C++ primitif unboxed (expr, utype) bila aman; else (None, None)."""
        if not self.enable_unbox or node is None:
            return (None, None)
        if isinstance(node, ast.Literal):
            v = node.value
            if isinstance(v, bool):
                return ("true" if v else "false", "bool")
            if isinstance(v, int):
                if v == -9223372036854775808:
                    return ("(-9223372036854775807LL - 1LL)", "i64")
                if -9223372036854775807 <= v <= 9223372036854775807:
                    return (f"{v}LL", "i64")
                if 9223372036854775807 < v <= 18446744073709551615:
                    raise UnsupportedFeature(
                        "Literal bulat unsigned > INT64_MAX memerlukan interpreter atau profil inti",
                        node)
                return (None, None)
            if isinstance(v, float):
                text = repr(v)
                if text in ("inf", "-inf", "nan"):
                    return (None, None)
                if "." not in text and "e" not in text and "E" not in text:
                    text += ".0"
                return (text, "f64")
            return (None, None)
        if isinstance(node, ast.Var):
            u = self.lookup_utype(node.name)
            if u:
                return (self.lookup(node.name)[0], u)
            return (None, None)
        if isinstance(node, ast.Unary):
            if node.op == "-" and isinstance(node.operand, ast.Literal) \
                    and type(node.operand.value) is int \
                    and node.operand.value == 9223372036854775808:
                return ("(-9223372036854775807LL - 1LL)", "i64")
            u_op, ut = self.gen_expr_u(node.operand)
            if node.op == "!":
                if ut == "bool":
                    return (f"(!({u_op}))", "bool")
                return (f"(!kebenaran({self.gen_expr(node.operand)}))", "bool")
            if node.op == "~" and ut == "i64":
                return (f"static_cast<long long>(~static_cast<uint64_t>({u_op}))", "i64")
            if node.op == "-" and ut == "i64":
                return (f"static_cast<long long>(0ULL - static_cast<uint64_t>({u_op}))", "i64")
            if node.op == "-" and ut == "f64":
                return (f"(-({u_op}))", "f64")
            if node.op == "+" and ut in ("i64", "f64"):
                return (f"(+({u_op}))", ut)
            return (None, None)
        if isinstance(node, ast.Binary):
            op = node.op
            if op in ("&&", "||"):
                lc = self.gen_bool_cond(node.left)
                rc = self.gen_bool_cond(node.right)
                return (f"(({lc}) {op} ({rc}))", "bool")
            lu_e, lu = self.gen_expr_u(node.left)
            ru_e, ru = self.gen_expr_u(node.right)
            if lu in ("i64", "f64") and ru in ("i64", "f64"):
                if op in ("+", "-", "*"):
                    if lu == "i64" and ru == "i64":
                        return (f"(({lu_e}) {op} ({ru_e}))", "i64")
                    le = f"static_cast<double>({lu_e})" if lu == "i64" else lu_e
                    re = f"static_cast<double>({ru_e})" if ru == "i64" else ru_e
                    return (f"(({le}) {op} ({re}))", "f64")
                if op == "%" and lu == "i64" and ru == "i64":
                    return (f"ns_mod_i64(({lu_e}), ({ru_e}))", "i64")
                if op in ("&", "|", "^") and lu == "i64" and ru == "i64":
                    return (f"static_cast<long long>(static_cast<uint64_t>({lu_e}) {op} static_cast<uint64_t>({ru_e}))", "i64")
                if op == "<<" and lu == "i64" and ru == "i64":
                    return (f"ns_shl_i64(({lu_e}), ({ru_e}))", "i64")
                if op == ">>" and lu == "i64" and ru == "i64":
                    return (f"ns_shr_i64(({lu_e}), ({ru_e}))", "i64")
                if op == "+%" and lu == "i64" and ru == "i64":
                    return (f"ns_wrap_add_i64(({lu_e}), ({ru_e}))", "i64")
                if op == "-%" and lu == "i64" and ru == "i64":
                    return (f"ns_wrap_sub_i64(({lu_e}), ({ru_e}))", "i64")
                if op == "*%" and lu == "i64" and ru == "i64":
                    return (f"ns_wrap_mul_i64(({lu_e}), ({ru_e}))", "i64")
                if op == "/":
                    le = f"static_cast<double>({lu_e})" if lu == "i64" else lu_e
                    re = f"static_cast<double>({ru_e})" if ru == "i64" else ru_e
                    return (f"ns_div_f64(({le}), ({re}))", "f64")
                if op in ("<", "<=", ">", ">=", "==", "!="):
                    if lu == ru:
                        return (f"(({lu_e}) {op} ({ru_e}))", "bool")
                    return (
                        f"(static_cast<long double>({lu_e}) {op} "
                        f"static_cast<long double>({ru_e}))", "bool")
            if op in ("==", "!=") and lu == "bool" and ru == "bool":
                return (f"(({lu_e}) {op} ({ru_e}))", "bool")
            return (None, None)
        if isinstance(node, ast.Ternary):
            te, tu = self.gen_expr_u(node.then_expr)
            ee, eu = self.gen_expr_u(node.else_expr)
            if tu and tu == eu:
                cond = self.gen_bool_cond(node.condition)
                return (f"(({cond}) ? ({te}) : ({ee}))", tu)
            return (None, None)
        if isinstance(node, ast.Call):
            if isinstance(node.callee, ast.Var) \
                    and self.lookup(node.callee.name) is None \
                    and node.callee.name in self._unboxed_fns:
                u_name, ret_u, param_us = self._unboxed_fns[node.callee.name]
                if len(node.args) == len(param_us):
                    coerced = [
                        self._gen_coerced_u(a, pu)
                        for a, pu in zip(node.args, param_us)
                    ]
                    return (f"{u_name}({', '.join(coerced)})", ret_u)
            return (None, None)
        if isinstance(node, ast.AssignExpr) and isinstance(node.target, ast.Var):
            u = self.lookup_utype(node.target.name)
            if u:
                found = self.lookup(node.target.name)
                if found[1]:
                    raise UnsupportedFeature(
                        f"penugasan ke konstanta '{node.target.name}'", node)
                cpp = found[0]
                op = node.op
                if op == "=":
                    rhs = self._gen_coerced_u(node.value, u)
                    return (f"({cpp} = {rhs})", u)
                if u == "i64":
                    rhs = self._gen_coerced_u(node.value, "i64")
                    if op in ("+=", "-=", "*="):
                        return (f"({cpp} {op} {rhs})", "i64")
                    if op == "%=":
                        return (f"({cpp} = ns_mod_i64({cpp}, {rhs}))", "i64")
                    if op in ("&=", "|=", "^="):
                        return (f"({cpp} = static_cast<long long>(static_cast<uint64_t>({cpp}) {op[0]} static_cast<uint64_t>({rhs})))", "i64")
                    if op == "<<=":
                        return (f"({cpp} = ns_shl_i64({cpp}, {rhs}))", "i64")
                    if op == ">>=":
                        return (f"({cpp} = ns_shr_i64({cpp}, {rhs}))", "i64")
                if u == "f64":
                    rhs = self._gen_coerced_u(node.value, "f64")
                    if op in ("+=", "-=", "*="):
                        return (f"({cpp} {op} {rhs})", "f64")
                    if op == "/=":
                        return (f"({cpp} = ns_div_f64({cpp}, {rhs}))", "f64")
            return (None, None)
        if isinstance(node, ast.UpdateExpr) and isinstance(node.target, ast.Var):
            u = self.lookup_utype(node.target.name)
            if u in ("i64", "f64"):
                found = self.lookup(node.target.name)
                if found[1]:
                    raise UnsupportedFeature(
                        f"update konstanta '{node.target.name}'", node)
                cpp = found[0]
                if node.prefix:
                    return (f"({node.op}{cpp})", u)
                return (f"({cpp}{node.op})", u)
            return (None, None)
        return (None, None)

    # ------------------------------------------------- cocokkan (match)
    def _has_ctrl_jump_in_match(self, node, loop_depth=0):
        if node is None or isinstance(node, ast.Lambda):
            return False
        if isinstance(node, ast.ReturnStmt):
            return True
        if isinstance(node, (ast.BreakStmt, ast.ContinueStmt)):
            return loop_depth == 0
        if isinstance(node, (ast.WhileStmt, ast.RepeatStmt,
                             ast.ForInStmt, ast.ForStmt)):
            for fname in node.__dataclass_fields__:
                if fname in ("line", "col"):
                    continue
                val = getattr(node, fname)
                next_d = loop_depth + 1 if fname == "body" else loop_depth
                if self._has_ctrl_jump_in_match(val, next_d):
                    return True
            return False
        if isinstance(node, (list, tuple)):
            return any(self._has_ctrl_jump_in_match(x, loop_depth) for x in node)
        if hasattr(node, "__dataclass_fields__"):
            for fname in node.__dataclass_fields__:
                if fname not in ("line", "col"):
                    if self._has_ctrl_jump_in_match(
                            getattr(node, fname), loop_depth):
                        return True
        return False

    def _match_arm_pattern_cond(self, arm, subj_cpp):
        if arm.is_default:
            return "true"
        checks = []
        for pat in arm.patterns:
            if pat.kind in ("wildcard", "bind"):
                return "true"
            if pat.kind == "literal":
                checks.append(
                    f"samaNilai({subj_cpp}, {self.gen_expr(pat.value)})")
            elif pat.kind == "range":
                checks.append(
                    f"dalamRentang({subj_cpp}, "
                    f"{self.gen_expr(pat.value[0])}, "
                    f"{self.gen_expr(pat.value[1])})")
        return "(" + " || ".join(checks) + ")" if checks else "false"

    def _gen_match_stmt(self, node, indent):
        pad = "    " * indent
        subj = self.fresh("mSubj")
        done = self.fresh("mDone")
        lines = [
            f"{pad}{{",
            f"{pad}    Nilai {subj} = {self.gen_expr(node.subject)};",
            f"{pad}    bool {done} = false;",
        ]
        for arm in node.arms:
            self._push_scope()
            try:
                binds = [
                    pat.value for pat in arm.patterns
                    if pat.kind == "bind" and pat.value
                ]
                bind_decls = []
                for bname in dict.fromkeys(binds):
                    bcpp = self.declare(bname, False)
                    bind_decls.append(f"Nilai {bcpp} = {subj};")
                pat_cond = self._match_arm_pattern_cond(arm, subj)
                if arm.guard is not None:
                    guard_cond = self.gen_bool_cond(arm.guard)
                    cond = guard_cond if pat_cond == "true" \
                        else f"(({pat_cond}) && ({guard_cond}))"
                else:
                    cond = pat_cond
                if not arm.body_is_block:
                    body_inner = f"{self.gen_expr(arm.body)};"
                else:
                    plan = self._analyze_stmts_unboxed(
                        arm.body.statements, self._current_env_utypes(),
                        forbidden=set(binds))
                    self._unbox_plan_stack.append(plan)
                    try:
                        body_inner = "\n".join(
                            self.gen_stmt(st, 0) for st in arm.body.statements)
                    finally:
                        self._unbox_plan_stack.pop()
            finally:
                self._pop_scope()
            lines.append(f"{pad}    if (!{done}) {{")
            for bd in bind_decls:
                lines.append(f"{pad}        {bd}")
            lines.append(f"{pad}        if ({cond}) {{")
            lines.append(f"{pad}            {done} = true;")
            if body_inner.strip():
                lines.append(self._indent(body_inner, indent + 3))
            lines.append(f"{pad}        }}")
            lines.append(f"{pad}    }}")
        lines.append(f"{pad}}}")
        return "\n".join(lines)

    def _gen_match_expr(self, node):
        for arm in node.arms:
            if self._has_ctrl_jump_in_match(arm.body):
                raise UnsupportedFeature(
                    "kembalikan/berhenti/lanjut di dalam ekspresi cocokkan "
                    "(mode interpreter)", node)
        subj = self.fresh("mSubj")
        saved_ut = self._current_fn_utype
        self._current_fn_utype = None
        parts = [f"Nilai {subj} = {self.gen_expr(node.subject)};"]
        try:
            for arm in node.arms:
                self._push_scope()
                try:
                    binds = [
                        pat.value for pat in arm.patterns
                        if pat.kind == "bind" and pat.value
                    ]
                    bind_decls = []
                    for bname in dict.fromkeys(binds):
                        bcpp = self.declare(bname, False)
                        bind_decls.append(f"Nilai {bcpp} = {subj};")
                    pat_cond = self._match_arm_pattern_cond(arm, subj)
                    if arm.guard is not None:
                        guard_cond = self.gen_bool_cond(arm.guard)
                        cond = guard_cond if pat_cond == "true" \
                            else f"(({pat_cond}) && ({guard_cond}))"
                    else:
                        cond = pat_cond
                    if not arm.body_is_block:
                        arm_body = f"return {self.gen_expr(arm.body)};"
                    else:
                        stmts = arm.body.statements
                        plan = self._analyze_stmts_unboxed(
                            stmts, self._current_env_utypes(),
                            forbidden=set(binds))
                        self._unbox_plan_stack.append(plan)
                        try:
                            if stmts and isinstance(stmts[-1], ast.ExprStmt):
                                pre = [self.gen_stmt(st, 0) for st in stmts[:-1]]
                                pre.append(f"return {self.gen_expr(stmts[-1].expr)};")
                                arm_body = " ".join(pre)
                            else:
                                pre = [self.gen_stmt(st, 0) for st in stmts]
                                pre.append("return Nilai();")
                                arm_body = " ".join(pre)
                        finally:
                            self._unbox_plan_stack.pop()
                finally:
                    self._pop_scope()
                decls_str = " ".join(bind_decls)
                parts.append(
                    f"{{ {decls_str} if ({cond}) {{ {arm_body} }} }}")
        finally:
            self._current_fn_utype = saved_ut
        parts.append("return Nilai();")
        return f"([&]() -> Nilai {{ {' '.join(parts)} }}())"

    # ---------------------------------------------------------- ekspresi
    def gen_expr(self, node):
        if isinstance(node, ast.Literal):
            return self._literal(node.value, node)
        if isinstance(node, ast.Var):
            found = self.lookup(node.name)
            if found:
                if self.lookup_utype(node.name):
                    return f"Nilai({found[0]})"
                return found[0]
            if node.name in self.functions:
                return self._gen_fn_value(node.name)
            if node.name in BUILTIN_MAP:
                helper = BUILTIN_MAP[node.name]
                return (f"Nilai(std::function<Nilai(const std::vector<Nilai>&)>"
                        f"({helper}))")
            if self.is_module_name(node.name):
                raise UnsupportedFeature(
                    f"modul '{node.name}' (mode interpreter)", node)
            raise UnsupportedFeature(
                f"variabel '{node.name}' tidak terdaftar", node)
        if isinstance(node, ast.MatchExpr):
            return self._gen_match_expr(node)
        if isinstance(node, ast.ListLiteral):
            if any(isinstance(e, ast.Spread) for e in node.elements):
                tmp = self.fresh("sp")
                parts = [f"std::vector<Nilai> {tmp};"]
                for e in node.elements:
                    if isinstance(e, ast.Spread):
                        sv = self.fresh("sv")
                        parts.append(
                            f"Nilai {sv} = {self.gen_expr(e.expr)}; "
                            f"if (!{sv}.isList()) gagal(\"Spread '...' pada list membutuhkan list\"); "
                            f"{tmp}.insert({tmp}.end(), {sv}.asList().begin(), {sv}.asList().end());"
                        )
                    else:
                        parts.append(f"{tmp}.push_back({self.gen_expr(e)});")
                parts.append(f"return Nilai::daftar(std::move({tmp}));")
                return f"([&]() -> Nilai {{ {' '.join(parts)} }}())"
            items = ", ".join(self.gen_expr(e) for e in node.elements)
            return f"Nilai::daftar(std::vector<Nilai>{{{items}}})"
        if isinstance(node, ast.MapLiteral):
            if any(key_node is None or isinstance(value_node, ast.Spread)
                   for key_node, value_node in node.pairs):
                tmp = self.fresh("mp")
                parts = [f"std::map<std::string, Nilai> {tmp};"]
                for key_node, value_node in node.pairs:
                    if key_node is None or isinstance(value_node, ast.Spread):
                        expr = value_node.expr if isinstance(value_node, ast.Spread) else value_node
                        mv = self.fresh("mv")
                        parts.append(
                            f"Nilai {mv} = {self.gen_expr(expr)}; "
                            f"if (!{mv}.isMap()) gagal(\"Spread pada map membutuhkan map\"); "
                            f"for (const auto& _kv : {mv}.asMap()) {tmp}[_kv.first] = _kv.second;"
                        )
                    else:
                        parts.append(
                            f"{tmp}[kunciTeks({self.gen_expr(key_node)})] = {self.gen_expr(value_node)};"
                        )
                parts.append(f"return Nilai::peta(std::move({tmp}));")
                return f"([&]() -> Nilai {{ {' '.join(parts)} }}())"
            pairs = []
            for key_node, value_node in node.pairs:
                pairs.append(
                    f"{{kunciTeks({self.gen_expr(key_node)}), "
                    f"{self.gen_expr(value_node)}}}")
            inner = ", ".join(pairs)
            return ("Nilai::peta(std::map<std::string, Nilai>"
                    f"{{{inner}}})")
        if isinstance(node, ast.Ternary):
            u_e, ut = self.gen_expr_u(node)
            if ut is not None:
                return f"Nilai({u_e})"
            return (
                f"(({self.gen_bool_cond(node.condition)}) "
                f"? ({self.gen_expr(node.then_expr)}) "
                f": ({self.gen_expr(node.else_expr)}))"
            )
        if isinstance(node, ast.ClientBlock):
            raise UnsupportedFeature("blok klien v4 (mode interpreter)", node)
        if isinstance(node, ast.Binary):
            u_e, ut = self.gen_expr_u(node)
            if ut is not None:
                return f"Nilai({u_e})"
            return self._gen_binary(node)
        if isinstance(node, ast.Unary):
            if node.op == "-" and isinstance(node.operand, ast.Literal) \
                    and type(node.operand.value) is int \
                    and node.operand.value == 9223372036854775808:
                return "Nilai((-9223372036854775807LL - 1LL))"
            u_e, ut = self.gen_expr_u(node)
            if ut is not None:
                return f"Nilai({u_e})"
            operand = self.gen_expr(node.operand)
            if node.op == "!":
                return f"Nilai(!kebenaran({operand}))"
            if node.op == "~":
                return f"bitNot({operand})"
            if node.op == "-":
                return f"negasi({operand})"
            if node.op == "+":
                return f"positif({operand})"
            raise UnsupportedFeature(f"unary '{node.op}'", node)
        if isinstance(node, ast.AssignExpr):
            u_e, ut = self.gen_expr_u(node)
            if ut is not None:
                return f"Nilai({u_e})"
            return self._gen_assign(node)
        if isinstance(node, ast.UpdateExpr):
            u_e, ut = self.gen_expr_u(node)
            if ut is not None:
                return f"Nilai({u_e})"
            return self._gen_update(node)
        if isinstance(node, ast.Call):
            u_e, ut = self.gen_expr_u(node)
            if ut is not None:
                return f"Nilai({u_e})"
            return self._gen_call(node)
        if isinstance(node, ast.Index):
            if isinstance(node.obj, ast.Var) \
                    and self.is_module_name(node.obj.name):
                raise UnsupportedFeature(
                    f"modul '{node.obj.name}' (mode interpreter)", node)
            return (f"ambilIndeks({self.gen_expr(node.obj)}, "
                    f"{self.gen_expr(node.index)})")
        if isinstance(node, ast.Dot):
            if isinstance(node.obj, ast.Var) \
                    and node.obj.name in ("induk", "super"):
                if not self._current_class_parent_id:
                    raise UnsupportedFeature(
                        f"'induk.{node.name}' di luar subkelas", node)
                return (f"Nilai(std::function<Nilai(const std::vector<Nilai>&)>("
                        f"[=](const std::vector<Nilai>& _sa) -> Nilai {{ "
                        f"return panggilMetodeKelasId({self._current_class_ini_cpp}, "
                        f"{_cpp_string(self._current_class_parent_id)}, "
                        f"{_cpp_string(node.name)}, _sa); }}))")
            if isinstance(node.obj, ast.Var) \
                    and self.is_module_name(node.obj.name):
                raise UnsupportedFeature(
                    f"modul '{node.obj.name}' (mode interpreter)", node)
            return (f"ambilAnggota({self.gen_expr(node.obj)}, "
                    f"{_cpp_string(node.name)})")
        if isinstance(node, ast.AwaitExpr):
            return f"tungguNilai({self.gen_expr(node.operand)})"
        if isinstance(node, ast.BackgroundExpr):
            return self._gen_background(node)
        if isinstance(node, ast.Lambda):
            return self._gen_lambda(node)
        raise UnsupportedFeature(
            f"ekspresi {type(node).__name__}", node)

    def _literal(self, value, node=None):
        if value is None:
            return "Nilai()"
        if value is True:
            return "Nilai(true)"
        if value is False:
            return "Nilai(false)"
        if isinstance(value, int):
            if value == -9223372036854775808:
                return "Nilai((-9223372036854775807LL - 1LL))"
            if -9223372036854775807 <= value <= 9223372036854775807:
                return f"Nilai({value}LL)"
            if 9223372036854775807 < value <= 18446744073709551615:
                raise UnsupportedFeature(
                    "Literal bulat unsigned > INT64_MAX memerlukan interpreter atau profil inti",
                    node)
            raise UnsupportedFeature(f"literal bulat di luar 64-bit: {value}", node)
        if isinstance(value, float):
            text = repr(value)
            if text in ("inf", "-inf", "nan"):
                text = "1e400" if "inf" in text else "0.0"
            if "." not in text and "e" not in text and "E" not in text:
                text += ".0"
            return f"Nilai({text})"
        if isinstance(value, str):
            return f"Nilai(string({_cpp_string(value)}))"
        raise UnsupportedFeature(f"literal {value!r}")

    def _gen_binary(self, node):
        left = self.gen_expr(node.left)
        right = self.gen_expr(node.right)
        op = node.op
        if op == "??":
            temp = self.fresh("nilai")
            return (f"([&]() -> Nilai {{ Nilai {temp} = {left}; "
                    f"return {temp}.isNull() ? ({right}) : {temp}; }}())")
        if op == "&&":
            return f"Nilai(kebenaran({left}) && kebenaran({right}))"
        if op == "||":
            return f"Nilai(kebenaran({left}) || kebenaran({right}))"
        if op == "==":
            return f"Nilai(samaNilai({left}, {right}))"
        if op == "!=":
            return f"Nilai(!samaNilai({left}, {right}))"
        if op == "<":
            return f"Nilai(ltNilai({left}, {right}))"
        if op == "<=":
            return f"Nilai(leNilai({left}, {right}))"
        if op == ">":
            return f"Nilai(gtNilai({left}, {right}))"
        if op == ">=":
            return f"Nilai(geNilai({left}, {right}))"
        if op == "in":
            return f"Nilai(mengandung({right}, {left}))"
        helpers = {"+": "tambah", "-": "kurang", "*": "kali",
                   "/": "bagi", "%": "modulo", "**": "pangkat",
                   "&": "bitDan", "|": "bitAtau", "^": "bitXor",
                   "<<": "bitGeserKiri", ">>": "bitGeserKanan",
                   "+%": "bungkusTambah", "-%": "bungkusKurang",
                   "*%": "bungkusKali"}
        if op in helpers:
            return f"{helpers[op]}({left}, {right})"
        raise UnsupportedFeature(f"operator '{op}'", node)

    def _gen_assign(self, node):
        op = node.op
        value = self.gen_expr(node.value)
        helpers = {"+=": "tambah", "-=": "kurang", "*=": "kali",
                   "/=": "bagi", "%=": "modulo",
                   "&=": "bitDan", "|=": "bitAtau", "^=": "bitXor",
                   "<<=": "bitGeserKiri", ">>=": "bitGeserKanan"}

        target = node.target
        if isinstance(target, ast.Var):
            found = self.lookup(target.name)
            if not found:
                raise UnsupportedFeature(
                    f"variabel '{target.name}' tidak terdaftar", node)
            cpp, is_const = found
            if is_const:
                raise UnsupportedFeature(
                    f"penugasan ke konstanta '{target.name}'", node)
            decl_t = self.lookup_decl_type(target.name)
            rhs = value if op == "=" else f"{helpers[op]}({cpp}, {value})"
            if decl_t:
                rhs = self._wrap_type_check(rhs, decl_t)
            return f"({cpp} = {rhs})"
        if isinstance(target, ast.Index):
            obj = self.gen_expr(target.obj)
            idx = self.gen_expr(target.index)
            if op == "=":
                return f"tetapkanIndeks({obj}, {idx}, {value})"
            t_obj = self.fresh("o")
            t_idx = self.fresh("k")
            return (f"([&]() -> Nilai {{ "
                    f"Nilai {t_obj} = {obj}; Nilai {t_idx} = {idx}; "
                    f"return tetapkanIndeks({t_obj}, {t_idx}, "
                    f"{helpers[op]}(ambilIndeks({t_obj}, {t_idx}), "
                    f"{value})); }}())")
        if isinstance(target, ast.Dot):
            if isinstance(target.obj, ast.Var) \
                    and self.is_module_name(target.obj.name):
                raise UnsupportedFeature(
                    f"modul '{target.obj.name}' (mode interpreter)", node)
            obj = self.gen_expr(target.obj)
            key = _cpp_string(target.name)
            if op == "=":
                return f"tetapkanAnggota({obj}, {key}, {value})"
            t_obj = self.fresh("o")
            return (f"([&]() -> Nilai {{ "
                    f"Nilai {t_obj} = {obj}; "
                    f"return tetapkanAnggota({t_obj}, {key}, "
                    f"{helpers[op]}(ambilAnggota({t_obj}, {key}), "
                    f"{value})); }}())")
        raise UnsupportedFeature("target penugasan", node)

    def _gen_update(self, node):
        delta = "1LL" if node.op == "++" else "-1LL"
        target = node.target
        if isinstance(target, ast.Var):
            found = self.lookup(target.name)
            if not found:
                raise UnsupportedFeature(
                    f"variabel '{target.name}' tidak terdaftar", node)
            cpp, is_const = found
            if is_const:
                raise UnsupportedFeature(
                    f"update konstanta '{target.name}'", node)
            assignment = f"{cpp} = incDecAngka({cpp}, {delta})"
            if node.prefix:
                return f"({assignment})"
            tmp = self.fresh("lama")
            return (f"([&]() {{ Nilai {tmp} = {cpp}; {assignment}; "
                    f"return {tmp}; }}())")
        if isinstance(target, ast.Index):
            obj = self.gen_expr(target.obj)
            idx = self.gen_expr(target.index)
            t_obj = self.fresh("o")
            t_idx = self.fresh("k")
            t_old = self.fresh("lama")
            t_new = self.fresh("baru")
            ret = t_new if node.prefix else t_old
            return (f"([&]() -> Nilai {{ "
                    f"Nilai {t_obj} = {obj}; Nilai {t_idx} = {idx}; "
                    f"Nilai {t_old} = ambilIndeks({t_obj}, {t_idx}); "
                    f"Nilai {t_new} = incDecAngka({t_old}, {delta}); "
                    f"tetapkanIndeks({t_obj}, {t_idx}, {t_new}); "
                    f"return {ret}; }}())")
        if isinstance(target, ast.Dot):
            if isinstance(target.obj, ast.Var) \
                    and self.is_module_name(target.obj.name):
                raise UnsupportedFeature(
                    f"modul '{target.obj.name}' (mode interpreter)", node)
            obj = self.gen_expr(target.obj)
            key = _cpp_string(target.name)
            t_obj = self.fresh("o")
            t_old = self.fresh("lama")
            t_new = self.fresh("baru")
            ret = t_new if node.prefix else t_old
            return (f"([&]() -> Nilai {{ "
                    f"Nilai {t_obj} = {obj}; "
                    f"Nilai {t_old} = ambilAnggota({t_obj}, {key}); "
                    f"Nilai {t_new} = incDecAngka({t_old}, {delta}); "
                    f"tetapkanAnggota({t_obj}, {key}, {t_new}); "
                    f"return {ret}; }}())")
        raise UnsupportedFeature("target ++/--", node)

    def _gen_call(self, node):
        if (isinstance(node.callee, ast.Var) and node.callee.name in ("adalah", "isinstance")
                and not self.lookup(node.callee.name) and node.callee.name not in self.functions
                and len(node.args) == 2 and isinstance(node.args[1], ast.Var)
                and node.args[1].name in self._unit_traits and not self.lookup(node.args[1].name)):
            return f"memenuhiSifat({self.gen_expr(node.args[0])}, {_cpp_string(node.args[1].name)})"
        if (isinstance(node.callee, ast.Dot) and isinstance(node.callee.obj, ast.Var)
                and node.callee.obj.name in ("Akal", "AI")
                and self.is_module_name(node.callee.obj.name)
                and not self.lookup(node.callee.obj.name)):
            raise UnsupportedFeature(
                f"{node.callee.obj.name}.{node.callee.name} memerlukan interpreter aplikasi", node)
        args = ", ".join(self.gen_expr(a) for a in node.args)
        vec = f"std::vector<Nilai>{{{args}}}"
        callee = node.callee
        if isinstance(callee, ast.Var):
            found = self.lookup(callee.name)
            if found:
                return f"panggilNilai({found[0]}, {vec})"
            if callee.name in self.functions:
                fn = self.fn_map[callee.name]
                required = self._required_prefix(fn)
                total = len(fn.params)
                if not (required <= len(node.args) <= total):
                    return (f"([&]() -> Nilai {{ "
                            f"cekArity({_cpp_string(callee.name)}, "
                            f"{len(node.args)}, {required}, {total}); "
                            f"return Nilai(); }}())")
                return f"{self.functions[callee.name]}({args})"
            if callee.name in BUILTIN_MAP:
                helper = BUILTIN_MAP[callee.name]
                if helper == "ns_tabrakan2":
                    if len(node.args) != 2:
                        return (f"([&]() -> Nilai {{ "
                                f"cekArity(\"cekTabrakan\", "
                                f"{len(node.args)}, 2, 2); "
                                f"return Nilai(); }}())")
                    return f"Nilai(ns_tabrakan({args}))"
                return f"{helper}({vec})"
            raise UnsupportedFeature(
                f"fungsi '{callee.name}' tidak dikenal", node)
        if isinstance(callee, ast.Dot):
            if isinstance(callee.obj, ast.Var) \
                    and callee.obj.name in ("induk", "super"):
                if not self._current_class_parent_id:
                    raise UnsupportedFeature(
                        f"'induk.{callee.name}' di luar subkelas", node)
                return (f"panggilMetodeKelasId({self._current_class_ini_cpp}, "
                        f"{_cpp_string(self._current_class_parent_id)}, "
                        f"{_cpp_string(callee.name)}, {vec})")
            if isinstance(callee.obj, ast.Var) \
                    and self.is_module_name(callee.obj.name):
                if callee.obj.name == "Lumbung" and callee.name in (
                        "simpan", "baca", "ada", "hapus", "jumlah", "transaksi", "awalan"):
                    self._pakai_lumbung = True
                    return f'ns_lumbung("{callee.name}", {vec})'
                native_helper = NATIVE_MODULE_CALLS.get(
                    (callee.obj.name, callee.name))
                if native_helper:
                    return f"{native_helper}({vec})"
                raise UnsupportedFeature(
                    f"modul '{callee.obj.name}.{callee.name}' (mode interpreter)", node)
            obj = self.gen_expr(callee.obj)
            return (f"panggilMethod({obj}, "
                    f"{_cpp_string(callee.name)}, {vec})")
        callee_expr = self.gen_expr(callee)
        return f"panggilNilai({callee_expr}, {vec})"


def transpile_program(program, source_path=None, enable_unbox=True):
    """Hasilkan sumber C++23 (arena + paralel + unboxed primitif) dari AST program."""
    return Transpiler(
        program, source_path=source_path, enable_unbox=enable_unbox
    ).generate()
