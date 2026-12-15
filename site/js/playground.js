// Interactive Mohede Playground Controller (full /playground IDE & homepage quick widget)

import { runMohede, encodeShareCode, decodeShareCode } from './mohede-engine.js';

export const PLAYGROUND_PRESETS = [
  {
    id: 'halo',
    title: '01 · Halo & Interpolasi Teks',
    tag: 'Dasar',
    code: `// Program pertama Mohede 3.0.0
buat nama: teks = "Nia"
tetap VERSI = "3.0.0"

tulis "Yaahowu, \${nama}! Selamat datang di Mohede \${VERSI}."

buat rak = 3
jika rak > 0 maka
    tulis "Buku tersedia di rak:", rak
selainnya
    tulis "Rak sedang kosong"
selesai`,
  },
  {
    id: 'gaya-kertas',
    title: '02 · Gaya Kertas Ramah Anak',
    tag: 'Gaya Kertas',
    code: `// Gaya Kertas: tanpa titik koma & tanpa kurung kurawal wajib
nama adalah "Budi"
umur itu 11
simpan bintang = 5

tulis "Halo, nama saya", nama
jika umur lebih besar atau sama dengan 10 maka
    tulis "Kategori: Pembelajar Tangguh"
selainnya
    tulis "Kategori: Pemula"
selesai

tambah bintang dengan 4
tulis "Total bintang:", bintang

hitung i dari 1 sampai 3
    tulis "  langkah ke-", i
selesai`,
  },
  {
    id: 'fungsi-rekursi',
    title: '03 · Tugas, Lambda & Rekursi',
    tag: 'Fungsi',
    code: `// Fungsi bernama, parameter bawaan, rekursi, dan lambda
tugas sapa(nama, salam = "Yaahowu") {
    kembalikan salam + ", " + nama + "!"
}

tugas faktorial(n) {
    jika n <= 1 { kembalikan 1 }
    kembalikan n * faktorial(n - 1)
}

buat duaKali = (x) => x * 2
buat tambah = tugas(a, b) => a + b

cetak(sapa("Sari"))
cetak(sapa("Andi", "Selamat berkarya"))
cetak("6! = " + faktorial(6))
cetak("duaKali(21) =", duaKali(21), "| tambah(8, 13) =", tambah(8, 13))`,
  },
  {
    id: 'daftar-peta',
    title: '04 · Daftar, Peta & Perulangan',
    tag: 'Koleksi',
    code: `// Daftar, indeks negatif, peta, dan perulangan untuk setiap
buat buah = ["apel", "mangga", "jeruk"]
buah.push("salak")

tulis "Jumlah buah:", panjang(buah), "| Terakhir:", buah[-1]
untuk setiap b dari buah {
    tulis "  -", b
}

buat anggota = { nama: "Sari", peran: "Kontributor", rilis: 3 }
anggota.rilis += 1
tulis "Anggota: \${anggota.nama} (\${anggota.peran}), target v\${anggota.rilis}"`,
  },
  {
    id: 'cocokkan',
    title: '05 · Pencocokan Pola (cocokkan)',
    tag: 'Pola',
    code: `// Pencocokan pola nilai tunggal dan rentang inklusif (a..b)
tugas predikat(skor) {
    kembalikan cocokkan skor {
        pola 100 => "Sempurna!"
        pola 85..99 => "Sangat Baik (A)"
        pola 70..84 => "Baik (B)"
        lainnya => "Perlu Latihan"
    }
}

buat daftarSkor = [100, 91, 76, 58]
untuk setiap s dari daftarSkor {
    tulis "Skor \${s} => \${predikat(s)}"
}`,
  },
  {
    id: 'coba-tangkap',
    title: '06 · Coba & Tangkap Galat',
    tag: 'Keamanan',
    code: `// Menangkap kesalahan pembagian dengan nol secara aman
buat cadangan = kosong ?? "nilai-bawaan"
tulis "Nilai cadangan:", cadangan

coba {
    buat hasil = 100 / 0
    tulis "Tidak akan tercetak:", hasil
} tangkap galat {
    tulis "Galat tertangkap aman: \${galat}"
}

tulis "Program tetap berjalan sampai selesai."`,
  },
  {
    id: 'profil-inti-abi',
    title: '07 · Profil Inti: Inspeksi Tata Letak ABI',
    tag: 'Profil Inti',
    code: `// Mohede v3.0.0 profil inti — Verifikasi ABI x86-64 waktu kompilasi
@padat
struktur KepalaMultiboot2 {
    sihir: u32,
    arsitektur: u32,
    panjang_kepala: u32,
    cek_jumlah: u32,
    tag_akhir_jenis: u16,
    tag_akhir_bendera: u16,
    tag_akhir_ukuran: u32,
}

struktur EntriHalaman {
    hadir: u64 : 1,
    tulis: u64 : 1,
    pengguna: u64 : 1,
    tulis_tembus: u64 : 1,
    tanpa_cache: u64 : 1,
    diakses: u64 : 1,
    kotor: u64 : 1,
    besar: u64 : 1,
    global: u64 : 1,
    tersedia: u64 : 3,
    alamat: u64 : 40,
    cadangan: u64 : 11,
    tanpa_eksekusi: u64 : 1,
}

@sejajar(4096)
struktur TabelHalaman {
    entri: [EntriHalaman; 512],
}

pastikan_kompilasi(ukuran(KepalaMultiboot2) == 24, "Header Multiboot2 tepat 24 byte")
pastikan_kompilasi(ukuran(EntriHalaman) == 8, "PTE 64-bit tepat 8 byte")
pastikan_kompilasi(ukuran(TabelHalaman) == 4096, "Tabel halaman tepat 1 halaman 4 KiB")
pastikan_kompilasi(sejajar(TabelHalaman) == 4096, "Tabel halaman sejajar 4096 byte")`,
  },
];

function updateGutter(textarea, gutter) {
  if (!gutter) return;
  const count = Math.max(1, textarea.value.split('\n').length);
  const nums = [];
  for (let i = 1; i <= count; i++) nums.push(i);
  gutter.textContent = nums.join('\n');
}

export function initPlayground(root) {
  if (!root) return;
  const textarea = root.querySelector('[data-pg-code]');
  const gutter = root.querySelector('[data-pg-gutter]');
  const outputEl = root.querySelector('[data-pg-output]');
  const statusEl = root.querySelector('[data-pg-status]');
  const timeEl = root.querySelector('[data-pg-time]');
  const presetSel = root.querySelector('[data-pg-preset]');
  const runBtn = root.querySelector('[data-pg-run]');
  const resetBtn = root.querySelector('[data-pg-reset]');
  const shareBtn = root.querySelector('[data-pg-share]');
  const clearBtn = root.querySelector('[data-pg-clear]');
  const openFullLink = root.querySelector('[data-pg-open-full]');
  if (!textarea || !outputEl) return;

  const isFull = root.getAttribute('data-playground') === 'full';
  let currentDefault = PLAYGROUND_PRESETS[0].code;

  if (presetSel) {
    presetSel.innerHTML = '';
    for (const p of PLAYGROUND_PRESETS) {
      const opt = document.createElement('option');
      opt.value = p.id;
      opt.textContent = p.title;
      presetSel.appendChild(opt);
    }
  }

  const syncFullLink = () => {
    if (openFullLink) {
      openFullLink.setAttribute('href', `/playground#kode=${encodeShareCode(textarea.value)}`);
    }
  };

  const execute = () => {
    const res = runMohede(textarea.value);
    if (timeEl) timeEl.textContent = `${res.durationMs} ms · ${res.mode === 'inti' ? 'profil inti' : 'profil aplikasi'}`;
    if (res.ok) {
      outputEl.classList.remove('is-error');
      outputEl.textContent = res.output.length ? res.output.join('\n') : '(tidak ada keluaran)';
      if (statusEl) {
        statusEl.classList.remove('is-error');
        statusEl.textContent = res.mode === 'inti' ? 'inspeksi ABI lolos' : 'selesai';
      }
    } else {
      outputEl.classList.add('is-error');
      const parts = [];
      if (res.output?.length) parts.push(res.output.join('\n'), '');
      if (res.error) {
        parts.push(`Galat (Baris ${res.error.line}, Kolom ${res.error.col}): ${res.error.message}`);
        if (res.error.snippet) parts.push('', res.error.snippet);
      }
      outputEl.textContent = parts.join('\n');
      if (statusEl) {
        statusEl.classList.add('is-error');
        statusEl.textContent = 'galat';
      }
    }
    syncFullLink();
  };

  // Load from URL hash (#kode=...) on full playground if present and valid
  if (isFull && typeof window !== 'undefined' && window.location.hash) {
    const decoded = decodeShareCode(window.location.hash);
    if (decoded !== null) {
      textarea.value = decoded;
      currentDefault = decoded;
    } else if (!textarea.value.trim()) {
      textarea.value = currentDefault;
    }
  } else if (!textarea.value.trim()) {
    textarea.value = currentDefault;
  } else {
    currentDefault = textarea.value;
  }

  updateGutter(textarea, gutter);
  syncFullLink();

  textarea.addEventListener('input', () => {
    updateGutter(textarea, gutter);
    syncFullLink();
  });

  textarea.addEventListener('scroll', () => {
    if (gutter) gutter.scrollTop = textarea.scrollTop;
  });

  textarea.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
      e.preventDefault();
      execute();
      return;
    }
    if (e.key === 'Tab') {
      e.preventDefault();
      const start = textarea.selectionStart;
      const end = textarea.selectionEnd;
      textarea.value = textarea.value.slice(0, start) + '    ' + textarea.value.slice(end);
      textarea.selectionStart = textarea.selectionEnd = start + 4;
      updateGutter(textarea, gutter);
    }
  });

  if (presetSel) {
    presetSel.addEventListener('change', () => {
      const found = PLAYGROUND_PRESETS.find((p) => p.id === presetSel.value);
      if (!found) return;
      textarea.value = found.code;
      currentDefault = found.code;
      updateGutter(textarea, gutter);
      execute();
    });
  }

  runBtn?.addEventListener('click', execute);

  resetBtn?.addEventListener('click', () => {
    textarea.value = currentDefault;
    updateGutter(textarea, gutter);
    outputEl.classList.remove('is-error');
    outputEl.textContent = 'Klik Jalankan (atau Ctrl+Enter) untuk melihat hasil.';
    if (statusEl) {
      statusEl.classList.remove('is-error');
      statusEl.textContent = 'siap';
    }
    if (timeEl) timeEl.textContent = '';
    syncFullLink();
  });

  clearBtn?.addEventListener('click', () => {
    outputEl.classList.remove('is-error');
    outputEl.textContent = '';
    if (statusEl) {
      statusEl.classList.remove('is-error');
      statusEl.textContent = 'dibersihkan';
    }
  });

  shareBtn?.addEventListener('click', async () => {
    const hash = `#kode=${encodeShareCode(textarea.value)}`;
    if (typeof window !== 'undefined') {
      window.history.replaceState(null, '', hash);
      const url = window.location.href;
      const orig = shareBtn.textContent;
      try {
        if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(url);
        shareBtn.textContent = 'Tautan tersalin ✓';
        setTimeout(() => { shareBtn.textContent = orig; }, 1800);
      } catch {
        shareBtn.textContent = 'Tautan diperbarui';
        setTimeout(() => { shareBtn.textContent = orig; }, 1800);
      }
    }
  });

  // Auto-run initial example on full playground so visitors see live output immediately
  if (isFull) execute();
}

if (typeof document !== 'undefined') {
  const boot = () => {
    document.querySelectorAll('[data-playground]').forEach((el) => initPlayground(el));
  };
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
}
