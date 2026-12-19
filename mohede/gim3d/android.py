"""Kemas satu halaman gim Mohede menjadi APK uji luring dengan SDK lokal."""

import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile
from xml.sax.saxutils import escape
from zipfile import ZipFile


_SUMBER = Path(__file__).with_name("android")
_MIN_API = 24
_SANDI = "MOHEDE_SANDI_UJI"


def _sdk():
    lokasi = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    if lokasi:
        sdk = Path(lokasi).expanduser()
    elif os.name == "nt":
        sdk = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "Android/Sdk"
    elif (Path.home() / "Library/Android/sdk").is_dir():
        sdk = Path.home() / "Library/Android/sdk"
    else:
        sdk = Path.home() / "Android/Sdk"

    def terbaru(folder, awalan, wajib):
        kandidat = {}
        for path in (sdk / folder).glob(awalan + "*"):
            angka = path.name.removeprefix(awalan)
            if re.fullmatch(r"\d+(?:\.\d+)*", angka) and all((path / s).is_file() for s in wajib):
                kandidat[tuple(map(int, angka.split(".")))] = path
        if not kandidat:
            raise RuntimeError(f"Android SDK tidak lengkap di {sdk}. "
                               f"Pasang {folder} dan periksa ANDROID_HOME.")
        return kandidat[max(kandidat)]

    exe = ".exe" if os.name == "nt" else ""
    alat = terbaru("build-tools", "", ["aapt2" + exe, "zipalign" + exe,
                                        "lib/d8.jar", "lib/apksigner.jar"])
    platform = terbaru("platforms", "android-", ["android.jar"])
    if _api(platform) < 30:
        raise RuntimeError("Pasang Android SDK Platform API 30 atau lebih baru.")
    return alat, platform


def _api(platform):
    return int(platform.name.removeprefix("android-").split(".")[0])


def _jdk(nama):
    if os.environ.get("JAVA_HOME"):
        path = shutil.which(nama, path=str(Path(os.environ["JAVA_HOME"]) / "bin"))
        if path:
            return path
    path = shutil.which(nama)
    if not path:
        raise RuntimeError(f"{nama} tidak ditemukan. Pasang JDK dan periksa JAVA_HOME atau PATH.")
    return path


def _perintah(*arg, sandi=None):
    env = None if sandi is None else {**os.environ, _SANDI: sandi}
    hasil = subprocess.run(arg, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    if hasil.returncode:
        pesan = hasil.stdout.strip()
        if sandi:
            pesan = pesan.replace(sandi, "***")
        raise RuntimeError(f"{Path(arg[0]).name} gagal mengemas APK ({hasil.returncode}).\n{pesan}")
    return hasil.stdout


def _kunci():
    """Buat pasangan kunci uji sekali per pengguna, di luar folder proyek."""
    induk = Path.home() / ".mohede"
    induk.mkdir(mode=0o700, parents=True, exist_ok=True)
    tujuan = induk / "kunci-android"
    if not tujuan.exists():
        with tempfile.TemporaryDirectory(dir=induk) as nama:
            baru = Path(nama) / "kunci"
            baru.mkdir(mode=0o700)
            sandi = secrets.token_urlsafe(32)
            (baru / "sandi").write_text(sandi, encoding="ascii")
            _perintah(_jdk("keytool"), "-genkeypair", "-alias", "mohede", "-keyalg", "RSA",
                      "-keysize", "2048", "-validity", "10000", "-dname", "CN=Mohede Debug",
                      "-storetype", "PKCS12", "-keystore", baru / "uji.p12",
                      "-storepass:env", _SANDI, "-noprompt", sandi=sandi)
            try:
                baru.rename(tujuan)
            except OSError:
                if not tujuan.is_dir():  # Build lain mungkin telah membuat pasangan lebih dulu.
                    raise
    return tujuan / "uji.p12", (tujuan / "sandi").read_text(encoding="ascii").strip()


def _bangun(kerja, html, judul, identitas, alat, platform):
    android_jar = platform / "android.jar"
    manifest = (_SUMBER / "AndroidManifest.xml").read_text(encoding="utf-8").format(
        identitas=identitas, minimal=_MIN_API, target=_api(platform))
    (kerja / "AndroidManifest.xml").write_text(manifest, encoding="utf-8")
    (kerja / "assets").mkdir()
    (kerja / "assets/index.html").write_bytes(html.encode("utf-8"))
    shutil.copytree(_SUMBER / "res", kerja / "res")
    (kerja / "res/values").mkdir()
    label = escape(judul.replace("\\", "\\\\").replace('"', '\\"'))
    (kerja / "res/values/judul.xml").write_text(
        f'<resources><string name="judul" formatted="false">"{label}"</string></resources>',
        encoding="utf-8")

    _perintah(alat / "aapt2", "compile", "--dir", kerja / "res", "-o", kerja / "res.zip")
    mentah = kerja / "mentah.apk"
    _perintah(alat / "aapt2", "link", "-I", android_jar, "--manifest", kerja / "AndroidManifest.xml",
              "-A", kerja / "assets", "-o", mentah, kerja / "res.zip")
    kelas = kerja / "kelas"
    kelas.mkdir()
    _perintah(_jdk("javac"), "--release", "8", "-encoding", "UTF-8", "-classpath", android_jar,
              "-d", kelas, _SUMBER / "Layar.java")
    java = _jdk("java")
    _perintah(java, "-Xmx384m", "-cp", alat / "lib/d8.jar", "com.android.tools.r8.D8",
              "--min-api", str(_MIN_API), "--lib", android_jar, "--output", kerja,
              *sorted(kelas.rglob("*.class")))
    with ZipFile(mentah, "a") as arsip:
        arsip.write(kerja / "classes.dex", "classes.dex")
    rapi = kerja / "rapi.apk"
    _perintah(alat / "zipalign", "4", mentah, rapi)

    kunci, sandi = _kunci()
    apk = kerja / "hasil.apk"
    penanda = (java, "-jar", alat / "lib/apksigner.jar")
    _perintah(*penanda, "sign", "--ks", kunci, "--ks-pass", "env:" + _SANDI,
              "--v4-signing-enabled", "false", "--out", apk, rapi, sandi=sandi)
    _perintah(*penanda, "verify", apk)
    return apk


def kemas_apk(html: str, tujuan: Path, judul: str, identitas: str) -> None:
    """Terbitkan APK hanya jika kompilasi dan verifikasi tanda tangan berhasil."""
    if not isinstance(identitas, str) or not re.fullmatch(
            r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+", identitas):
        raise RuntimeError("Gunakan identitas paket Android seperti id.mohede.contoh.")
    if not isinstance(judul, str) or not judul.strip() or not judul.isprintable():
        raise RuntimeError("Isi judul aplikasi Android dengan teks satu baris.")
    if not isinstance(html, str) or not html.strip():
        raise RuntimeError("HTML gim tidak boleh kosong.")
    try:
        alat, platform = _sdk()
        tujuan = Path(tujuan).absolute()
        tujuan.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="mhd-", dir=tujuan.parent) as nama:
            apk = _bangun(Path(nama), html, judul, identitas, alat, platform)
            apk.replace(tujuan)
    except (OSError, ValueError) as galat:
        raise RuntimeError(f"Gagal mengemas APK. {galat}") from galat
