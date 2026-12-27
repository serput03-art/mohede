// =====================================================================
// mohede_main.cpp — CLI Mandiri C++23 Mohede v3.4.0 (`bin/mohede.exe`)
// Dipanggil langsung atau lewat perintah terminal `jalan.kode`.
// Nol ketergantungan Python untuk seluruh fitur inti & Gaya Kertas;
// auto-fallback statis pra-eksekusi ke `mohede.py` khusus fitur
// web/DB/game/GUI/AI (dapat dimatikan dengan `--tanpa-python`).
// =====================================================================

#include <algorithm>
#include <cctype>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <optional>
#include <sstream>
#include <string>
#include <unordered_set>
#include <utility>
#include <vector>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <winsock2.h>
#include <windows.h>
#include <io.h>
#include <shellapi.h>
#else
#include <unistd.h>
#endif

#include "mohede_ast.hpp"
#include "mohede_lexer.hpp"
#include "mohede_parser.hpp"
#include "mohede_vm.hpp"
#include "mohede_checker.hpp"
#include "mohede_fmt.hpp"
#include "mohede_build.hpp"
#include "mohede_inti.hpp"
#include "mohede_kernel.hpp"
#ifdef __APPLE__
#include <mach-o/dyld.h>
#endif

namespace {

using namespace mohede;
namespace fs = std::filesystem;

constexpr const char* MOHEDE_VERSION = "3.4.0";

bool has_profil_inti(const std::vector<std::string>& args) {
    for (size_t i = 1; i < args.size(); ++i) {
        if (args[i] == "--profil=inti" || args[i] == "--dump-ir" ||
            args[i] == "--laporan-stack") {
            return true;
        }
        if (args[i] == "--profil" && i + 1 < args.size() && args[i + 1] == "inti") {
            return true;
        }
    }
    return false;
}

std::pair<uint64_t, uint64_t> dir_stats_bytes_files(const fs::path& root) {
    std::error_code ec;
    uint64_t totalBytes = 0;
    uint64_t fileCount = 0;
    if (fs::is_regular_file(root, ec)) {
        uint64_t sz = fs::file_size(root, ec);
        return {ec ? 0ULL : sz, 1ULL};
    }
    for (fs::recursive_directory_iterator it(root, fs::directory_options::skip_permission_denied, ec), end;
         it != end; it.increment(ec)) {
        if (ec) { ec.clear(); continue; }
        std::error_code fec;
        if (it->is_regular_file(fec)) {
            ++fileCount;
            uint64_t sz = it->file_size(fec);
            if (!fec) totalBytes += sz;
        }
    }
    return {totalBytes, fileCount};
}

int run_bersih() {
    std::error_code ec;
    fs::path root = fs::current_path(ec) / ".mohede_build";
    if (ec || !fs::exists(root, ec)) {
        std::cout << "Tidak ada cache .mohede_build/ yang perlu dibersihkan.\n";
        return 0;
    }
    auto [totalBytes, fileCount] = dir_stats_bytes_files(root);
    fs::remove_all(root, ec);
    if (fs::exists(root, ec)) {
        auto [remBytes, remCount] = dir_stats_bytes_files(root);
        uint64_t freedFiles = (fileCount >= remCount) ? (fileCount - remCount) : 0;
        double freedMb = (totalBytes >= remBytes)
            ? static_cast<double>(totalBytes - remBytes) / (1024.0 * 1024.0)
            : 0.0;
        std::cout << std::fixed << std::setprecision(2)
                  << "Sebagian .mohede_build/ dibersihkan: " << freedFiles
                  << " berkas dihapus (" << freedMb << " MB dibebaskan); "
                  << remCount << " berkas masih terkunci.\n";
        return 0;
    }
    double mb = static_cast<double>(totalBytes) / (1024.0 * 1024.0);
    std::cout << std::fixed << std::setprecision(2)
              << "Berhasil membersihkan .mohede_build/: " << fileCount
              << " berkas dihapus (" << mb << " MB dibebaskan).\n";
    return 0;
}

bool is_stdin_tty() {
#ifdef _WIN32
    return _isatty(_fileno(stdin)) != 0;
#else
    return isatty(fileno(stdin)) != 0;
#endif
}

#ifdef _WIN32
std::string wide_to_utf8(const wchar_t* ws) {
    if (!ws || !*ws) return "";
    int n = WideCharToMultiByte(CP_UTF8, 0, ws, -1, nullptr, 0, nullptr, nullptr);
    if (n <= 1) return "";
    std::string out(static_cast<size_t>(n), '\0');
    if (WideCharToMultiByte(CP_UTF8, 0, ws, -1, out.data(), n, nullptr, nullptr) != n)
        return "";
    out.pop_back();  // n mencakup terminator NUL
    return out;
}
#endif

std::vector<std::string> get_utf8_args(int argc, char** argv) {
    std::vector<std::string> out;
#ifdef _WIN32
    int wargc = 0;
    LPWSTR* wargv = CommandLineToArgvW(GetCommandLineW(), &wargc);
    if (wargv) {
        for (int i = 1; i < wargc; ++i) out.push_back(wide_to_utf8(wargv[i]));
        LocalFree(wargv);
        return out;
    }
#endif
    for (int i = 1; i < argc; ++i) out.emplace_back(argv[i]);
    return out;
}

fs::path get_exe_dir(const char* argv0) {
    std::error_code ec;
#ifdef _WIN32
    wchar_t buf[32768];
    DWORD len = GetModuleFileNameW(nullptr, buf, 32768);
    if (len > 0 && len < 32768) {
        return fs::path(std::wstring(buf, len)).parent_path();
    }
#elif defined(__APPLE__)
    uint32_t size = 0;
    _NSGetExecutablePath(nullptr, &size);
    std::vector<char> buf(size);
    if (_NSGetExecutablePath(buf.data(), &size) == 0)
        return fs::canonical(buf.data()).parent_path();
#else
    fs::path procExe = fs::weakly_canonical("/proc/self/exe", ec);
    if (!ec && !procExe.empty()) return procExe.parent_path();
#endif
    if (argv0 && *argv0) {
        fs::path p = fs::weakly_canonical(u8path_mohede(argv0), ec);
        if (!ec && p.has_parent_path()) return p.parent_path();
    }
    return fs::current_path();
}

std::optional<fs::path> locate_mohede_py(const fs::path& exeDir) {
    std::error_code ec;
    fs::path c1 = exeDir / "mohede.py";
    if (fs::is_regular_file(c1, ec)) return fs::weakly_canonical(c1, ec);
    fs::path c2 = exeDir.parent_path() / "mohede.py";
    if (fs::is_regular_file(c2, ec)) return fs::weakly_canonical(c2, ec);
    return std::nullopt;
}

bool env_no_python() {
    const char* v = std::getenv("MOHEDE_NO_PYTHON");
    if (!v || !*v) return false;
    std::string s(v);
    for (char& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    return s == "1" || s == "true" || s == "ya" || s == "yes" || s == "benar";
}

int exec_python_fallback(const fs::path& exeDir,
                         const std::vector<std::string>& pyArgs,
                         bool noPython,
                         const std::string& reason) {
    if (noPython) {
        std::cerr << "Error: fitur ini membutuhkan runtime penuh mohede.py ("
                  << reason << "), namun mode --tanpa-python sedang aktif.\n";
        return 1;
    }
    auto pyScript = locate_mohede_py(exeDir);
    if (!pyScript) {
        std::cerr << "Error: fitur ini membutuhkan mohede.py (" << reason
                  << "), namun mohede.py tidak ditemukan di sekitar bin/mohede.exe.\n";
        return 1;
    }
    std::vector<std::string> cmd;
#ifdef _WIN32
    cmd.push_back("python");
#else
    cmd.push_back("python3");
#endif
    cmd.push_back(path_to_u8(*pyScript));
    for (const auto& a : pyArgs) cmd.push_back(a);
    int rc = proc_detail::run_subprocess(cmd);
    if (rc < 0) {
        std::cerr << "Error: gagal menjalankan 'python' untuk fitur (" << reason
                  << "). Pastikan Python 3.10+ tersedia atau hindari modul khusus Python.\n";
        return 1;
    }
    return rc;
}

void print_help() {
    std::cout
        << "Mohede " << MOHEDE_VERSION << " (Native Standalone C++23 — Dual-Profile: aplikasi & inti)\n"
        << "Bahasa pemrograman Bahasa Indonesia alami — cepat, mandiri, & fondasi sistem operasi.\n\n"
        << "Penggunaan singkat:\n"
        << "  jalan.kode                      Jalankan proyek di folder ini (atau buka REPL)\n"
        << "  jalan.kode <file.mhd>           Jalankan berkas .mhd langsung tanpa Python\n"
        << "  jalan.kode run <file.mhd>       Jalankan berkas .mhd (alias: jalankan)\n"
        << "  jalan.kode periksa <file.mhd> [--ketat]\n"
        << "                                  Periksa sintaks / tipe ketat aplikasi (alias: check)\n"
        << "  jalan.kode check <file.mhd> --profil inti [--dump-ir] [--laporan-stack]\n"
        << "                                  Analisis statis sistem E001-E012 & Typed IR\n"
        << "  jalan.kode build <file.mhd> [-o out.exe]\n"
        << "  jalan.kode build <file.mhd> --format gim3d|apk [-o hasil] [--aset nama=jalur]\n"
        << "                                  Kompilasi aplikasi .mhd menjadi .exe mandiri\n"
        << "  jalan.kode build <file.mhd> --profil inti [--format objek|pustaka|biner|eksekusi|cpp]\n"
        << "                                  Kompilator bare-metal freestanding OS (0 libc/SSE/red-zone)\n"
        << "  jalan.kode rapikan <path> [--cek]\n"
        << "                                  Rapikan indentasi 4 spasi secara atomik (alias: fmt)\n"
        << "  jalan.kode bersih               Bersihkan cache build .mohede_build/ (alias: clean)\n"
        << "  jalan.kode repl                 Buka mode interaktif (REPL)\n"
        << "  jalan.kode mandiri [berkas.mhd] [--uji] [-o hasil.cjs]  Kompiler Mohede ke ES2022 (Node.js)\n"
        << "  jalan.kode bench [--sistem|--lintas]\n"
        << "                                  Benchmark cepat C++23 / sistem OS (--sistem) / lintas bahasa\n"
        << "  jalan.kode versi                Tampilkan versi Mohede (alias: version, --version)\n\n"
        << "Target demo eksperimental lama:\n"
        << "  jalan.kode kernel <file.mhd> -o sistem.img   [demo eksperimental] Kernel i386 (NASM)\n"
        << "  jalan.kode inti <file.mhd> -o demo.img       [demo eksperimental] Sektor boot BIOS x86\n\n"
        << "Opsi global:\n"
        << "  --tanpa-python                  Nonaktifkan auto-fallback ke mohede.py (100% mandiri)\n\n"
        << "Perintah proyek lengkap (diteruskan otomatis ke mohede.py bila tersedia):\n"
        << "  dev, uji, init, paket, tambah, lepas, rekam, putar, lsp, bindgen\n"
        << "  jalan.kode init asisten --template ai    Proyek Akal (Python 3.10+)\n";
}

int run_file(const fs::path& filePath, const fs::path& exeDir,
             bool noPython, const std::vector<std::string>& extraRunArgs = {}) {
    std::error_code ec;
    if (!fs::is_regular_file(filePath, ec)) {
        std::cerr << "Error: berkas tidak ditemukan: " << path_to_u8(filePath) << "\n";
        return 1;
    }
    std::string fname = path_to_u8(filePath);
    std::string src;
    try {
        src = read_text_file(filePath);
    } catch (const RuntimeError2& e) {
        std::cerr << "Error: " << e.message << "\n";
        return 1;
    }
    std::string normSrc;
    try {
        Lexer lx(src, fname);
        normSrc = lx.normalizedSource();
        auto toks = lx.tokenize();
        auto prog = Parser(std::move(toks), fname, normSrc).parse();

        // Pemindaian statis pra-eksekusi: 0 side-effect ganda sebelum fallback!
        scan_for_python_only_features(*prog, filePath);

        VM vm(*prog, fname);
        vm.run();
        return 0;
    } catch (const NeedsPythonFallback& fb) {
        std::vector<std::string> pyArgs = {"run"};
        for (const auto& a : extraRunArgs) pyArgs.push_back(a);
        pyArgs.push_back(fname);
        return exec_python_fallback(exeDir, pyArgs, noPython, fb.reason);
    } catch (const CompileError& e) {
        std::string sline = e.sourceLine.empty() ? line_at(normSrc, e.line) : e.sourceLine;
        std::cerr << format_error(fname, e.kind, e.line, e.col, e.what(), sline) << "\n";
        return 1;
    } catch (const RuntimeError2& e) {
        std::cerr << format_error(fname, "Error Runtime", e.line, e.col, e.message,
                                  line_at(normSrc, e.line)) << "\n";
        return 1;
    } catch (const std::exception& e) {
        std::cerr << "Error: " << e.what() << "\n";
        return 1;
    }
}

int run_check(const fs::path& filePath, bool strict, const fs::path& exeDir, bool noPython) {
    std::error_code ec;
    if (!fs::is_regular_file(filePath, ec)) {
        std::cerr << "Error: berkas tidak ditemukan: " << path_to_u8(filePath) << "\n";
        return 1;
    }
    std::string fname = path_to_u8(filePath);
    std::string src;
    try {
        src = read_text_file(filePath);
    } catch (const RuntimeError2& e) {
        std::cerr << "Error: " << e.message << "\n";
        return 1;
    }
    std::string normSrc;
    try {
        Lexer lx(src, fname);
        normSrc = lx.normalizedSource();
        auto toks = lx.tokenize();
        auto prog = Parser(std::move(toks), fname, normSrc).parse();
        if (strict) {
            scan_for_python_only_features(*prog, filePath);
            auto diags = check_program_strict(*prog, fname);
            if (!diags.empty()) {
                for (const auto& d : diags) {
                    std::cerr << format_error(fname, "Error Tipe", d.line, d.col, d.message,
                                              line_at(normSrc, d.line)) << "\n";
                }
                return 1;
            }
            std::cout << "OK (ketat): " << fname << "\n";
            return 0;
        }
        std::cout << "OK: " << fname << "\n";
        return 0;
    } catch (const NeedsPythonFallback& fb) {
        std::vector<std::string> pyArgs = {"check", fname};
        if (strict) pyArgs.push_back("--ketat");
        return exec_python_fallback(exeDir, pyArgs, noPython, fb.reason);
    } catch (const CompileError& e) {
        std::string sline = e.sourceLine.empty() ? line_at(normSrc, e.line) : e.sourceLine;
        std::cerr << format_error(fname, e.kind, e.line, e.col, e.what(), sline) << "\n";
        return 1;
    } catch (const RuntimeError2& e) {
        std::cerr << format_error(fname, "Error", e.line, e.col, e.message,
                                  line_at(normSrc, e.line)) << "\n";
        return 1;
    }
}

int run_fmt(const fs::path& target, bool cekOnly, const fs::path& exeDir, bool noPython) {
    try {
        return run_format_command(target, cekOnly);
    } catch (const NeedsPythonFallback& fb) {
        std::vector<std::string> pyArgs = {"fmt", path_to_u8(target)};
        if (cekOnly) pyArgs.push_back("--cek");
        return exec_python_fallback(exeDir, pyArgs, noPython, fb.reason);
    } catch (const CompileError& e) {
        std::cerr << format_error(path_to_u8(target), e.kind, e.line, e.col, e.what(), e.sourceLine) << "\n";
        return 1;
    } catch (const RuntimeError2& e) {
        std::cerr << "Error: " << e.message << "\n";
        return 1;
    }
}

int run_build(const fs::path& srcPath, const std::optional<fs::path>& outOpt,
              const fs::path& exeDir, bool noPython) {
    std::error_code ec;
    if (!fs::is_regular_file(srcPath, ec)) {
        std::cerr << "Error: berkas tidak ditemukan: " << path_to_u8(srcPath) << "\n";
        return 1;
    }
    fs::path outPath;
    if (outOpt) {
        outPath = *outOpt;
    } else {
        outPath = srcPath;
#ifdef _WIN32
        outPath.replace_extension(".exe");
#else
        outPath.replace_extension("");
#endif
    }
    try {
        build_standalone_exe(srcPath, outPath);
        std::cout << "Berhasil membangun binary mandiri: " << path_to_u8(outPath) << "\n";
        return 0;
    } catch (const NeedsPythonFallback& fb) {
        std::vector<std::string> pyArgs = {"build", path_to_u8(srcPath)};
        if (outOpt) {
            pyArgs.push_back("-o");
            pyArgs.push_back(path_to_u8(*outOpt));
        }
        return exec_python_fallback(exeDir, pyArgs, noPython, fb.reason);
    } catch (const CompileError& e) {
        std::cerr << format_error(path_to_u8(srcPath), e.kind, e.line, e.col, e.what(), e.sourceLine) << "\n";
        return 1;
    } catch (const RuntimeError2& e) {
        std::cerr << "Error Build: " << e.message << "\n";
        return 1;
    } catch (const std::exception& e) {
        std::cerr << "Error Build: " << e.what() << "\n";
        return 1;
    }
}

int run_repl() {
    bool interactive = is_stdin_tty();
    if (interactive) {
        std::cout << "Mohede " << MOHEDE_VERSION
                  << " — REPL Mandiri C++23 (ketik 'keluar' untuk berhenti)\n";
    }
    Program emptyProg;
    emptyProg.filename = "<repl>";
    VM vm(emptyProg, "<repl>");
    auto env = vm.globalEnv;

    std::string buf;
    std::string line;
    while (true) {
        if (interactive) {
            std::cout << (buf.empty() ? ">>> " : "... ") << std::flush;
        }
        if (!std::getline(std::cin, line)) {
            if (!buf.empty()) {
                // Evaluasi sisa buffer bila EOF datang setelah pernyataan lengkap
                try {
                    Lexer lx(buf, "<repl>");
                    auto prog = Parser(lx.tokenize(), "<repl>", lx.normalizedSource()).parse();
                    scan_for_python_only_features(*prog, fs::path());
                    bool hasVal = false;
                    Value outVal;
                    vm.evalReplProgram(*prog, env, hasVal, outVal);
                    if (hasVal && outVal.t != VT::Null) std::cout << vm.stringifyFlat(outVal) << "\n";
                } catch (const NeedsPythonFallback& fb) {
                    std::cerr << "Info: fitur '" << fb.reason
                              << "' membutuhkan runtime penuh mohede.py.\n";
                } catch (const std::exception& e) {
                    std::cerr << "Error: " << e.what() << "\n";
                }
            }
            break;
        }
        if (!line.empty() && line.back() == '\r') line.pop_back();
        std::string tr = trim_str(line);
        if (buf.empty() && (tr == "keluar" || tr == "exit" || tr == "quit" || tr == ":q" || tr == ":keluar")) {
            break;
        }
        if (buf.empty() && tr.empty()) continue;

        if (!buf.empty()) buf += '\n';
        buf += line;
        if (!braces_balanced(buf)) continue;

        try {
            Lexer lx(buf, "<repl>");
            auto normSrc = lx.normalizedSource();
            auto prog = Parser(lx.tokenize(), "<repl>", normSrc).parse();
            scan_for_python_only_features(*prog, fs::path());
            bool hasVal = false;
            Value outVal;
            vm.evalReplProgram(*prog, env, hasVal, outVal);
            if (hasVal && outVal.t != VT::Null) {
                std::cout << vm.stringifyFlat(outVal) << "\n";
            }
        } catch (const NeedsPythonFallback& fb) {
            std::cerr << "Info: fitur '" << fb.reason
                      << "' membutuhkan runtime penuh (python mohede.py repl).\n";
        } catch (const CompileError& e) {
            std::cerr << format_error("<repl>", e.kind, e.line, e.col, e.what(), e.sourceLine) << "\n";
        } catch (const RuntimeError2& e) {
            std::cerr << "Error Runtime: " << e.message << "\n";
        } catch (const std::exception& e) {
            std::cerr << "Error: " << e.what() << "\n";
        }
        buf.clear();
    }
    return 0;
}

int run_bench() {
    const std::string benchCode = R"(
buat total = 0
hitung i dari 1 sampai 200000
    total += i
selesai
tugas fib(n) {
    jika n < 2 { kembalikan n }
    kembalikan fib(n - 1) + fib(n - 2)
}
buat f22 = fib(22)
tulis "Total 1..200000:", total, "| fib(22):", f22
)";
    auto t0 = std::chrono::steady_clock::now();
    Lexer lx(benchCode, "<bench>");
    auto prog = Parser(lx.tokenize(), "<bench>", lx.normalizedSource()).parse();
    VM vm(*prog, "<bench>");
    vm.run();
    auto t1 = std::chrono::steady_clock::now();
    double ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
    std::cout << std::fixed << std::setprecision(2)
              << "Benchmark Mohede " << MOHEDE_VERSION << " Native VM C++23: " << ms << " ms\n";
    return 0;
}

int run_smart_default(const fs::path& exeDir, bool noPython) {
    std::error_code ec;
    fs::path cwd = fs::current_path();

    // 1. Cek mohede.toml [proyek] entry = "..."
    fs::path tomlPath = cwd / "mohede.toml";
    if (fs::is_regular_file(tomlPath, ec)) {
        if (auto entry = parse_toml_entry(tomlPath)) {
            fs::path target = cwd / u8path_mohede(*entry);
            if (!fs::is_regular_file(target, ec)) {
                std::cerr << "Error: berkas entry '" << *entry
                          << "' dari mohede.toml tidak ditemukan di " << path_to_u8(cwd) << "\n";
                return 1;
            }
            return run_file(target, exeDir, noPython);
        }
    }

    // 2. Cek utama.mhd -> main.mhd -> index.mhd
    for (const char* cand : {"utama.mhd", "main.mhd", "index.mhd"}) {
        fs::path p = cwd / cand;
        if (fs::is_regular_file(p, ec)) {
            return run_file(p, exeDir, noPython);
        }
    }

    // 3. Pindai file *.mhd di direktori saat ini (non-rekursif)
    std::vector<fs::path> mhdFiles;
    for (const auto& ent : fs::directory_iterator(cwd, ec)) {
        if (!ent.is_regular_file(ec)) continue;
        std::string ext = path_to_u8(ent.path().extension());
        for (char& c : ext) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
        if (ext == ".mhd") mhdFiles.push_back(ent.path());
    }
    std::sort(mhdFiles.begin(), mhdFiles.end());

    if (mhdFiles.size() == 1) {
        return run_file(mhdFiles[0], exeDir, noPython);
    }
    if (mhdFiles.size() > 1) {
        std::cout << "Ditemukan beberapa berkas .mhd di folder ini:\n";
        for (const auto& f : mhdFiles) {
            std::cout << "  - " << path_to_u8(f.filename()) << "\n";
        }
        std::cout << "Pilih berkas yang ingin dijalankan, contoh:\n"
                  << "  jalan.kode " << path_to_u8(mhdFiles[0].filename()) << "\n";
        return 1;
    }

    // 4. Folder kosong (0 berkas .mhd) -> buka REPL interaktif
    return run_repl();
}

} // namespace

int main(int argc, char** argv) {
#ifdef _WIN32
    SetConsoleOutputCP(CP_UTF8);
    SetConsoleCP(CP_UTF8);
#endif
    std::ios::sync_with_stdio(false);

    fs::path exeDir = get_exe_dir(argc > 0 ? argv[0] : nullptr);
    auto rawAll = get_utf8_args(argc, argv);

    bool noPython = env_no_python();
    std::vector<std::string> args;
    args.reserve(rawAll.size());
    for (const auto& a : rawAll) {
        if (a == "--tanpa-python" || a == "--no-python") {
            noPython = true;
        } else {
            args.push_back(a);
        }
    }

    // 0 argumen -> smart entry detection (mohede.toml -> utama/main/index -> single .mhd -> REPL)
    if (args.empty()) {
        return run_smart_default(exeDir, noPython);
    }

    const std::string& cmd = args[0];

    if (cmd == "versi" || cmd == "version" || cmd == "--version" || cmd == "-v") {
        std::cout << "Mohede " << MOHEDE_VERSION << " (Native Standalone C++23)\n";
        return 0;
    }
    if (cmd == "help" || cmd == "bantuan" || cmd == "--help" || cmd == "-h") {
        print_help();
        return 0;
    }
    if (cmd == "repl") {
        return run_repl();
    }
    if (cmd == "bersih" || cmd == "clean") {
        return run_bersih();
    }
    if (cmd == "mandiri") {
        const fs::path rel = fs::path("peralatan") / "mandiri.cjs";
        auto driver = exeDir / rel;
        if (!fs::is_regular_file(driver))
            driver = exeDir.parent_path() / rel;
        if (!fs::is_regular_file(driver))
            driver = exeDir.parent_path() / "share" / "mohede" / rel;
        if (!fs::is_regular_file(driver)) {
            std::cerr << "Perlu paket sumber lengkap dengan peralatan/mandiri.cjs.\n";
            return 1;
        }
        std::vector<std::string> panggil{"node", path_to_u8(driver)};
        panggil.insert(panggil.end(), args.begin() + 1, args.end());
        int rc = proc_detail::run_subprocess(panggil);
        if (rc < 0) std::cerr << "Perintah mandiri memerlukan Node.js.\n";
        return rc < 0 ? 1 : rc;
    }
    if (cmd == "bench") {
        if (std::find(args.begin(), args.end(), "--sistem") != args.end())
            return exec_python_fallback(exeDir, args, noPython, "benchmark sistem OS (--sistem)");
        if (std::find(args.begin(), args.end(), "--lintas") != args.end())
            return exec_python_fallback(exeDir, args, noPython, "benchmark lintas bahasa dengan Python");
        return run_bench();
    }
    if (cmd == "run" || cmd == "jalankan") {
        std::string file;
        std::vector<std::string> extra;
        for (size_t i = 1; i < args.size(); ++i) {
            if (!args[i].empty() && args[i][0] == '-') {
                extra.push_back(args[i]);
            } else if (file.empty()) {
                file = args[i];
            }
        }
        if (file.empty()) {
            std::cerr << "Error: sebutkan berkas .mhd yang ingin dijalankan.\n"
                      << "Contoh: jalan.kode halo.mhd\n";
            return 1;
        }
        // Jika pengguna eksplisit meminta --dump-ast atau --native (transpiler Python), teruskan
        for (const auto& fl : extra) {
            if (fl == "--dump-ast" || fl == "--native") {
                std::vector<std::string> pyArgs = {"run"};
                for (const auto& x : extra) pyArgs.push_back(x);
                pyArgs.push_back(file);
                return exec_python_fallback(exeDir, pyArgs, noPython, "flag " + fl);
            }
        }
        return run_file(u8path_mohede(file), exeDir, noPython, extra);
    }
    if (cmd == "check" || cmd == "periksa") {
        if (has_profil_inti(args)) {
            std::vector<std::string> pyArgs = args;
            pyArgs[0] = "check";
            return exec_python_fallback(exeDir, pyArgs, noPython, "pemeriksaan statis profil inti");
        }
        std::string file;
        bool strict = false;
        for (size_t i = 1; i < args.size(); ++i) {
            if (args[i] == "--ketat" || args[i] == "--strict") strict = true;
            else if (args[i] == "--profil" && i + 1 < args.size()) ++i;
            else if (!args[i].empty() && args[i][0] == '-') continue;
            else if (file.empty()) file = args[i];
        }
        if (file.empty()) {
            std::cerr << "Error: sebutkan berkas .mhd untuk diperiksa.\n"
                      << "Contoh: jalan.kode periksa utama.mhd --ketat\n";
            return 1;
        }
        return run_check(u8path_mohede(file), strict, exeDir, noPython);
    }
    if (cmd == "rapikan" || cmd == "fmt") {
        std::string target;
        bool cekOnly = false;
        for (size_t i = 1; i < args.size(); ++i) {
            if (args[i] == "--cek" || args[i] == "--check") cekOnly = true;
            else if (target.empty()) target = args[i];
        }
        if (target.empty()) target = ".";
        return run_fmt(u8path_mohede(target), cekOnly, exeDir, noPython);
    }
    if (cmd == "adegan" && (args.size()==5 || args.size()==1)) {
        try {
            if(args.size()==5) {
                std::cout << grafis::tampilkan(args[1], grafis::susun(std::stoll(args[2])), std::stod(args[3]), std::stoll(args[4])) << "\n";
            } else {
                std::string baris;
                std::getline(std::cin,baris);
                Value data=json_parse(baris);
                if(data.t!=VT::List || (data.list->size()!=3 && data.list->size()!=4))
                    throw std::runtime_error("argumen adegan tidak sesuai");
                auto hasil=data.list->size()==3 ? fitur::panggil<9,Value,RuntimeError2>(*data.list,0)
                                               : fitur::panggil<6,Value,RuntimeError2>(*data.list,0);
                std::cout<<json_stringify(hasil)<<"\n";
            }
            return 0;
        } catch (const std::exception& e) {
            std::cerr<<"Error Dunia3D: "<<e.what()<<"\n";
            return 1;
        }
    }
    if (cmd == "kernel") {
        if (args.size()!=4 || args[2]!="-o") {
            std::cerr<<"Gunakan mohede kernel sumber.mhd -o sistem.img\n";
            return 1;
        }
        return kernel::bangun(u8path_mohede(args[1]),u8path_mohede(args[3]));
    }
    if (cmd == "inti") {
        if (args.size() != 4 || args[2] != "-o") {
            std::cerr << "Gunakan mohede inti sumber.mhd -o demo.img\n";
            return 1;
        }
        return buat_inti(u8path_mohede(args[1]), u8path_mohede(args[3]));
    }
    if (cmd == "build") {
        for (size_t i = 1; i < args.size(); ++i) {
            if (args[i] == "--format=gim3d" || args[i] == "--format=apk" ||
                (args[i] == "--format" && i + 1 < args.size() &&
                 (args[i + 1] == "gim3d" || args[i + 1] == "apk"))) {
                return exec_python_fallback(exeDir, args, noPython, "pengemasan gim 3D offline");
            }
        }
        if (has_profil_inti(args)) {
            return exec_python_fallback(exeDir, args, noPython, "kompilator freestanding profil inti");
        }
        std::string file;
        std::optional<fs::path> outPath;
        for (size_t i = 1; i < args.size(); ++i) {
            if ((args[i] == "-o" || args[i] == "--output") && i + 1 < args.size()) {
                outPath = u8path_mohede(args[++i]);
            } else if (args[i] == "--profil" && i + 1 < args.size()) {
                ++i;
            } else if (file.empty() && !args[i].empty() && args[i][0] != '-') {
                file = args[i];
            }
        }
        if (file.empty()) {
            std::cerr << "Error: sebutkan berkas .mhd untuk dibangun.\n"
                      << "Contoh: jalan.kode build utama.mhd -o aplikasi.exe\n";
            return 1;
        }
        return run_build(u8path_mohede(file), outPath, exeDir, noPython);
    }

    // Subcommand khusus ekosistem Python (dev, uji, init, paket, tambah, lepas, rekam, putar, lsp)
    static const std::unordered_set<std::string> pyOnlySubcmds = {
        "dev", "uji", "init", "paket", "tambah", "lepas", "rekam", "putar", "lsp", "bindgen"
    };
    if (pyOnlySubcmds.count(cmd)) {
        return exec_python_fallback(exeDir, args, noPython, "perintah '" + cmd + "'");
    }

    // Argumen pertama adalah berkas .mhd / .ns -> langsung jalankan!
    if (!cmd.empty() && cmd[0] != '-') {
        return run_file(u8path_mohede(cmd), exeDir, noPython);
    }

    std::cerr << "Error: opsi atau perintah tidak dikenal: '" << cmd
              << "'. Jalankan 'jalan.kode bantuan' untuk panduan.\n";
    return 1;
}
