// Pentas3D untuk blok klien Mohede. Seluruh aset berada di berkas hasil build.
(() => {
  "use strict";
  const { Vector3, MathUtils } = THREE;
  const langkahTetap = 1 / 60;
  const sumbu = ["x", "y", "z"];

  function batas(nama, nilai, min, max = Infinity) {
    if (!Number.isFinite(nilai) || nilai < min || nilai > max) {
      throw new RangeError("Nilai " + nama + " di luar batas: " + nilai);
    }
    return nilai;
  }

  function objek(nama, ...argumen) {
    if (typeof nama !== "string" || !Object.hasOwn(THREE, nama) ||
        typeof THREE[nama] !== "function" || !THREE[nama].prototype) {
      throw new TypeError("Konstruktor Three.js tidak dikenal: " + nama);
    }
    return new THREE[nama](...argumen);
  }

  // Subset Wavefront OBJ lokal. Sisi cembung ditriangulasi sebagai kipas.
  // Referensi bahan eksternal diabaikan agar pemuatan tidak perlu jaringan.
  function bacaOBJ(teks) {
    const titik = [], posisi = [];
    const baris = teks.split(/\r?\n/);
    for (let i = 0; i < baris.length; i++) {
      const isi = baris[i].split("#", 1)[0].trim();
      if (!isi) continue;
      const [jenis, ...data] = isi.split(/\s+/);
      if (jenis === "v") {
        const xyz = data.slice(0, 3).map(Number);
        if (xyz.length !== 3 || !xyz.every(n => Number.isFinite(Math.fround(n)))) {
          throw new Error("Titik OBJ tidak valid di baris " + (i + 1));
        }
        titik.push(xyz);
      } else if (jenis === "f") {
        if (data.length < 3) throw new Error("Sisi OBJ kurang dari 3 titik di baris " + (i + 1));
        const sisi = data.map(referensi => {
          const n = Number(referensi.split("/", 1)[0]);
          const xyz = titik[n < 0 ? titik.length + n : n - 1];
          if (!Number.isInteger(n) || !xyz) throw new Error("Indeks OBJ tidak valid di baris " + (i + 1));
          return xyz;
        });
        for (let j = 2; j < sisi.length; j++) posisi.push(...sisi[0], ...sisi[j - 1], ...sisi[j]);
      }
    }
    if (!posisi.length) throw new Error("Model OBJ tidak memiliki sisi");
    const geometri = new THREE.BufferGeometry();
    geometri.setAttribute("position", new THREE.Float32BufferAttribute(posisi, 3));
    geometri.computeVertexNormals();
    return geometri;
  }

  // Penghalang sejajar sumbu. Ukuran mengikuti skala objek setiap langkah.
  function bentuk(adegan, obj, ukuran) {
    if (obj.parent !== adegan) throw new Error("Tempatkan benda fisika langsung di adegan");
    const g = obj.geometry;
    const skala = obj.scale;
    if (g?.type === "BoxGeometry") {
      if (obj.rotation.x || obj.rotation.y || obj.rotation.z) {
        throw new Error("Kotak fisika harus sejajar sumbu, tanpa rotasi");
      }
      ukuran.set(g.parameters.width, g.parameters.height, g.parameters.depth)
        .multiply(skala).multiplyScalar(0.5);
    } else if (g?.type === "SphereGeometry") {
      if (skala.x !== skala.y || skala.y !== skala.z) throw new Error("Skala bola harus seragam");
      ukuran.setScalar(g.parameters.radius * skala.x);
    } else {
      throw new Error("Fisika hanya mendukung bola dan kotak");
    }
    if (sumbu.some(k => !(ukuran[k] > 0 && Number.isFinite(ukuran[k])))) {
      throw new Error("Ukuran benda fisika harus positif dan berhingga");
    }
    return g.type === "SphereGeometry";
  }

  function penghalang(adegan, obj) {
    const ukuran = new Vector3();
    return { obj, ukuran, bola: bentuk(adegan, obj, ukuran) };
  }

  // Kembalikan kedalaman irisan. Normal selalu mengarah dari b ke a.
  function irisan(a, b, normal) {
    const u = a.ukuran, v = b.ukuran;
    const x = a.obj.position, y = b.obj.position;
    normal.subVectors(x, y);
    if (Math.abs(normal.x) > u.x + v.x || Math.abs(normal.y) > u.y + v.y ||
        Math.abs(normal.z) > u.z + v.z) return -1;

    if (a.bola && b.bola) {
      const jarak = normal.length();
      if (jarak > 0) normal.divideScalar(jarak);
      else normal.set(1, 0, 0);
      return u.x + v.x - jarak;
    }

    if (a.bola || b.bola) {
      const kotak = a.bola ? v : u;
      const radius = a.bola ? u.x : v.x;
      // Selisih dari titik terdekat di permukaan, termasuk di rusuk dan sudut.
      for (const k of sumbu) normal[k] -= MathUtils.clamp(normal[k], -kotak[k], kotak[k]);
      const jarak = normal.length();
      if (jarak > 0) {
        normal.divideScalar(jarak);
        return radius - jarak;
      }
      // Pusat bola di dalam kotak. Pilih arah keluar terpendek seperti dua kotak.
    }
    let arah = "x", jarak = Infinity;
    for (const k of sumbu) {
      const dalam = u[k] + v[k] - Math.abs(x[k] - y[k]);
      if (dalam < jarak) {
        arah = k;
        jarak = dalam;
      }
    }
    normal.set(0, 0, 0);
    normal[arah] = x[arah] < y[arah] ? -1 : 1;
    return jarak;
  }

  function selesaikan(a, b, normal, relatif) {
    const jumlah = a.invers + b.invers;
    if (!jumlah) return;
    const dalam = irisan(a, b, normal);
    if (dalam < 0) return;
    a.obj.position.addScaledVector(normal, dalam * a.invers / jumlah);
    b.obj.position.addScaledVector(normal, -dalam * b.invers / jumlah);
    relatif.subVectors(a.kecepatan, b.kecepatan);
    const laju = relatif.dot(normal);
    if (laju >= 0) return;
    // Redam pantulan kecil agar benda yang sudah mendarat tidak bergetar.
    const pantul = laju < -0.25 ? Math.min(a.pantul, b.pantul) : 0;
    const impuls = -(1 + pantul) * laju / jumlah;
    relatif.addScaledVector(normal, -laju);
    const gesek = Math.min(relatif.length() / jumlah, impuls * Math.sqrt(a.gesek * b.gesek));
    relatif.normalize().multiplyScalar(-gesek).addScaledVector(normal, impuls);
    a.kecepatan.addScaledVector(relatif, a.invers);
    b.kecepatan.addScaledVector(relatif, -b.invers);
  }

  function majukan(semua, dt, gravitasi, normal, relatif) {
    for (const a of semua) {
      if (a.invers) {
        a.kecepatan.addScaledVector(gravitasi, dt);
        a.obj.position.addScaledVector(a.kecepatan, dt);
      }
      a.kiri = a.obj.position.x - a.ukuran.x;
      a.kanan = a.obj.position.x + a.ukuran.x;
    }
    // Sapuan pada X. Jika tepi kiri berikutnya melewati benda, semua sisanya
    // juga terpisah. Tidak perlu menguji setiap pasangan dalam adegan renggang.
    semua.sort((a, b) => a.kiri - b.kiri);
    for (let i = 0; i < semua.length; i++) {
      const a = semua[i];
      for (let j = i + 1; j < semua.length && semua[j].kiri <= a.kanan; j++) {
        selesaikan(a, semua[j], normal, relatif);
      }
    }
  }

  function buka(opsi = {}) {
    const {
      kanvas = "panggung", langit = 0x98d7ff, sudut = 50, dekat = 0.05, jauh = 1000,
      dpr = 1.5, cahaya = true, bayangan = false, antialias = true, subLangkah = 1,
    } = opsi;
    const canvas = typeof kanvas === "string" ? document.getElementById(kanvas) : kanvas;
    if (!canvas) throw new Error("Kanvas 3D tidak ditemukan: " + kanvas);
    batas("dpr", dpr, 0.1);
    if (!Number.isInteger(subLangkah) || subLangkah < 1 || subLangkah > 16) {
      throw new RangeError("subLangkah harus bilangan bulat dari 1 sampai 16");
    }
    batas("sudut kamera", sudut, 0.1, 179.9);
    if (!(dekat > 0 && jauh > dekat && Number.isFinite(jauh))) {
      throw new Error("Rentang kamera harus 0 < dekat < jauh");
    }
    const adegan = new THREE.Scene();
    adegan.background = langit === null ? null : new THREE.Color(langit);
    const kamera = new THREE.PerspectiveCamera(sudut, 1, dekat, jauh);
    const perender = new THREE.WebGLRenderer({ canvas, antialias, alpha: langit === null });
    perender.outputColorSpace = THREE.SRGBColorSpace;
    perender.shadowMap.enabled = bayangan;
    perender.shadowMap.type = THREE.PCFSoftShadowMap;

    const cahayaLangit = cahaya ? new THREE.HemisphereLight(0xf1f8ff, 0xb7aaa0, 1.6) : null;
    const matahari = cahaya ? new THREE.DirectionalLight(0xfff3df, 2.15) : null;
    if (cahaya) {
      matahari.position.set(-8, 14, 6);
      matahari.castShadow = bayangan;
      adegan.add(cahayaLangit, matahari);
    }

    const tombolAktif = new Set();
    const daftar = new Map();
    const gravitasi = new Vector3(0, -9.81, 0);
    const normal = new Vector3(), relatif = new Vector3();
    const sinar = new THREE.Raycaster();
    const penunjuk = new THREE.Vector2();
    let putaran = null, tertutup = false;

    function sesuaikan() {
      const lebar = canvas.clientWidth || 1, tinggi = canvas.clientHeight || 1;
      kamera.aspect = lebar / tinggi;
      kamera.updateProjectionMatrix();
      perender.setPixelRatio(Math.min(window.devicePixelRatio || 1, dpr));
      perender.setSize(lebar, tinggi, false);
    }
    function pandang(x, y, z, tx, ty, tz) {
      kamera.position.set(x, y, z);
      kamera.lookAt(tx, ty, tz);
    }
    function tambah(obj) {
      if (tertutup) throw new Error("Pentas3D sudah ditutup");
      adegan.add(obj);
      return obj;
    }
    function bentukBaru(geometri, warna = 0xffffff) {
      const bahan = new THREE.MeshStandardMaterial({ color: warna, roughness: 0.72 });
      const obj = new THREE.Mesh(geometri, bahan);
      obj.castShadow = obj.receiveShadow = bayangan;
      return tambah(obj);
    }

    function badan(obj, opsiBadan = {}) {
      const { massa = 1, pantul = 0.35, gesek = 0.25, kecepatan = [0, 0, 0] } = opsiBadan;
      batas("massa", massa, 0);
      batas("pantul", pantul, 0, 1);
      batas("gesek", gesek, 0);
      if (!Array.isArray(kecepatan) || kecepatan.length !== 3 || !kecepatan.every(Number.isFinite)) {
        throw new Error("Kecepatan harus berupa [vx, vy, vz]");
      }
      const data = penghalang(adegan, obj);
      data.invers = massa === 0 ? 0 : 1 / massa;
      data.kecepatan = new Vector3().fromArray(kecepatan);
      data.pantul = pantul;
      data.gesek = gesek;
      daftar.set(obj, data);
      return data;
    }
    function fisika(dt = langkahTetap) {
      batas("detik", dt, 0);
      if (daftar.size === 0 || !dt) return;
      const semua = Array.from(daftar.values());
      for (const a of semua) a.bola = bentuk(adegan, a.obj, a.ukuran);
      for (let i = 0; i < subLangkah; i++) majukan(semua, dt / subLangkah, gravitasi, normal, relatif);
    }

    function bidik(x, y) {
      const { left, top, width, height } = canvas.getBoundingClientRect();
      if (!width || !height || x < left || x > left + width || y < top || y > top + height) return null;
      penunjuk.set((x - left) / width * 2 - 1, 1 - (y - top) / height * 2);
      kamera.updateMatrixWorld();
      adegan.updateMatrixWorld();
      sinar.setFromCamera(penunjuk, kamera);
      for (const kena of sinar.intersectObjects(adegan.children, true)) {
        let obj = kena.object;
        while (obj && obj.visible) obj = obj.parent;
        if (!obj) return kena;
      }
      return null;
    }

    function gambar() {
      if (!tertutup) perender.render(adegan, kamera);
    }
    function henti() {
      if (putaran) cancelAnimationFrame(putaran.id);
      putaran = null;
    }
    function mulai(langkah = () => {}, sebelumGambar = () => {}) {
      if (tertutup) throw new Error("Pentas3D sudah ditutup");
      henti();
      const aktif = {};
      putaran = aktif;
      let lalu = null, sisa = 0;
      function perbarui(ms) {
        if (putaran !== aktif) return;
        // Maksimal enam langkah susulan saat bingkai lambat atau tab kembali aktif.
        const delta = MathUtils.clamp((ms - (lalu ?? ms)) / 1000, 0, 6 * langkahTetap);
        lalu = ms;
        sisa += delta;
        while (sisa + 1e-10 >= langkahTetap) {
          langkah(langkahTetap);
          if (putaran !== aktif) return;
          fisika(langkahTetap);
          sisa = Math.max(0, sisa - langkahTetap);
        }
        sebelumGambar(sisa / langkahTetap, delta);
        if (putaran !== aktif) return;
        gambar();
        aktif.id = requestAnimationFrame(perbarui);
      }
      aktif.id = requestAnimationFrame(perbarui);
    }

    function hapus(obj, bersihkan = true) {
      const sumber = new Set();
      obj.traverse(item => {
        daftar.delete(item);
        if (!bersihkan) return;
        if (item.geometry) sumber.add(item.geometry);
        if (item.material) {
          for (const bahan of [item.material].flat()) sumber.add(bahan);
        }
        if (item.isLight || item.isInstancedMesh) sumber.add(item);
      });
      obj.removeFromParent();
      for (const bagian of sumber) bagian.dispose?.();
    }
    function tutup() {
      if (tertutup) return;
      tertutup = true;
      henti();
      for (const [nama, aksi] of Object.entries(pendengar)) window.removeEventListener(nama, aksi);
      pemantau?.disconnect();
      tombolAktif.clear();
      daftar.clear();
      hapus(adegan);
      adegan.clear();
      perender.dispose();
    }

    const pendengar = {
      keydown: ev => tombolAktif.add(ev.code),
      keyup: ev => tombolAktif.delete(ev.code),
      blur: () => tombolAktif.clear(),
      resize: sesuaikan,
    };
    for (const [nama, aksi] of Object.entries(pendengar)) window.addEventListener(nama, aksi);
    const pemantau = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(sesuaikan);
    pemantau?.observe(canvas);
    sesuaikan();
    pandang(0, 3, 8, 0, 0, 0);

    return {
      adegan, kamera, perender, cahayaLangit, matahari, gravitasi,
      pandang, badan, fisika, bidik, gambar, mulai, henti, hapus, tutup,
      kelompok: () => tambah(new THREE.Group()),
      kotak: (l, t, p, warna) => bentukBaru(new THREE.BoxGeometry(l, t, p), warna),
      bola: (r, warna) => bentukBaru(new THREE.SphereGeometry(r, 24, 16), warna),
      tabung: (r, t, warna) => bentukBaru(new THREE.CylinderGeometry(r, r, t, 24), warna),
      model: (teks, warna) => bentukBaru(bacaOBJ(teks), warna),
      posisi(obj, x, y, z) { obj.position.set(x, y, z); return obj; },
      putar(obj, x, y, z) { obj.rotation.set(x, y, z); return obj; },
      tombol: kode => tombolAktif.has(kode),
      lepasBadan: obj => daftar.delete(obj),
      sentuh: (a, b) => irisan(penghalang(adegan, a), penghalang(adegan, b), normal) >= 0,
    };
  }

  globalThis.Pentas3D = Object.freeze({ buka, objek });
})();
