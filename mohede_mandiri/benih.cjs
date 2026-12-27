// Mohede 3.4.0 | ES2022
"use strict";
// Batas mesin ES2022. QuickJS memakai std/os, Node memakai modul bawaan.
const qjs = typeof std !== "undefined" && typeof os !== "undefined";
const fs = qjs ? null : require("node:fs");
const sesi = typeof $mohede === "undefined" ? null : $mohede;
function bacaTeks(p) {
    const isi = qjs ? std.loadFile(p) : fs.readFileSync(p, "utf8");
    if (isi == null) throw Error("Berkas tidak dapat dibaca: " + p);
    return isi.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
}
function lokasi(p) {
    if (qjs) {
        const [nama,galat] = os.realpath(p);
        if (!galat) return nama.replaceAll("\\","/");
        const i = p.lastIndexOf("/");
        const [dir,err] = os.realpath(i < 0 ? "." : p.slice(0,i) || "/");
        if (err) throw Error("Direktori tidak ditemukan: " + p);
        return dir + "/" + p.slice(i+1);
    }
    const path = require("node:path");
    return (fs.existsSync(p) ? fs.realpathSync(p) :
        path.join(fs.realpathSync(path.dirname(p)),path.basename(p))).replaceAll("\\","/");
}
function terbit(p,isi) {
    const tmp = p + "." + (qjs ? os.getpid?.() ?? Date.now() : process.pid) + "." + Math.random().toString(36).slice(2) + ".tmp";
    let ada = false;
    try {
        if (qjs) {
            const fd = os.open(tmp,os.O_CREAT | os.O_WRONLY | os.O_EXCL | (os.O_BINARY ?? 0),0o644);
            if (fd < 0) throw Error("Gagal membuat berkas sementara: " + p);
            ada = true;
            const f = std.fdopen(fd,"w");
            if (!f) { os.close(fd); throw Error("Berkas tidak dapat dibuka: " + p); }
            try { f.puts(isi); f.flush(); if (f.error()) throw Error("Gagal menulis " + p); }
            finally { f.close(); }
            if (os.rename(tmp,p) !== 0) {
                if (os.platform !== "win32" || !m_osAda(p))
                    throw Error("Tidak dapat menerbitkan " + p);
                // QuickJS di Windows tidak mengganti berkas tujuan yang ada.
                const [st] = os.stat(p), cadangan = tmp + ".lama";
                if (!st || (st.mode & os.S_IFMT) !== os.S_IFREG || os.rename(p,cadangan) !== 0)
                    throw Error("Berkas tujuan tidak dapat diganti: " + p);
                if (os.rename(tmp,p) !== 0) {
                    if (os.rename(cadangan,p) !== 0) throw Error("Pulihkan salinan asli dari " + cadangan);
                    throw Error("Tidak dapat menerbitkan " + p);
                }
                if (os.remove(cadangan) !== 0) throw Error("Salinan lama tertinggal di " + cadangan);
            }
        } else {
            const fd = fs.openSync(tmp,"wx");
            ada = true;
            try { fs.writeFileSync(fd,isi); } finally { fs.closeSync(fd); }
            fs.renameSync(tmp,p);
        }
        ada = false;
    } finally {
        if (ada) { if (qjs) os.remove(tmp); else fs.unlinkSync(tmp); }
    }
}
function muat(kode) { return new Function("require","$mohede",kode); }
const m_Sistem = {
    argumen: () => sesi ? [] : (qjs ? scriptArgs.slice(1) : process.argv.slice(2)),
    program: () => lokasi(qjs ? scriptArgs[0] : process.argv[1]),
    lokasi, terbit, indukFolder: p => m_osInduk(p),
    periksa: kode => { muat(kode); },
    mulai: kode => muat(kode)(qjs ? undefined : require, {}),
    proses: (kode, masukan) => {
        const anak = {masukan, keluar: []};
        muat(kode)(qjs ? undefined : require, anak);
        return anak.keluar.join("\n");
    }
};
function periksa(ok, pesan) { if (!ok) throw Error(pesan); return true; }
function benar(x) {
    if (Array.isArray(x)) return x.length !== 0;
    if (x?.[tipeKelas]) return true;
    if (x && typeof x === "object") return Object.keys(x).length !== 0;
    return !!x;
}
const m_gabungAsli = (xs,p) => xs.join(p), m_kutipAsli = JSON.stringify;
const m_punyaAsli = Object.hasOwn, m_bidangAsli = (x,k) => x[k], m_sisaAsli = (a,b) => a % b;
const m_teksAsli = x => x?.[tipeKelas] ? "<" + x[tipeKelas].nama + ">" : String(x);
function bentuk(x, rinci = false) {
    if (typeof x === "string") return rinci ? JSON.stringify(x) : x;
    return m_bentukNilai(x, rinci);
}
function tambah(a,b) {
    if (typeof a === "string" || typeof b === "string") return bentuk(a) + bentuk(b);
    if (Array.isArray(a) && Array.isArray(b)) return a.concat(b);
    periksa(typeof a === "number" && typeof b === "number", "Penjumlahan membutuhkan angka.");
    return a + b;
}
function perkalian(a,b) {
    if (typeof a === "string" && Number.isInteger(b)) return a.repeat(Math.max(b,0));
    if (typeof b === "string" && Number.isInteger(a)) return b.repeat(Math.max(a,0));
    return a*b;
}
function bagi(a,b,pos) { periksa(b !== 0, "Pembagian dengan nol" + pos); return a / b; }
function sisa(a,b,pos) { return m_moduloNilai(a,b,pos); }
function acuan(o,k) {
    const teks = typeof o === "string";
    if (teks) o = Array.from(o);
    if (Array.isArray(o)) {
        if (k < 0) k += o.length;
        periksa(Number.isInteger(k) && k >= 0 && k < o.length, "Indeks di luar batas: " + k);
    }
    return {
        get nilai() { periksa(Object.hasOwn(o, k), "Kunci tidak ditemukan: " + k); return o[k]; },
        set nilai(v) {
            periksa(!teks, "Teks tidak dapat diubah.");
            Object.defineProperty(o,k,{value:v, enumerable:true, writable:true, configurable:true});
        }
    };
}
function m_panjang(x) { return typeof x === "string" ? Array.from(x).length :
    Array.isArray(x) ? x.length : Object.keys(x).length; }
function m_split(s,p) { return p === "" ? Array.from(s) : p === undefined ?
    (s.trim() ? s.trim().split(/\s+/) : []) : s.split(p); }
function m_join(xs,p = "") { return xs.map(x => bentuk(x)).join(p); }
function setara(a,b) {
    if (a === b) return true;
    if (!a || !b || typeof a !== "object" || typeof b !== "object") return false;
    if (a[tipeKelas] || b[tipeKelas] || Array.isArray(a) !== Array.isArray(b)) return false;
    return m_setaraIsi(a,b);
}
function m_contains(o,k) { return Array.isArray(o) ? o.some(x => setara(x,k)) :
    typeof o === "string" ? o.includes(k) : Object.hasOwn(o,k); }
function perbarui(ref, fn) { ref.nilai = fn(ref.nilai); }
const tipeKelas = Symbol("kelas"), terikat = Symbol("terikat");
function kelas(nama, dasar, isi, fungsi) {
    function buat(...args) {
        const x = Object.create(null);
        x[tipeKelas] = buat;
        buat.isi(x);
        if (buat.cari("baru")) panggil(x, buat, "baru", args);
        else periksa(args.length === 0, "Kelas tanpa konstruktor menerima nol argumen");
        return x;
    }
    buat.nama = nama;
    buat.dasar = dasar;
    buat.isi = x => { if (dasar) dasar.isi(x); isi(x); };
    buat.cari = k => Object.hasOwn(fungsi,k) ? {fn:fungsi[k], dasar} : dasar?.cari(k);
    return buat;
}
function panggil(x,tipe,k,args) {
    const entri = tipe?.cari(k);
    periksa(entri, "Metode kelas tidak ditemukan: " + k);
    const induk = {[terikat]:x, [tipeKelas]:entri.dasar};
    return entri.fn(x,induk,...args);
}
function m_adalah(x,tipe) {
    for (let t=x?.[tipeKelas]; t; t=t.dasar) if (tipe === t) return true;
    return false;
}
function* inklusif(a,b,s) {
    s ??= a<=b ? 1 : -1;
    periksa(s !== 0, "Langkah tidak boleh nol");
    for(let i=a; s>0 ? i<=b : i>=b; i+=s) yield i;
}
function metode(o,k,...a) {
    if (o?.[tipeKelas] || o?.[terikat]) return panggil(o[terikat] || o, o[tipeKelas], k, a);
    if (Object.hasOwn(o,k) && typeof o[k] === "function") return o[k](...a);
    switch (k) {
        case "push": o.push(...a); return o;
        case "pop": {
            let i = a[0] ?? -1;
            if (i < 0) i += o.length;
            periksa(Number.isInteger(i) && i >= 0 && i < o.length, "Indeks pop di luar batas");
            return o.splice(i,1)[0];
        }
        case "get": return Object.hasOwn(o,a[0]) ? o[a[0]] : (a[1] ?? null);
        case "keys": return Object.keys(o);
        case "values": return Object.values(o);
        case "contains": case "includes": return m_contains(o,a[0]);
        case "ganti": case "replace": return o.replaceAll(a[0], () => a[1]);
        case "potong": return Array.from(o).slice(...a).join("");
        case "irisan": return o.slice(...a);
        case "startswith": return o.startsWith(a[0]);
        case "endswith": return o.endsWith(a[0]);
        case "join": return m_join(o,...a);
        case "split": return m_split(o,...a);
        case "trim": return o.trim();
        case "upper": return o.toUpperCase();
        case "lower": return o.toLowerCase();
        case "panjang": case "len": case "length": return m_panjang(o);
        case "peta": case "saring": case "jumlah": return m_olahDaftar(o,k,a[0]);
        default: throw Error("Metode tidak dikenal: " + k);
    }
}
function m_rentang(a,b,s=1) {
    if (b === undefined) { b=a; a=0; }
    return m_rentangNilai(a,b,s);
}
function m_cetak(...args) {
    const s = m_join(args," ");
    if (sesi?.keluar) sesi.keluar.push(s);
    else if (qjs) std.out.puts(s+"\n");
    else console.log(s);
}
function m_tipe(x) {
    if (x?.[tipeKelas]) return x[tipeKelas].nama;
    if (x == null) return "null";
    if (Array.isArray(x)) return "list";
    if (typeof x === "number") return Number.isInteger(x) ? "int" : "float";
    return ({object:"map",boolean:"bool"})[typeof x] || typeof x;
}
const m_teks = x => bentuk(x), m_assert = (x,p) => periksa(benar(x), p || "Asersi gagal");
const m_trim = s => s.trim(), m_keys = Object.keys, m_values = Object.values;
const m_int = x => Math.trunc(Number(x)), m_float = Number, m_bool = benar;
const m_akar = Math.sqrt, m_abs = Math.abs, m_min = Math.min, m_max = Math.max;
const m_bilang = m_cetak, m_ucapkan = m_cetak, m_tulis = m_cetak, m_tampilkan = m_cetak, m_print = m_cetak;
// Primitif I/O, jam dan ekspresi reguler milik target.
const m_geser32 = (x,n) => x >>> n, m_dan32 = (a,b) => (a & b) >>> 0;
const m_putar32 = (x,n) => ((x >>> n) | (x << (32-n))) >>> 0;
const m_xor32 = (x,y,z) => (x ^ y ^ z) >>> 0;
const m_oktetUTF8 = s => Array.from(encodeURIComponent(s).replace(/%([0-9A-F]{2})/g,(_,hex)=>String.fromCharCode(parseInt(hex,16))),c=>c.charCodeAt(0));
const m_osBaca = bacaTeks, m_osSimpan = terbit;
const m_osAda = p => qjs ? !os.stat(p)[1] : fs.existsSync(p);
const m_osEnv = k => (qjs ? std.getenv(k) : process.env[k]) ?? null;
const m_osWaktu = Date.now, m_osUrai = JSON.parse, m_osRapi = x => JSON.stringify(x,null,2);
const m_osPola = (p,s) => {
    const m = new RegExp(p,"u").exec(s);
    return m && [m[0],Array.from(s.slice(0,m.index)).length,m.slice(1).map(x=>x??"")];
};
const m_osSemua = (p,s) => Array.from(s.matchAll(new RegExp(p,"gu")),m=>Array.from(m,x=>x??""));
const m_osGanti = (p,g,s) => s.replace(new RegExp(p,"gu"),()=>g);
const m_osPecah = (p,s) => s.split(new RegExp(p,"gu"));
const m_osInduk = p => {
    if (!qjs) fs.mkdirSync(require("node:path").dirname(p),{recursive:true});
    else {
        p = p.replaceAll("\\","/");
        const dirs = p.split("/");
        dirs.pop();
        let here = p.startsWith("/") ? "/" : ".";
        if (os.platform === "win32" && /^[a-z]:$/i.test(dirs[0])) here = dirs.shift() + "/";
        for (const part of dirs) {
            if (!part || part === ".") continue;
            here += "/" + part;
            if (!m_osAda(here) && os.mkdir(here,0o755) !== 0 && !m_osAda(here))
                throw Error("Gagal membuat direktori " + here);
        }
    }
};
let masukanBaris;
function m_masukan() {
    if (qjs && sesi?.masukan == null) return std.in.getline() ?? "";
    masukanBaris ??= (sesi?.masukan ?? fs.readFileSync(0,"utf8")).split(/\r?\n/);
    return masukanBaris.shift() ?? "";
}
function m_bentukNilai(m_x,m_rinci){
if(benar(setara(m_x,null))){
return "null";
}
let m_jenis=m_tipe(m_x);
if(benar(setara(m_jenis,"list"))){
let m_item=[];
for(const m_v of m_x){
metode(m_item,"push",m_bentukNilai(m_v,true));
}
return tambah(tambah("[",m_gabungAsli(m_item,", ")),"]");
}
if(benar(setara(m_jenis,"map"))){
let m_item=[];
for(const m_k of m_keys(m_x)){
metode(m_item,"push",tambah(tambah(m_kutipAsli(m_k),": "),m_bentukNilai(acuan(m_x,m_k).nilai,true)));
}
return tambah(tambah("{",m_gabungAsli(m_item,", ")),"}");
}
if(benar((benar(m_rinci)&&benar(setara(m_jenis,"string"))))){
return m_kutipAsli(m_x);
}
return m_teksAsli(m_x);
}
function m_setaraIsi(m_a,m_b){
let m_nama=m_keys(m_a);
if(benar((!setara(m_panjang(m_nama),m_panjang(m_keys(m_b)))))){
return false;
}
for(const m_k of m_nama){
if(benar((!benar(m_punyaAsli(m_b,m_k))))){
return false;
}
if(benar((!setara(m_bidangAsli(m_a,m_k),m_bidangAsli(m_b,m_k))))){
return false;
}
}
return true;
}
function m_rentangNilai(m_a,m_b,m_langkahNilai){
m_assert((!setara(m_langkahNilai,0)),"Langkah rentang tidak boleh nol");
let m_hasil=[];
while(benar((benar(((benar((m_langkahNilai>0))&&benar((m_a<m_b)))))||benar(((benar((m_langkahNilai<0))&&benar((m_a>m_b)))))))){
metode(m_hasil,"push",m_a);
m_a=tambah(m_a,m_langkahNilai);
}
return m_hasil;
}
function m_olahDaftar(m_xs,m_metodeDaftar,m_fnDaftar){
let m_hasil=[];
let m_jumlah=0;
for(const m_v of m_xs){
if(benar(setara(m_metodeDaftar,"jumlah"))){
m_jumlah=tambah(m_jumlah,m_v);
}else if(benar(setara(m_metodeDaftar,"peta"))){
metode(m_hasil,"push",m_fnDaftar(m_v));
}else if(benar(m_fnDaftar(m_v))){
metode(m_hasil,"push",m_v);
}
}
if(benar(setara(m_metodeDaftar,"jumlah"))){
return m_jumlah;
}
return m_hasil;
}
function m_moduloNilai(m_a,m_b,m_tempat){
m_assert((!setara(m_b,0)),tambah("Modulo dengan nol",m_tempat));
let m_r=m_sisaAsli(m_a,m_b);
if(benar((benar((!setara(m_r,0)))&&benar((!setara(((m_r<0)),((m_b<0)))))))){
return tambah(m_r,m_b);
}
return m_r;
}
const m_JSON=(()=>{
function m_teks(m_x,m_rapi=false){
if(benar(m_rapi)){
return m_osRapi(m_x);
}
return m_bentukNilai(m_x,true);
}
function m_urai(m_s){
return m_osUrai(m_s);
}
return {"teks":m_teks,"urai":m_urai};})();
const m_Berkas=(()=>{
function m_bacaTeks(m_p){
return m_osBaca(m_p);
}
function m_tulisTeks(m_p,m_isi){
m_osInduk(m_p);
m_osSimpan(m_p,m_teks(m_isi));
return true;
}
function m_bacaJSON(m_p){
return metode(m_JSON,"urai",m_bacaTeks(m_p));
}
function m_tulisJSON(m_p,m_x){
return m_tulisTeks(m_p,metode(m_JSON,"teks",m_x,true));
}
function m_ada(m_p){
return m_osAda(m_p);
}
function m_env(m_k,m_cadangan=""){
return (m_osEnv(m_k)??m_teks(m_cadangan));
}
return {"bacaTeks":m_bacaTeks,"tulisTeks":m_tulisTeks,"bacaJSON":m_bacaJSON,"tulisJSON":m_tulisJSON,"ada":m_ada,"env":m_env};})();
const m_Waktu=(()=>{
function m_ms(){
return m_osWaktu();
}
function m_sekarang(){
return bagi(m_ms(),1000," (baris 84, kolom 40)");
}
function m_ukur(m_aksi){
let m_mulai=m_ms();
let m_hasil=m_aksi();
return ({["hasil"]:m_hasil,["ms"]:(m_ms()-m_mulai)});
}
return {"ms":m_ms,"sekarang":m_sekarang,"ukur":m_ukur};})();
const m_Regex=(()=>{
function m_cocok(m_p,m_s){
return (!setara(m_osPola(m_p,m_s),null));
}
function m_cari(m_p,m_s){
let m_hasil=m_osPola(m_p,m_s);
if(benar(setara(m_hasil,null))){
return null;
}
return ({["teks"]:acuan(m_hasil,0).nilai,["mulai"]:acuan(m_hasil,1).nilai,["akhir"]:tambah(acuan(m_hasil,1).nilai,m_panjang(acuan(m_hasil,0).nilai)),["grup"]:acuan(m_hasil,2).nilai});
}
function m_cariSemua(m_p,m_s){
let m_daftar=[];
for(const m_temuan of m_osSemua(m_p,m_s)){
if(benar(setara(m_panjang(m_temuan),1))){
metode(m_daftar,"push",acuan(m_temuan,0).nilai);
}else if(benar(setara(m_panjang(m_temuan),2))){
metode(m_daftar,"push",acuan(m_temuan,1).nilai);
}else{
metode(m_daftar,"push",metode(m_temuan,"irisan",1));
}
}
return m_daftar;
}
function m_ganti(m_p,m_g,m_s){
return m_osGanti(m_p,m_g,m_s);
}
function m_pecah(m_p,m_s){
return m_osPecah(m_p,m_s);
}
return {"cocok":m_cocok,"cari":m_cari,"cariSemua":m_cariSemua,"ganti":m_ganti,"pecah":m_pecah};})();
const m_Kripto=(()=>{
function m_sha256(m_s){
let m_kata=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
let m_nilai=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
let m_data=m_oktetUTF8(m_teks(m_s));
let m_bit=perkalian(m_panjang(m_data),8);
metode(m_data,"push",128);
while(benar((!setara(sisa(m_panjang(m_data),64," (baris 128, kolom 28)"),56)))){
metode(m_data,"push",0);
}
let m_skala=(256**7);
for(let i=0,n=8;i<n;i++){
metode(m_data,"push",sisa(m_int(bagi(m_bit,m_skala," (baris 131, kolom 31)")),256," (baris 131, kolom 40)"));
m_skala=bagi(m_skala,256," (baris 132, kolom 27)");
}
let m_awal=0;
while(benar((m_awal<m_panjang(m_data)))){
let m_w=[];
for(let i=0,n=16;i<n;i++){
let m_n=0;
for(let i=0,n=4;i<n;i++){
m_n=tambah(perkalian(m_n,256),acuan(m_data,m_awal).nilai);
m_awal=tambah(m_awal,1);
}
metode(m_w,"push",m_n);
}
for(const m_j of m_rentang(16,64)){
let m_x=acuan(m_w,(m_j-15)).nilai;
let m_y=acuan(m_w,(m_j-2)).nilai;
let m_u=m_xor32(m_putar32(m_x,7),m_putar32(m_x,18),m_geser32(m_x,3));
let m_v=m_xor32(m_putar32(m_y,17),m_putar32(m_y,19),m_geser32(m_y,10));
metode(m_w,"push",m_geser32(tambah(tambah(tambah(acuan(m_w,(m_j-16)).nilai,m_u),acuan(m_w,(m_j-7)).nilai),m_v),0));
}
let m_a=acuan(m_nilai,0).nilai;
let m_b=acuan(m_nilai,1).nilai;
let m_c=acuan(m_nilai,2).nilai;
let m_d=acuan(m_nilai,3).nilai;
let m_e=acuan(m_nilai,4).nilai;
let m_f=acuan(m_nilai,5).nilai;
let m_g=acuan(m_nilai,6).nilai;
let m_h=acuan(m_nilai,7).nilai;
for(const m_j of m_rentang(64)){
let m_pilih=m_xor32(m_dan32(m_e,m_f),m_dan32(m_xor32(m_e,0xffffffff,0),m_g),0);
let m_mayoritas=m_xor32(m_dan32(m_a,m_b),m_dan32(m_a,m_c),m_dan32(m_b,m_c));
let m_p=tambah(tambah(tambah(tambah(m_h,m_xor32(m_putar32(m_e,6),m_putar32(m_e,11),m_putar32(m_e,25))),m_pilih),acuan(m_kata,m_j).nilai),acuan(m_w,m_j).nilai);
let m_q=tambah(m_xor32(m_putar32(m_a,2),m_putar32(m_a,13),m_putar32(m_a,22)),m_mayoritas);
m_h=m_g;
m_g=m_f;
m_f=m_e;
m_e=m_geser32(tambah(m_d,m_p),0);
m_d=m_c;
m_c=m_b;
m_b=m_a;
m_a=m_geser32(tambah(m_p,m_q),0);
}
let m_blok=[m_a,m_b,m_c,m_d,m_e,m_f,m_g,m_h];
for(const m_j of m_rentang(8)){
acuan(m_nilai,m_j).nilai=m_geser32(tambah(acuan(m_nilai,m_j).nilai,acuan(m_blok,m_j).nilai),0);
}
}
let m_hasil="";
let m_heksa="0123456789abcdef";
for(const m_n of m_nilai){
for(const m_j of m_rentang(28,(-1),(-4))){
m_hasil=tambah(m_hasil,acuan(m_heksa,m_dan32(m_geser32(m_n,m_j),15)).nilai);
}
}
return m_hasil;
}
return {"sha256":m_sha256};})();
try {

const m_prolog="// Mohede 3.4.0 | ES2022\n\"use strict\";\n// Batas mesin ES2022. QuickJS memakai std/os, Node memakai modul bawaan.\nconst qjs = typeof std !== \"undefined\" && typeof os !== \"undefined\";\nconst fs = qjs ? null : require(\"node:fs\");\nconst sesi = typeof $mohede === \"undefined\" ? null : $mohede;\nfunction bacaTeks(p) {\n    const isi = qjs ? std.loadFile(p) : fs.readFileSync(p, \"utf8\");\n    if (isi == null) throw Error(\"Berkas tidak dapat dibaca: \" + p);\n    return isi.replace(/^\\uFEFF/, \"\").replace(/\\r\\n?/g, \"\\n\");\n}\nfunction lokasi(p) {\n    if (qjs) {\n        const [nama,galat] = os.realpath(p);\n        if (!galat) return nama.replaceAll(\"\\\\\",\"/\");\n        const i = p.lastIndexOf(\"/\");\n        const [dir,err] = os.realpath(i < 0 ? \".\" : p.slice(0,i) || \"/\");\n        if (err) throw Error(\"Direktori tidak ditemukan: \" + p);\n        return dir + \"/\" + p.slice(i+1);\n    }\n    const path = require(\"node:path\");\n    return (fs.existsSync(p) ? fs.realpathSync(p) :\n        path.join(fs.realpathSync(path.dirname(p)),path.basename(p))).replaceAll(\"\\\\\",\"/\");\n}\nfunction terbit(p,isi) {\n    const tmp = p + \".\" + (qjs ? os.getpid?.() ?? Date.now() : process.pid) + \".\" + Math.random().toString(36).slice(2) + \".tmp\";\n    let ada = false;\n    try {\n        if (qjs) {\n            const fd = os.open(tmp,os.O_CREAT | os.O_WRONLY | os.O_EXCL | (os.O_BINARY ?? 0),0o644);\n            if (fd < 0) throw Error(\"Gagal membuat berkas sementara: \" + p);\n            ada = true;\n            const f = std.fdopen(fd,\"w\");\n            if (!f) { os.close(fd); throw Error(\"Berkas tidak dapat dibuka: \" + p); }\n            try { f.puts(isi); f.flush(); if (f.error()) throw Error(\"Gagal menulis \" + p); }\n            finally { f.close(); }\n            if (os.rename(tmp,p) !== 0) {\n                if (os.platform !== \"win32\" || !m_osAda(p))\n                    throw Error(\"Tidak dapat menerbitkan \" + p);\n                // QuickJS di Windows tidak mengganti berkas tujuan yang ada.\n                const [st] = os.stat(p), cadangan = tmp + \".lama\";\n                if (!st || (st.mode & os.S_IFMT) !== os.S_IFREG || os.rename(p,cadangan) !== 0)\n                    throw Error(\"Berkas tujuan tidak dapat diganti: \" + p);\n                if (os.rename(tmp,p) !== 0) {\n                    if (os.rename(cadangan,p) !== 0) throw Error(\"Pulihkan salinan asli dari \" + cadangan);\n                    throw Error(\"Tidak dapat menerbitkan \" + p);\n                }\n                if (os.remove(cadangan) !== 0) throw Error(\"Salinan lama tertinggal di \" + cadangan);\n            }\n        } else {\n            const fd = fs.openSync(tmp,\"wx\");\n            ada = true;\n            try { fs.writeFileSync(fd,isi); } finally { fs.closeSync(fd); }\n            fs.renameSync(tmp,p);\n        }\n        ada = false;\n    } finally {\n        if (ada) { if (qjs) os.remove(tmp); else fs.unlinkSync(tmp); }\n    }\n}\nfunction muat(kode) { return new Function(\"require\",\"$mohede\",kode); }\nconst m_Sistem = {\n    argumen: () => sesi ? [] : (qjs ? scriptArgs.slice(1) : process.argv.slice(2)),\n    program: () => lokasi(qjs ? scriptArgs[0] : process.argv[1]),\n    lokasi, terbit, indukFolder: p => m_osInduk(p),\n    periksa: kode => { muat(kode); },\n    mulai: kode => muat(kode)(qjs ? undefined : require, {}),\n    proses: (kode, masukan) => {\n        const anak = {masukan, keluar: []};\n        muat(kode)(qjs ? undefined : require, anak);\n        return anak.keluar.join(\"\\n\");\n    }\n};\nfunction periksa(ok, pesan) { if (!ok) throw Error(pesan); return true; }\nfunction benar(x) {\n    if (Array.isArray(x)) return x.length !== 0;\n    if (x?.[tipeKelas]) return true;\n    if (x && typeof x === \"object\") return Object.keys(x).length !== 0;\n    return !!x;\n}\nconst m_gabungAsli = (xs,p) => xs.join(p), m_kutipAsli = JSON.stringify;\nconst m_punyaAsli = Object.hasOwn, m_bidangAsli = (x,k) => x[k], m_sisaAsli = (a,b) => a % b;\nconst m_teksAsli = x => x?.[tipeKelas] ? \"<\" + x[tipeKelas].nama + \">\" : String(x);\nfunction bentuk(x, rinci = false) {\n    if (typeof x === \"string\") return rinci ? JSON.stringify(x) : x;\n    return m_bentukNilai(x, rinci);\n}\nfunction tambah(a,b) {\n    if (typeof a === \"string\" || typeof b === \"string\") return bentuk(a) + bentuk(b);\n    if (Array.isArray(a) && Array.isArray(b)) return a.concat(b);\n    periksa(typeof a === \"number\" && typeof b === \"number\", \"Penjumlahan membutuhkan angka.\");\n    return a + b;\n}\nfunction perkalian(a,b) {\n    if (typeof a === \"string\" && Number.isInteger(b)) return a.repeat(Math.max(b,0));\n    if (typeof b === \"string\" && Number.isInteger(a)) return b.repeat(Math.max(a,0));\n    return a*b;\n}\nfunction bagi(a,b,pos) { periksa(b !== 0, \"Pembagian dengan nol\" + pos); return a / b; }\nfunction sisa(a,b,pos) { return m_moduloNilai(a,b,pos); }\nfunction acuan(o,k) {\n    const teks = typeof o === \"string\";\n    if (teks) o = Array.from(o);\n    if (Array.isArray(o)) {\n        if (k < 0) k += o.length;\n        periksa(Number.isInteger(k) && k >= 0 && k < o.length, \"Indeks di luar batas: \" + k);\n    }\n    return {\n        get nilai() { periksa(Object.hasOwn(o, k), \"Kunci tidak ditemukan: \" + k); return o[k]; },\n        set nilai(v) {\n            periksa(!teks, \"Teks tidak dapat diubah.\");\n            Object.defineProperty(o,k,{value:v, enumerable:true, writable:true, configurable:true});\n        }\n    };\n}\nfunction m_panjang(x) { return typeof x === \"string\" ? Array.from(x).length :\n    Array.isArray(x) ? x.length : Object.keys(x).length; }\nfunction m_split(s,p) { return p === \"\" ? Array.from(s) : p === undefined ?\n    (s.trim() ? s.trim().split(/\\s+/) : []) : s.split(p); }\nfunction m_join(xs,p = \"\") { return xs.map(x => bentuk(x)).join(p); }\nfunction setara(a,b) {\n    if (a === b) return true;\n    if (!a || !b || typeof a !== \"object\" || typeof b !== \"object\") return false;\n    if (a[tipeKelas] || b[tipeKelas] || Array.isArray(a) !== Array.isArray(b)) return false;\n    return m_setaraIsi(a,b);\n}\nfunction m_contains(o,k) { return Array.isArray(o) ? o.some(x => setara(x,k)) :\n    typeof o === \"string\" ? o.includes(k) : Object.hasOwn(o,k); }\nfunction perbarui(ref, fn) { ref.nilai = fn(ref.nilai); }\nconst tipeKelas = Symbol(\"kelas\"), terikat = Symbol(\"terikat\");\nfunction kelas(nama, dasar, isi, fungsi) {\n    function buat(...args) {\n        const x = Object.create(null);\n        x[tipeKelas] = buat;\n        buat.isi(x);\n        if (buat.cari(\"baru\")) panggil(x, buat, \"baru\", args);\n        else periksa(args.length === 0, \"Kelas tanpa konstruktor menerima nol argumen\");\n        return x;\n    }\n    buat.nama = nama;\n    buat.dasar = dasar;\n    buat.isi = x => { if (dasar) dasar.isi(x); isi(x); };\n    buat.cari = k => Object.hasOwn(fungsi,k) ? {fn:fungsi[k], dasar} : dasar?.cari(k);\n    return buat;\n}\nfunction panggil(x,tipe,k,args) {\n    const entri = tipe?.cari(k);\n    periksa(entri, \"Metode kelas tidak ditemukan: \" + k);\n    const induk = {[terikat]:x, [tipeKelas]:entri.dasar};\n    return entri.fn(x,induk,...args);\n}\nfunction m_adalah(x,tipe) {\n    for (let t=x?.[tipeKelas]; t; t=t.dasar) if (tipe === t) return true;\n    return false;\n}\nfunction* inklusif(a,b,s) {\n    s ??= a<=b ? 1 : -1;\n    periksa(s !== 0, \"Langkah tidak boleh nol\");\n    for(let i=a; s>0 ? i<=b : i>=b; i+=s) yield i;\n}\nfunction metode(o,k,...a) {\n    if (o?.[tipeKelas] || o?.[terikat]) return panggil(o[terikat] || o, o[tipeKelas], k, a);\n    if (Object.hasOwn(o,k) && typeof o[k] === \"function\") return o[k](...a);\n    switch (k) {\n        case \"push\": o.push(...a); return o;\n        case \"pop\": {\n            let i = a[0] ?? -1;\n            if (i < 0) i += o.length;\n            periksa(Number.isInteger(i) && i >= 0 && i < o.length, \"Indeks pop di luar batas\");\n            return o.splice(i,1)[0];\n        }\n        case \"get\": return Object.hasOwn(o,a[0]) ? o[a[0]] : (a[1] ?? null);\n        case \"keys\": return Object.keys(o);\n        case \"values\": return Object.values(o);\n        case \"contains\": case \"includes\": return m_contains(o,a[0]);\n        case \"ganti\": case \"replace\": return o.replaceAll(a[0], () => a[1]);\n        case \"potong\": return Array.from(o).slice(...a).join(\"\");\n        case \"irisan\": return o.slice(...a);\n        case \"startswith\": return o.startsWith(a[0]);\n        case \"endswith\": return o.endsWith(a[0]);\n        case \"join\": return m_join(o,...a);\n        case \"split\": return m_split(o,...a);\n        case \"trim\": return o.trim();\n        case \"upper\": return o.toUpperCase();\n        case \"lower\": return o.toLowerCase();\n        case \"panjang\": case \"len\": case \"length\": return m_panjang(o);\n        case \"peta\": case \"saring\": case \"jumlah\": return m_olahDaftar(o,k,a[0]);\n        default: throw Error(\"Metode tidak dikenal: \" + k);\n    }\n}\nfunction m_rentang(a,b,s=1) {\n    if (b === undefined) { b=a; a=0; }\n    return m_rentangNilai(a,b,s);\n}\nfunction m_cetak(...args) {\n    const s = m_join(args,\" \");\n    if (sesi?.keluar) sesi.keluar.push(s);\n    else if (qjs) std.out.puts(s+\"\\n\");\n    else console.log(s);\n}\nfunction m_tipe(x) {\n    if (x?.[tipeKelas]) return x[tipeKelas].nama;\n    if (x == null) return \"null\";\n    if (Array.isArray(x)) return \"list\";\n    if (typeof x === \"number\") return Number.isInteger(x) ? \"int\" : \"float\";\n    return ({object:\"map\",boolean:\"bool\"})[typeof x] || typeof x;\n}\nconst m_teks = x => bentuk(x), m_assert = (x,p) => periksa(benar(x), p || \"Asersi gagal\");\nconst m_trim = s => s.trim(), m_keys = Object.keys, m_values = Object.values;\nconst m_int = x => Math.trunc(Number(x)), m_float = Number, m_bool = benar;\nconst m_akar = Math.sqrt, m_abs = Math.abs, m_min = Math.min, m_max = Math.max;\nconst m_bilang = m_cetak, m_ucapkan = m_cetak, m_tulis = m_cetak, m_tampilkan = m_cetak, m_print = m_cetak;\n// Primitif I/O, jam dan ekspresi reguler milik target.\nconst m_geser32 = (x,n) => x >>> n, m_dan32 = (a,b) => (a & b) >>> 0;\nconst m_putar32 = (x,n) => ((x >>> n) | (x << (32-n))) >>> 0;\nconst m_xor32 = (x,y,z) => (x ^ y ^ z) >>> 0;\nconst m_oktetUTF8 = s => Array.from(encodeURIComponent(s).replace(/%([0-9A-F]{2})/g,(_,hex)=>String.fromCharCode(parseInt(hex,16))),c=>c.charCodeAt(0));\nconst m_osBaca = bacaTeks, m_osSimpan = terbit;\nconst m_osAda = p => qjs ? !os.stat(p)[1] : fs.existsSync(p);\nconst m_osEnv = k => (qjs ? std.getenv(k) : process.env[k]) ?? null;\nconst m_osWaktu = Date.now, m_osUrai = JSON.parse, m_osRapi = x => JSON.stringify(x,null,2);\nconst m_osPola = (p,s) => {\n    const m = new RegExp(p,\"u\").exec(s);\n    return m && [m[0],Array.from(s.slice(0,m.index)).length,m.slice(1).map(x=>x??\"\")];\n};\nconst m_osSemua = (p,s) => Array.from(s.matchAll(new RegExp(p,\"gu\")),m=>Array.from(m,x=>x??\"\"));\nconst m_osGanti = (p,g,s) => s.replace(new RegExp(p,\"gu\"),()=>g);\nconst m_osPecah = (p,s) => s.split(new RegExp(p,\"gu\"));\nconst m_osInduk = p => {\n    if (!qjs) fs.mkdirSync(require(\"node:path\").dirname(p),{recursive:true});\n    else {\n        p = p.replaceAll(\"\\\\\",\"/\");\n        const dirs = p.split(\"/\");\n        dirs.pop();\n        let here = p.startsWith(\"/\") ? \"/\" : \".\";\n        if (os.platform === \"win32\" && /^[a-z]:$/i.test(dirs[0])) here = dirs.shift() + \"/\";\n        for (const part of dirs) {\n            if (!part || part === \".\") continue;\n            here += \"/\" + part;\n            if (!m_osAda(here) && os.mkdir(here,0o755) !== 0 && !m_osAda(here))\n                throw Error(\"Gagal membuat direktori \" + here);\n        }\n    }\n};\nlet masukanBaris;\nfunction m_masukan() {\n    if (qjs && sesi?.masukan == null) return std.in.getline() ?? \"\";\n    masukanBaris ??= (sesi?.masukan ?? fs.readFileSync(0,\"utf8\")).split(/\\r?\\n/);\n    return masukanBaris.shift() ?? \"\";\n}\n";
const m_sumberDasar="// Pustaka dasar yang dikompilasi bersama setiap program.\n// Nama internal tidak dicampur dengan ruang nama program pengguna.\ntugas bentukNilai(x, rinci) {\n    jika x == kosong { kembalikan \"null\" }\n    buat jenis = tipe(x)\n    jika jenis == \"list\" {\n        buat item = []\n        untuk setiap v dari x { item.push(bentukNilai(v, benar)) }\n        kembalikan \"[\" + gabungAsli(item, \", \") + \"]\"\n    }\n    jika jenis == \"map\" {\n        buat item = []\n        untuk setiap k dari keys(x) {\n            item.push(kutipAsli(k) + \": \" + bentukNilai(x[k], benar))\n        }\n        kembalikan \"{\" + gabungAsli(item, \", \") + \"}\"\n    }\n    jika rinci dan jenis == \"string\" { kembalikan kutipAsli(x) }\n    kembalikan teksAsli(x)\n}\n\ntugas setaraIsi(a, b) {\n    buat nama = keys(a)\n    jika panjang(nama) != panjang(keys(b)) { kembalikan salah }\n    untuk setiap k dari nama {\n        jika bukan punyaAsli(b, k) { kembalikan salah }\n        jika bidangAsli(a,k) != bidangAsli(b,k) { kembalikan salah }\n    }\n    kembalikan benar\n}\n\ntugas rentangNilai(a, b, langkahNilai) {\n    assert(langkahNilai != 0, \"Langkah rentang tidak boleh nol\")\n    buat hasil = []\n    saat (langkahNilai > 0 dan a < b) atau (langkahNilai < 0 dan a > b) {\n        hasil.push(a)\n        a += langkahNilai\n    }\n    kembalikan hasil\n}\n\ntugas olahDaftar(xs, metodeDaftar, fnDaftar) {\n    buat hasil = []\n    buat jumlah = 0\n    untuk setiap v dari xs {\n        jika metodeDaftar == \"jumlah\" { jumlah += v }\n        selain jika metodeDaftar == \"peta\" { hasil.push(fnDaftar(v)) }\n        selain jika fnDaftar(v) { hasil.push(v) }\n    }\n    jika metodeDaftar == \"jumlah\" { kembalikan jumlah }\n    kembalikan hasil\n}\n\ntugas moduloNilai(a, b, tempat) {\n    assert(b != 0, \"Modulo dengan nol\" + tempat)\n    buat r = sisaAsli(a,b)\n    jika r != 0 dan (r < 0) != (b < 0) { kembalikan r + b }\n    kembalikan r\n}\n\nmodul JSON {\n    tugas teks(x, rapi = salah) {\n        jika rapi { kembalikan osRapi(x) }\n        kembalikan bentukNilai(x, benar)\n    }\n    tugas urai(s) { kembalikan osUrai(s) }\n}\n\nmodul Berkas {\n    tugas bacaTeks(p) { kembalikan osBaca(p) }\n    tugas tulisTeks(p, isi) {\n        osInduk(p)\n        osSimpan(p, teks(isi))\n        kembalikan benar\n    }\n    tugas bacaJSON(p) { kembalikan JSON.urai(bacaTeks(p)) }\n    tugas tulisJSON(p,x) { kembalikan tulisTeks(p, JSON.teks(x, benar)) }\n    tugas ada(p) { kembalikan osAda(p) }\n    tugas env(k, cadangan = \"\") { kembalikan osEnv(k) ?? teks(cadangan) }\n}\n\nmodul Waktu {\n    tugas ms() { kembalikan osWaktu() }\n    tugas sekarang() { kembalikan ms() / 1000 }\n    tugas ukur(aksi) {\n        buat mulai = ms()\n        buat hasil = aksi()\n        kembalikan {hasil: hasil, ms: ms() - mulai}\n    }\n}\n\nmodul Regex {\n    tugas cocok(p, s) { kembalikan osPola(p,s) != kosong }\n    tugas cari(p, s) {\n        buat hasil = osPola(p,s)\n        jika hasil == kosong { kembalikan kosong }\n        kembalikan {teks: hasil[0], mulai: hasil[1], akhir: hasil[1] + panjang(hasil[0]), grup: hasil[2]}\n    }\n    tugas cariSemua(p,s) {\n        buat daftar = []\n        untuk setiap temuan dari osSemua(p,s) {\n            jika panjang(temuan) == 1 { daftar.push(temuan[0]) }\n            selain jika panjang(temuan) == 2 { daftar.push(temuan[1]) }\n            selainnya { daftar.push(temuan.irisan(1)) }\n        }\n        kembalikan daftar\n    }\n    tugas ganti(p,g,s) { kembalikan osGanti(p,g,s) }\n    tugas pecah(p,s) { kembalikan osPecah(p,s) }\n}\n\n// SHA-256 menurut FIPS 180-4 bagian 4.2.2, 5 dan 6.2. Pesan adalah teks UTF-8.\nmodul Kripto {\n    tugas sha256(s) {\n        buat kata = [\n            0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,\n            0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,\n            0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,\n            0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,\n            0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,\n            0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,\n            0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,\n            0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2]\n        buat nilai = [0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]\n        buat data = oktetUTF8(teks(s))\n        buat bit = panjang(data) * 8\n        data.push(128)\n        saat panjang(data) % 64 != 56 { data.push(0) }\n        buat skala = 256 ** 7\n        ulangi 8 kali {\n            data.push(int(bit / skala) % 256)\n            skala = skala / 256\n        }\n        buat awal = 0\n        saat awal < panjang(data) {\n            buat w = []\n            ulangi 16 kali {\n                buat n = 0\n                ulangi 4 kali {\n                    n = n * 256 + data[awal]\n                    awal += 1\n                }\n                w.push(n)\n            }\n            untuk setiap j dari rentang(16,64) {\n                buat x = w[j-15]\n                buat y = w[j-2]\n                buat u = xor32(putar32(x,7),putar32(x,18),geser32(x,3))\n                buat v = xor32(putar32(y,17),putar32(y,19),geser32(y,10))\n                w.push(geser32(w[j-16] + u + w[j-7] + v,0))\n            }\n            buat a = nilai[0]\n            buat b = nilai[1]\n            buat c = nilai[2]\n            buat d = nilai[3]\n            buat e = nilai[4]\n            buat f = nilai[5]\n            buat g = nilai[6]\n            buat h = nilai[7]\n            untuk setiap j dari rentang(64) {\n                buat pilih = xor32(dan32(e,f),dan32(xor32(e,0xffffffff,0),g),0)\n                buat mayoritas = xor32(dan32(a,b),dan32(a,c),dan32(b,c))\n                buat p = h + xor32(putar32(e,6),putar32(e,11),putar32(e,25)) + pilih + kata[j] + w[j]\n                buat q = xor32(putar32(a,2),putar32(a,13),putar32(a,22)) + mayoritas\n                h = g\n                g = f\n                f = e\n                e = geser32(d+p,0)\n                d = c\n                c = b\n                b = a\n                a = geser32(p+q,0)\n            }\n            buat blok = [a,b,c,d,e,f,g,h]\n            untuk setiap j dari rentang(8) { nilai[j] = geser32(nilai[j] + blok[j],0) }\n        }\n        buat hasil = \"\"\n        buat heksa = \"0123456789abcdef\"\n        untuk setiap n dari nilai {\n            untuk setiap j dari rentang(28,-1,-4) { hasil += heksa[dan32(geser32(n,j),15)] }\n        }\n        kembalikan hasil\n    }\n}\n";
const m_penutup="} catch (galat) {\n    if (sesi) throw galat;\n    if (qjs) { std.err.puts(\"Galat Mohede: \" + galat.message + \"\\n\"); std.exit(1); }\n    console.error(\"Galat Mohede: \" + galat.message);\n    process.exitCode = 1;\n}";
const m_huruf="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_";
const m_digit="0123456789";
const m_ganda=["..","==","!=",">=","<=","&&","||","**","+=","-=","*=","/=","%=","??","=>"];
const m_tingkat=({["??"]:1,["jikaKosong"]:1,["atau"]:2,["||"]:2,["dan"]:3,["&&"]:3,["=="]:4,["!="]:4,["dalam"]:4,["in"]:4,["<"]:5,["<="]:5,[">"]:5,[">="]:5,["+"]:6,["-"]:6,["*"]:7,["/"]:7,["%"]:7,["**"]:8});
const m_pelolos=({["n"]:"\n",["r"]:"\r",["t"]:"\t",["\\"]:"\\",["\""]:"\"",["'"]:"'",["$"]:"$"});
function m_galat(m_lokasi,m_baris,m_pesan){
m_assert(false,tambah(tambah(tambah(tambah(m_lokasi," baris "),m_teks(m_baris))," — "),m_pesan));
}
function m_akhirSisip(m_aksara,m_i,m_batas,m_lokasi,m_baris){
let m_tingkatBlok=1;
let m_kutip="";
while(benar((m_i<m_batas))){
let m_c=acuan(m_aksara,m_i).nilai;
if(benar((!setara(m_kutip,"")))){
if(benar(setara(m_c,m_kutip))){
m_kutip="";
}else if(benar(setara(m_c,"\\"))){
m_i=tambah(m_i,1);
}
}else if(benar((benar(setara(m_c,"\""))||benar(setara(m_c,"'"))))){
m_kutip=m_c;
}else if(benar(setara(m_c,"{"))){
m_tingkatBlok=tambah(m_tingkatBlok,1);
}else if(benar(setara(m_c,"}"))){
m_tingkatBlok=(m_tingkatBlok-1);
if(benar(setara(m_tingkatBlok,0))){
return m_i;
}
}
m_i=tambah(m_i,1);
}
m_galat(m_lokasi,m_baris,"Interpolasi belum ditutup");
}
function m_pindai(m_sumber,m_lokasi){
let m_aksara=m_split(metode(metode(m_sumber,"ganti","\r\n","\n"),"ganti","\r","\n"),"");
let m_batas=m_panjang(m_aksara);
metode(m_aksara,"push","");
metode(m_aksara,"push","");
metode(m_aksara,"push","");
let m_deret=[];
let m_i=0;
let m_baris=1;
let m_awalBaris=0;
while(benar((m_i<m_batas))){
let m_c=acuan(m_aksara,m_i).nilai;
let m_awal=m_baris;
let m_kolom=tambah((m_i-m_awalBaris),1);
let m_dua=tambah(m_c,acuan(m_aksara,tambah(m_i,1)).nilai);
m_i=tambah(m_i,1);
if(benar(setara(m_c,"\n"))){
m_baris=tambah(m_baris,1);
m_awalBaris=m_i;
continue;
}
if(benar(metode(" \t","contains",m_c))){
continue;
}
if(benar((benar(setara(m_c,"#"))||benar(setara(m_dua,"//"))))){
while(benar((benar((m_i<m_batas))&&benar((!setara(acuan(m_aksara,m_i).nilai,"\n")))))){
m_i=tambah(m_i,1);
}
continue;
}
if(benar(setara(m_dua,"/*"))){
m_i=tambah(m_i,1);
while(benar((benar((m_i<m_batas))&&benar((!setara(tambah(acuan(m_aksara,m_i).nilai,acuan(m_aksara,tambah(m_i,1)).nilai),"*/")))))){
if(benar(setara(acuan(m_aksara,m_i).nilai,"\n"))){
m_baris=tambah(m_baris,1);
m_awalBaris=tambah(m_i,1);
}
m_i=tambah(m_i,1);
}
if(benar((m_i>=m_batas))){
m_galat(m_lokasi,m_awal,"Komentar belum ditutup");
}
m_i=tambah(m_i,2);
continue;
}
let m_mentah=(benar(((benar(setara(m_c,"r"))||benar(setara(m_c,"R")))))&&benar(((benar(setara(acuan(m_aksara,m_i).nilai,"\""))||benar(setara(acuan(m_aksara,m_i).nilai,"'"))))));
if(benar(m_mentah)){
m_c=acuan(m_aksara,m_i).nilai;
m_i=tambah(m_i,1);
}
if(benar((benar(setara(m_c,"\""))||benar(setara(m_c,"'"))))){
let m_rangkap=(benar(setara(acuan(m_aksara,m_i).nilai,m_c))&&benar(setara(acuan(m_aksara,tambah(m_i,1)).nilai,m_c)));
if(benar(m_rangkap)){
m_i=tambah(m_i,2);
}
let m_isi=[];
let m_disisip=false;
while(benar((m_i<m_batas))){
if(benar((benar(setara(acuan(m_aksara,m_i).nilai,m_c))&&benar(((benar((!benar(m_rangkap)))||benar(((benar(setara(acuan(m_aksara,tambah(m_i,1)).nilai,m_c))&&benar(setara(acuan(m_aksara,tambah(m_i,2)).nilai,m_c))))))))))){
break;
}
if(benar(setara(acuan(m_aksara,m_i).nilai,"\n"))){
if(benar((!benar(m_rangkap)))){
m_galat(m_lokasi,m_awal,"Teks belum ditutup");
}
m_baris=tambah(m_baris,1);
m_awalBaris=tambah(m_i,1);
}
if(benar((benar((!benar(m_mentah)))&&benar(setara(acuan(m_aksara,m_i).nilai,"\\"))))){
m_i=tambah(m_i,1);
if(benar((!benar(metode(m_pelolos,"contains",acuan(m_aksara,m_i).nilai))))){
m_galat(m_lokasi,m_baris,"Escape tidak dikenal");
}
metode(m_isi,"push",acuan(m_pelolos,acuan(m_aksara,m_i).nilai).nilai);
}else{
if(benar((benar((benar((!benar(m_mentah)))&&benar(setara(acuan(m_aksara,m_i).nilai,"$"))))&&benar(setara(acuan(m_aksara,tambah(m_i,1)).nilai,"{"))))){
if(benar((!benar(m_disisip)))){
metode(m_deret,"push",["(","tanda",m_awal,m_kolom]);
}
m_disisip=true;
metode(m_deret,"push",[metode(m_JSON,"teks",m_join(m_isi,"")),"teks",m_awal,m_kolom]);
m_isi=[];
metode(m_deret,"push",["+","tanda",m_awal,m_kolom]);
metode(m_deret,"push",["teks","nama",m_awal,m_kolom]);
metode(m_deret,"push",["(","tanda",m_awal,m_kolom]);
let m_ujung=m_akhirSisip(m_aksara,tambah(m_i,2),m_batas,m_lokasi,m_baris);
let m_potongan=m_join(metode(m_aksara,"irisan",tambah(m_i,2),m_ujung),"");
if(benar((benar(setara(m_trim(m_potongan),""))||benar(metode(m_potongan,"contains","\n"))))){
m_galat(m_lokasi,m_baris,"Perlu satu ekspresi interpolasi");
}
let m_sisip=m_pindai(m_potongan,m_lokasi);
metode(m_sisip,"pop");
for(const m_token of m_sisip){
metode(m_deret,"push",[acuan(m_token,0).nilai,acuan(m_token,1).nilai,m_baris,tambah((tambah(m_i,2)-m_awalBaris),acuan(m_token,3).nilai)]);
}
metode(m_deret,"push",[")","tanda",m_baris,m_kolom]);
metode(m_deret,"push",["+","tanda",m_baris,m_kolom]);
m_i=tambah(m_ujung,1);
continue;
}
metode(m_isi,"push",acuan(m_aksara,m_i).nilai);
}
m_i=tambah(m_i,1);
}
if(benar((m_i>=m_batas))){
m_galat(m_lokasi,m_awal,"Teks belum ditutup");
}
m_i=tambah(m_i,1);
if(benar(m_rangkap)){
m_i=tambah(m_i,2);
}
metode(m_deret,"push",[metode(m_JSON,"teks",m_join(m_isi,"")),"teks",m_awal,m_kolom]);
if(benar(m_disisip)){
metode(m_deret,"push",[")","tanda",m_baris,m_kolom]);
}
continue;
}
if(benar(metode(m_huruf,"contains",m_c))){
while(benar((benar((m_i<m_batas))&&benar(((benar(metode(m_huruf,"contains",acuan(m_aksara,m_i).nilai))||benar(metode(m_digit,"contains",acuan(m_aksara,m_i).nilai)))))))){
m_c=tambah(m_c,acuan(m_aksara,m_i).nilai);
m_i=tambah(m_i,1);
}
metode(m_deret,"push",[m_c,"nama",m_awal,m_kolom]);
continue;
}
if(benar(metode(m_digit,"contains",m_c))){
if(benar((benar((benar(setara(m_c,"0"))&&benar((m_i<m_batas))))&&benar(metode("xXoObB","contains",acuan(m_aksara,m_i).nilai))))){
let m_basis=metode(acuan(m_aksara,m_i).nilai,"lower");
let m_sah="01";
if(benar(setara(m_basis,"o"))){
m_sah="01234567";
}
if(benar(setara(m_basis,"x"))){
m_sah="0123456789abcdefABCDEF";
}
m_i=tambah(m_i,1);
let m_angkaTeks="";
while(benar((benar((m_i<m_batas))&&benar(((benar(metode(m_sah,"contains",acuan(m_aksara,m_i).nilai))||benar(setara(acuan(m_aksara,m_i).nilai,"_")))))))){
if(benar((!setara(acuan(m_aksara,m_i).nilai,"_")))){
m_angkaTeks=tambah(m_angkaTeks,acuan(m_aksara,m_i).nilai);
}
m_i=tambah(m_i,1);
}
if(benar((benar(setara(m_angkaTeks,""))||benar(((benar((m_i<m_batas))&&benar(metode((tambah(m_digit,m_huruf)),"contains",acuan(m_aksara,m_i).nilai)))))))){
m_galat(m_lokasi,m_awal,tambah("Digit tidak valid untuk basis 0",m_basis));
}
metode(m_deret,"push",[tambah(tambah("0",m_basis),m_angkaTeks),"angka",m_awal,m_kolom]);
continue;
}
while(benar((benar((m_i<m_batas))&&benar(((benar(metode(m_digit,"contains",acuan(m_aksara,m_i).nilai))||benar(setara(acuan(m_aksara,m_i).nilai,"_")))))))){
if(benar((!setara(acuan(m_aksara,m_i).nilai,"_")))){
if(benar(setara(m_c,"0"))){
m_c="";
}
m_c=tambah(m_c,acuan(m_aksara,m_i).nilai);
}
m_i=tambah(m_i,1);
}
if(benar((benar((benar(setara(acuan(m_aksara,m_i).nilai,"."))&&benar((tambah(m_i,1)<m_batas))))&&benar(metode(m_digit,"contains",acuan(m_aksara,tambah(m_i,1)).nilai))))){
m_c=tambah(m_c,".");
m_i=tambah(m_i,1);
while(benar((benar((m_i<m_batas))&&benar(((benar(metode(m_digit,"contains",acuan(m_aksara,m_i).nilai))||benar(setara(acuan(m_aksara,m_i).nilai,"_")))))))){
if(benar((!setara(acuan(m_aksara,m_i).nilai,"_")))){
m_c=tambah(m_c,acuan(m_aksara,m_i).nilai);
}
m_i=tambah(m_i,1);
}
}
if(benar((benar(setara(acuan(m_aksara,m_i).nilai,"e"))||benar(setara(acuan(m_aksara,m_i).nilai,"E"))))){
m_c=tambah(m_c,"e");
m_i=tambah(m_i,1);
if(benar((benar(setara(acuan(m_aksara,m_i).nilai,"+"))||benar(setara(acuan(m_aksara,m_i).nilai,"-"))))){
m_c=tambah(m_c,acuan(m_aksara,m_i).nilai);
m_i=tambah(m_i,1);
}
if(benar((benar((m_i>=m_batas))||benar((!benar(metode(m_digit,"contains",acuan(m_aksara,m_i).nilai))))))){
m_galat(m_lokasi,m_awal,"Eksponen tanpa digit");
}
while(benar((benar((m_i<m_batas))&&benar(((benar(metode(m_digit,"contains",acuan(m_aksara,m_i).nilai))||benar(setara(acuan(m_aksara,m_i).nilai,"_")))))))){
if(benar((!setara(acuan(m_aksara,m_i).nilai,"_")))){
m_c=tambah(m_c,acuan(m_aksara,m_i).nilai);
}
m_i=tambah(m_i,1);
}
}
if(benar((benar((m_i<m_batas))&&benar(metode(m_huruf,"contains",acuan(m_aksara,m_i).nilai))))){
m_galat(m_lokasi,m_awal,"Akhiran angka belum didukung");
}
metode(m_deret,"push",[m_c,"angka",m_awal,m_kolom]);
continue;
}
if(benar(metode(m_ganda,"contains",m_dua))){
m_c=m_dua;
m_i=tambah(m_i,1);
}else if(benar((!benar(metode("{}()[],;.:+-*/%=!<>?|","contains",m_c))))){
m_galat(m_lokasi,m_awal,tambah("Tanda tidak dikenal ",m_c));
}
metode(m_deret,"push",[m_c,"tanda",m_awal,m_kolom]);
}
metode(m_deret,"push",["","akhir",m_baris,1]);
return m_deret;
}
function m_lihat(m_p){
return acuan(acuan(acuan(m_p,"deret").nilai,acuan(m_p,"pos").nilai).nilai,0).nilai;
}
function m_jenisKini(m_p){
return acuan(acuan(acuan(m_p,"deret").nilai,acuan(m_p,"pos").nilai).nilai,1).nilai;
}
function m_barisKini(m_p){
return acuan(acuan(acuan(m_p,"deret").nilai,acuan(m_p,"pos").nilai).nilai,2).nilai;
}
function m_keliru(m_p,m_pesan){
m_galat(acuan(m_p,"lokasi").nilai,m_barisKini(m_p),tambah(tambah(m_pesan,", ditemukan "),metode(m_JSON,"teks",m_lihat(m_p))));
}
function m_maju(m_p){
let m_ejaan=m_lihat(m_p);
if(benar(setara(m_ejaan,""))){
m_keliru(m_p,"Akhir berkas tak terduga");
}
perbarui(acuan(m_p,"pos"),lama=>tambah(lama,1));
return m_ejaan;
}
function m_terima(m_p,m_ejaan){
if(benar((!setara(m_lihat(m_p),m_ejaan)))){
return false;
}
m_maju(m_p);
return true;
}
function m_wajib(m_p,m_ejaan){
if(benar((!benar(m_terima(m_p,m_ejaan))))){
m_keliru(m_p,tambah("Diharapkan ",m_ejaan));
}
}
function m_pengenal(m_p){
if(benar((!setara(m_jenisKini(m_p),"nama")))){
m_keliru(m_p,"Diharapkan nama");
}
return m_maju(m_p);
}
function m_variabelJS(m_p){
return tambah("m_",m_pengenal(m_p));
}
function m_anotasi(m_p){
if(benar(m_terima(m_p,":"))){
m_pengenal(m_p);
while(benar(m_terima(m_p,"."))){
m_pengenal(m_p);
}
}
}
function m_argumenJS(m_p,m_akhir){
let m_daftarNilai=[];
while(benar((!setara(m_lihat(m_p),m_akhir)))){
metode(m_daftarNilai,"push",m_ekspresi(m_p,0));
if(benar((!benar(m_terima(m_p,","))))){
break;
}
}
m_wajib(m_p,m_akhir);
return m_join(m_daftarNilai,",");
}
function m_petaJS(m_p){
let m_pasangan=[];
while(benar((!setara(m_lihat(m_p),"}")))){
let m_kunci="";
let m_nilai="";
if(benar(setara(m_jenisKini(m_p),"teks"))){
m_kunci=m_maju(m_p);
m_wajib(m_p,":");
m_nilai=m_ekspresi(m_p,0);
}else{
let m_nama=m_pengenal(m_p);
m_kunci=metode(m_JSON,"teks",m_nama);
m_nilai=tambah("m_",m_nama);
if(benar(m_terima(m_p,":"))){
m_nilai=m_ekspresi(m_p,0);
}
}
metode(m_pasangan,"push",tambah(tambah(tambah("[",m_kunci),"]:"),m_nilai));
if(benar((!benar(m_terima(m_p,","))))){
break;
}
}
m_wajib(m_p,"}");
return tambah(tambah("({",m_join(m_pasangan,",")),"})");
}
function m_lambdaJS(m_p){
m_wajib(m_p,"(");
let m_parameter=[];
while(benar((!setara(m_lihat(m_p),")")))){
metode(m_parameter,"push",m_variabelJS(m_p));
m_anotasi(m_p);
if(benar((!benar(m_terima(m_p,","))))){
break;
}
}
m_wajib(m_p,")");
let m_kepala=tambah(tambah("((",m_join(m_parameter,",")),")=>");
if(benar(m_terima(m_p,"=>"))){
return tambah(tambah(m_kepala,m_ekspresi(m_p,0)),")");
}
return tambah(tambah(m_kepala,m_blok(m_p)),")");
}
function m_primer(m_p){
if(benar(m_terima(m_p,"cocokkan"))){
return m_cocokJS(m_p);
}
if(benar(m_terima(m_p,"tugas"))){
return m_lambdaJS(m_p);
}
if(benar(setara(m_lihat(m_p),"("))){
let m_i=tambah(acuan(m_p,"pos").nilai,1);
while(benar((benar((benar(setara(acuan(acuan(acuan(m_p,"deret").nilai,m_i).nilai,1).nilai,"nama"))||benar(setara(acuan(acuan(acuan(m_p,"deret").nilai,m_i).nilai,0).nilai,","))))||benar(setara(acuan(acuan(acuan(m_p,"deret").nilai,m_i).nilai,0).nilai,":"))))){
m_i=tambah(m_i,1);
}
if(benar((benar(setara(acuan(acuan(acuan(m_p,"deret").nilai,m_i).nilai,0).nilai,")"))&&benar(setara(acuan(acuan(acuan(m_p,"deret").nilai,tambah(m_i,1)).nilai,0).nilai,"=>"))))){
return m_lambdaJS(m_p);
}
}
if(benar((benar(setara(m_jenisKini(m_p),"teks"))||benar(setara(m_jenisKini(m_p),"angka"))))){
return m_maju(m_p);
}
if(benar(m_terima(m_p,"benar"))){
return "true";
}
if(benar(m_terima(m_p,"salah"))){
return "false";
}
if(benar(m_terima(m_p,"kosong"))){
return "null";
}
if(benar((benar(m_terima(m_p,"bukan"))||benar(m_terima(m_p,"!"))))){
return tambah(tambah("(!benar(",m_ekspresi(m_p,9)),"))");
}
if(benar(m_terima(m_p,"-"))){
return tambah(tambah("(-",m_ekspresi(m_p,9)),")");
}
if(benar(m_terima(m_p,"("))){
let m_nilai=m_ekspresi(m_p,0);
m_wajib(m_p,")");
return tambah(tambah("(",m_nilai),")");
}
if(benar(m_terima(m_p,"["))){
return tambah(tambah("[",m_argumenJS(m_p,"]")),"]");
}
if(benar(m_terima(m_p,"{"))){
return m_petaJS(m_p);
}
if(benar(setara(m_jenisKini(m_p),"nama"))){
return m_variabelJS(m_p);
}
m_keliru(m_p,"Diharapkan ekspresi");
}
function m_rantai(m_p){
let m_js=m_primer(m_p);
while(benar(setara(m_barisKini(m_p),acuan(acuan(acuan(m_p,"deret").nilai,(acuan(m_p,"pos").nilai-1)).nilai,2).nilai))){
if(benar(m_terima(m_p,"("))){
m_js=tambah(tambah(tambah(m_js,"("),m_argumenJS(m_p,")")),")");
}else if(benar(m_terima(m_p,"["))){
let m_indeks=m_ekspresi(m_p,0);
m_wajib(m_p,"]");
m_js=tambah(tambah(tambah(tambah("acuan(",m_js),","),m_indeks),").nilai");
}else if(benar(m_terima(m_p,"."))){
let m_nama=metode(m_JSON,"teks",m_pengenal(m_p));
if(benar(m_terima(m_p,"("))){
let m_isi=m_argumenJS(m_p,")");
if(benar((!setara(m_isi,"")))){
m_isi=tambah(",",m_isi);
}
m_js=tambah(tambah(tambah(tambah(tambah("metode(",m_js),","),m_nama),m_isi),")");
}else{
m_js=tambah(tambah(tambah(tambah("acuan(",m_js),","),m_nama),").nilai");
}
}else{
break;
}
}
return m_js;
}
function m_biner(m_kiri,m_op,m_kanan,m_token){
if(benar(setara(m_op,"jikaKosong"))){
m_op="??";
}
if(benar(setara(m_op,"*"))){
return tambah(tambah(tambah(tambah("perkalian(",m_kiri),","),m_kanan),")");
}
if(benar((benar(setara(m_op,"/"))||benar(setara(m_op,"%"))))){
let m_nama="bagi";
if(benar(setara(m_op,"%"))){
m_nama="sisa";
}
let m_posisi=tambah(tambah(tambah(tambah(" (baris ",m_teks(acuan(m_token,2).nilai)),", kolom "),m_teks(acuan(m_token,3).nilai)),")");
return tambah(tambah(tambah(tambah(tambah(tambah(tambah(m_nama,"("),m_kiri),","),m_kanan),","),metode(m_JSON,"teks",m_posisi)),")");
}
if(benar(setara(m_op,"+"))){
return tambah(tambah(tambah(tambah("tambah(",m_kiri),","),m_kanan),")");
}
if(benar((benar(setara(m_op,"dan"))||benar(setara(m_op,"&&"))))){
return tambah(tambah(tambah(tambah("(benar(",m_kiri),")&&benar("),m_kanan),"))");
}
if(benar((benar(setara(m_op,"atau"))||benar(setara(m_op,"||"))))){
return tambah(tambah(tambah(tambah("(benar(",m_kiri),")||benar("),m_kanan),"))");
}
if(benar((benar(setara(m_op,"dalam"))||benar(setara(m_op,"in"))))){
return tambah(tambah(tambah(tambah("m_contains(",m_kanan),","),m_kiri),")");
}
if(benar(setara(m_op,"=="))){
return tambah(tambah(tambah(tambah("setara(",m_kiri),","),m_kanan),")");
}
if(benar(setara(m_op,"!="))){
return tambah(tambah(tambah(tambah("(!setara(",m_kiri),","),m_kanan),"))");
}
return tambah(tambah(tambah(tambah("(",m_kiri),m_op),m_kanan),")");
}
function m_tingkatKini(m_p){
if(benar(metode(["lebih","kurang","sama","tidak"],"contains",m_lihat(m_p)))){
if(benar(metode(["besar","kecil","sama","dengan","dari"],"contains",acuan(acuan(acuan(m_p,"deret").nilai,tambah(acuan(m_p,"pos").nilai,1)).nilai,0).nilai))){
return 4;
}
}
return metode(m_tingkat,"get",m_lihat(m_p),0);
}
function m_operatorJS(m_p){
let m_kata=m_maju(m_p);
if(benar(setara(m_kata,"sama"))){
m_wajib(m_p,"dengan");
return "==";
}
if(benar(setara(m_kata,"tidak"))){
m_wajib(m_p,"sama");
m_wajib(m_p,"dengan");
return "!=";
}
if(benar((benar(setara(m_kata,"lebih"))||benar(setara(m_kata,"kurang"))))){
let m_simbol="<";
if(benar((benar(setara(m_kata,"lebih"))&&benar((!benar(m_terima(m_p,"kecil"))))))){
m_terima(m_p,"besar");
m_simbol=">";
}
if(benar(m_terima(m_p,"atau"))){
m_wajib(m_p,"sama");
m_wajib(m_p,"dengan");
m_simbol=tambah(m_simbol,"=");
}else{
m_terima(m_p,"dari");
}
return m_simbol;
}
return m_kata;
}
function m_ekspresi(m_p,m_ambang){
let m_kiri=m_rantai(m_p);
while(benar((m_tingkatKini(m_p)>m_ambang))){
let m_token=acuan(acuan(m_p,"deret").nilai,acuan(m_p,"pos").nilai).nilai;
let m_op=m_operatorJS(m_p);
let m_nilai=acuan(m_tingkat,m_op).nilai;
if(benar((benar(setara(m_op,"**"))||benar(setara(m_op,"??"))))){
m_nilai=(m_nilai-1);
}
let m_kanan=m_ekspresi(m_p,m_nilai);
m_kiri=m_biner(m_kiri,m_op,m_kanan,m_token);
}
if(benar((benar(setara(m_ambang,0))&&benar(m_terima(m_p,"?"))))){
let m_ya=m_ekspresi(m_p,0);
m_wajib(m_p,":");
let m_tidakJS=m_ekspresi(m_p,0);
m_kiri=tambah(tambah(tambah(tambah(tambah(tambah("(benar(",m_kiri),")?"),m_ya),":"),m_tidakJS),")");
}
return m_kiri;
}
function m_blok(m_p){
m_wajib(m_p,"{");
perbarui(acuan(m_p,"kedalaman"),lama=>tambah(lama,1));
let m_bagian=["{"];
while(benar((!setara(m_lihat(m_p),"}")))){
if(benar(setara(m_lihat(m_p),""))){
m_keliru(m_p,"Blok belum ditutup");
}
metode(m_bagian,"push",m_pernyataan(m_p));
}
m_maju(m_p);
perbarui(acuan(m_p,"kedalaman"),lama=>(lama-1));
metode(m_bagian,"push","}");
return m_join(m_bagian,"\n");
}
function m_deklarasiTugas(m_p){
let m_nama=m_pengenal(m_p);
if(benar(setara(acuan(m_p,"kedalaman").nilai,0))){
metode(acuan(m_p,"publik").nilai,"push",tambah(tambah(metode(m_JSON,"teks",m_nama),":m_"),m_nama));
}
if(benar((!setara(m_lihat(m_p),"(")))){
return tambah(tambah(tambah("function m_",m_nama),"()"),m_tubuhJS(m_p));
}
m_wajib(m_p,"(");
let m_parameter=[];
while(benar((!setara(m_lihat(m_p),")")))){
let m_param=m_variabelJS(m_p);
m_anotasi(m_p);
if(benar(m_terima(m_p,"="))){
m_param=tambah(m_param,tambah("=",m_ekspresi(m_p,0)));
}
metode(m_parameter,"push",m_param);
if(benar((!benar(m_terima(m_p,","))))){
break;
}
}
m_wajib(m_p,")");
m_anotasi(m_p);
let m_kepala=tambah(tambah(tambah(tambah("function m_",m_nama),"("),m_join(m_parameter,",")),")");
if(benar(m_terima(m_p,"=>"))){
return tambah(tambah(tambah(m_kepala,"{return "),m_ekspresi(m_p,0)),";}");
}
return tambah(m_kepala,m_tubuhJS(m_p));
}
function m_cabang(m_p){
let m_kondisi=m_ekspresi(m_p,0);
if(benar(setara(m_lihat(m_p),"maka"))){
return m_cabangKertas(m_p,m_kondisi);
}
let m_js=tambah(tambah(tambah("if(benar(",m_kondisi),"))"),m_blok(m_p));
if(benar((benar(m_terima(m_p,"selainnya"))||benar(m_terima(m_p,"selain"))))){
if(benar(m_terima(m_p,"jika"))){
m_js=tambah(m_js,tambah("else ",m_cabang(m_p)));
}else{
m_js=tambah(m_js,tambah("else",m_blok(m_p)));
}
}
return m_js;
}
function m_muatModul(m_p){
if(benar((!setara(m_jenisKini(m_p),"teks")))){
m_keliru(m_p,"Impor memerlukan jalur .mhd");
}
let m_relatif=metode(m_JSON,"urai",m_maju(m_p));
if(benar((!benar(metode(m_relatif,"endswith",".mhd"))))){
m_keliru(m_p,"Impor memerlukan berkas .mhd");
}
m_wajib(m_p,"sebagai");
let m_nama=m_variabelJS(m_p);
let m_folder=m_split(metode(acuan(m_p,"lokasi").nilai,"ganti","\\","/"),"/");
metode(m_folder,"pop");
metode(m_folder,"push",m_relatif);
let m_jalur=m_normalJalur(m_join(m_folder,"/"));
if(benar(metode(acuan(acuan(m_p,"proyek").nilai,"aktif").nilai,"get",m_jalur,false))){
m_keliru(m_p,tambah("Impor melingkar: ",m_jalur));
}
if(benar((!benar(metode(acuan(acuan(m_p,"proyek").nilai,"indeks").nilai,"contains",m_jalur))))){
if(benar((acuan(m_p,"dalamImpor").nilai>=48))){
m_keliru(m_p,"Impor terlalu dalam");
}
let m_id=m_teks(m_panjang(m_keys(acuan(acuan(m_p,"proyek").nilai,"indeks").nilai)));
acuan(acuan(acuan(m_p,"proyek").nilai,"indeks").nilai,m_jalur).nilai=m_id;
let m_hasil=m_terjemah(m_jalur,tambah(acuan(m_p,"dalamImpor").nilai,1),acuan(m_p,"proyek").nilai);
metode(acuan(acuan(m_p,"proyek").nilai,"modulJS").nilai,"push",tambah(tambah(tambah(tambah(tambah(tambah(tambah(tambah("let cache",m_id),";\nfunction muat"),m_id),"(){return cache"),m_id),"??=(()=>{\n"),m_hasil),"\n})();}"));
}
return tambah(tambah(tambah(tambah("const ",m_nama),"=muat"),acuan(acuan(acuan(m_p,"proyek").nilai,"indeks").nilai,m_jalur).nilai),"();");
}
function m_komponenJS(m_p){
let m_nama=m_variabelJS(m_p);
let m_luar=acuan(m_p,"publik").nilai;
let m_semula=acuan(m_p,"kedalaman").nilai;
acuan(m_p,"publik").nilai=[];
acuan(m_p,"kedalaman").nilai=0;
m_wajib(m_p,"{");
let m_isi=[];
while(benar((!setara(m_lihat(m_p),"}")))){
metode(m_isi,"push",m_pernyataan(m_p));
}
m_maju(m_p);
let m_hasil=tambah(tambah(tambah(tambah(tambah(tambah("const ",m_nama),"=(()=>{\n"),m_join(m_isi,"\n")),"\nreturn {"),m_join(acuan(m_p,"publik").nilai,",")),"};})();");
acuan(m_p,"publik").nilai=m_luar;
acuan(m_p,"kedalaman").nilai=m_semula;
return m_hasil;
}
function m_kertas(m_p,m_batas){
let m_isi=["{"];
perbarui(acuan(m_p,"kedalaman"),lama=>tambah(lama,1));
while(benar((!benar(metode(m_batas,"contains",m_lihat(m_p)))))){
if(benar(setara(m_lihat(m_p),""))){
m_keliru(m_p,"Blok memerlukan selesai");
}
metode(m_isi,"push",m_pernyataan(m_p));
}
perbarui(acuan(m_p,"kedalaman"),lama=>(lama-1));
metode(m_isi,"push","}");
return m_join(m_isi,"\n");
}
function m_tubuhJS(m_p){
if(benar(setara(m_lihat(m_p),"{"))){
return m_blok(m_p);
}
let m_isi=m_kertas(m_p,["selesai"]);
m_wajib(m_p,"selesai");
return m_isi;
}
function m_cabangKertas(m_p,m_kondisi){
let m_js=tambah(tambah("if(benar(",m_kondisi),"))");
let m_baris=m_barisKini(m_p);
m_wajib(m_p,"maka");
if(benar(setara(m_barisKini(m_p),m_baris))){
return tambah(tambah(tambah(m_js,"{"),m_pernyataan(m_p)),"}");
}
m_js=tambah(m_js,m_kertas(m_p,["selain","selainnya","selesai"]));
if(benar((benar(m_terima(m_p,"selain"))||benar(m_terima(m_p,"selainnya"))))){
if(benar(m_terima(m_p,"jika"))){
let m_berikut=m_ekspresi(m_p,0);
return tambah(tambah(m_js,"else "),m_cabangKertas(m_p,m_berikut));
}
m_js=tambah(m_js,tambah("else",m_kertas(m_p,["selesai"])));
}
m_wajib(m_p,"selesai");
return m_js;
}
function m_hitungJS(m_p){
let m_nama="m_angka";
if(benar((!setara(m_lihat(m_p),"dari")))){
m_nama=m_variabelJS(m_p);
}
m_wajib(m_p,"dari");
let m_awal=m_ekspresi(m_p,0);
m_wajib(m_p,"sampai");
let m_batas=m_ekspresi(m_p,0);
let m_langkahJS="null";
if(benar(m_terima(m_p,"langkah"))){
m_langkahJS=m_ekspresi(m_p,0);
}
return tambah(tambah(tambah(tambah(tambah(tambah(tambah(tambah(tambah("for(const ",m_nama)," of inklusif("),m_awal),","),m_batas),","),m_langkahJS),"))"),m_tubuhJS(m_p));
}
function m_cocokJS(m_p){
let m_subjek=m_ekspresi(m_p,0);
let m_penanda="selesai";
if(benar(m_terima(m_p,"{"))){
m_penanda="}";
}
let m_js=["((subjek)=>{"];
while(benar((!setara(m_lihat(m_p),m_penanda)))){
let m_ikatan="";
let m_kondisi=[];
if(benar(m_terima(m_p,"lainnya"))){
metode(m_kondisi,"push","true");
}else{
m_wajib(m_p,"pola");
while(benar(true)){
if(benar((benar(setara(m_jenisKini(m_p),"nama"))&&benar((!benar(metode(["benar","salah","kosong"],"contains",m_lihat(m_p)))))))){
let m_nama=m_pengenal(m_p);
if(benar((!setara(m_nama,"_")))){
m_ikatan=tambah(tambah("const m_",m_nama),"=subjek;");
}
metode(m_kondisi,"push","true");
}else{
let m_nilai=m_primer(m_p);
if(benar(m_terima(m_p,".."))){
let m_ujung=m_primer(m_p);
metode(m_kondisi,"push",tambah(tambah(tambah(tambah("(subjek>=",m_nilai),"&&subjek<="),m_ujung),")"));
}else{
metode(m_kondisi,"push",tambah("subjek===",m_nilai));
}
}
if(benar((!benar(m_terima(m_p,"|"))))){
break;
}
}
}
let m_uji=tambah(tambah("(",m_join(m_kondisi,"||")),")");
if(benar(m_terima(m_p,"jika"))){
m_uji=tambah(m_uji,tambah(tambah("&&benar(",m_ekspresi(m_p,0)),")"));
}
if(benar((!benar(m_terima(m_p,"maka"))))){
m_wajib(m_p,"=>");
}
metode(m_js,"push",tambah(tambah(tambah(tambah("{",m_ikatan),"if("),m_uji),"){"));
if(benar(m_terima(m_p,"{"))){
perbarui(acuan(m_p,"kedalaman"),lama=>tambah(lama,1));
while(benar((!setara(m_lihat(m_p),"}")))){
if(benar(metode(["buat","tetap","jika","kembalikan"],"contains",m_lihat(m_p)))){
metode(m_js,"push",m_pernyataan(m_p));
}else{
let m_nilai=m_ekspresi(m_p,0);
m_terima(m_p,";");
if(benar(setara(m_lihat(m_p),"}"))){
metode(m_js,"push",tambah(tambah("return ",m_nilai),";"));
}else{
metode(m_js,"push",tambah(m_nilai,";"));
}
}
}
perbarui(acuan(m_p,"kedalaman"),lama=>(lama-1));
m_maju(m_p);
}else{
metode(m_js,"push",tambah(tambah("return ",m_ekspresi(m_p,0)),";"));
}
metode(m_js,"push","}}");
m_terima(m_p,",");
}
m_maju(m_p);
metode(m_js,"push",tambah(tambah("return null;})(",m_subjek),")"));
return m_join(m_js,"\n");
}
function m_kelasJS(m_p){
let m_nama=m_pengenal(m_p);
let m_dasar="null";
if(benar(m_terima(m_p,"warisi"))){
m_dasar=m_rantai(m_p);
}
if(benar(setara(acuan(m_p,"kedalaman").nilai,0))){
metode(acuan(m_p,"publik").nilai,"push",tambah(tambah(metode(m_JSON,"teks",m_nama),":m_"),m_nama));
}
m_wajib(m_p,"{");
let m_bidang=[];
let m_metodeKelas=[];
while(benar((!setara(m_lihat(m_p),"}")))){
if(benar(m_terima(m_p,"buat"))){
let m_kunci=metode(m_JSON,"teks",m_pengenal(m_p));
m_anotasi(m_p);
let m_nilai="null";
if(benar(m_terima(m_p,"="))){
m_nilai=m_ekspresi(m_p,0);
}
metode(m_bidang,"push",tambah(tambah(tambah(tambah("acuan(m_ini,",m_kunci),").nilai="),m_nilai),";"));
}else{
m_wajib(m_p,"tugas");
let m_kunci=metode(m_JSON,"teks",m_pengenal(m_p));
m_wajib(m_p,"(");
let m_parameter=["m_ini","m_induk"];
while(benar((!setara(m_lihat(m_p),")")))){
let m_param=m_variabelJS(m_p);
m_anotasi(m_p);
if(benar(m_terima(m_p,"="))){
m_param=tambah(m_param,tambah("=",m_ekspresi(m_p,0)));
}
metode(m_parameter,"push",m_param);
if(benar((!benar(m_terima(m_p,","))))){
break;
}
}
m_wajib(m_p,")");
m_anotasi(m_p);
metode(m_metodeKelas,"push",tambah(tambah(tambah(tambah(tambah("[",m_kunci),"]:("),m_join(m_parameter,",")),")=>"),m_blok(m_p)));
}
m_terima(m_p,";");
}
m_maju(m_p);
let m_kepala=tambah(tambah(tambah(tambah(tambah("const m_",m_nama),"=kelas("),metode(m_JSON,"teks",m_nama)),","),m_dasar);
return tambah(tambah(tambah(tambah(tambah(m_kepala,",(m_ini)=>{"),m_join(m_bidang,"\n")),"},{"),m_join(m_metodeKelas,",")),"});");
}
function m_pernyataan(m_p){
let m_baris=m_barisKini(m_p);
if(benar(m_terima(m_p,";"))){
return "";
}
if(benar(m_terima(m_p,"kelas"))){
return m_kelasJS(m_p);
}
if(benar((benar(setara(m_lihat(m_p),"hitung"))&&benar(setara(acuan(acuan(acuan(m_p,"deret").nilai,tambah(acuan(m_p,"pos").nilai,1)).nilai,1).nilai,"nama"))))){
m_maju(m_p);
return m_hitungJS(m_p);
}
if(benar(m_terima(m_p,"jalankan"))){
if(benar(setara(m_lihat(m_p),"latar"))){
m_keliru(m_p,"Tugas latar memerlukan mesin aplikasi");
}
let m_panggil=m_rantai(m_p);
if(benar((!benar(metode(m_panggil,"endswith",")"))))){
m_panggil=tambah(m_panggil,"()");
}
return tambah(m_panggil,";");
}
if(benar((benar(setara(m_jenisKini(m_p),"nama"))&&benar(metode(["adalah","itu","jadi"],"contains",acuan(acuan(acuan(m_p,"deret").nilai,tambah(acuan(m_p,"pos").nilai,1)).nilai,0).nilai))))){
let m_nama=m_variabelJS(m_p);
if(benar((!setara(m_maju(m_p),"jadi")))){
m_nama=tambah("let ",m_nama);
}
return tambah(tambah(tambah(m_nama,"="),m_ekspresi(m_p,0)),";");
}
if(benar((benar(metode(["ubah","tambah","kurangi"],"contains",m_lihat(m_p)))&&benar(setara(acuan(acuan(acuan(m_p,"deret").nilai,tambah(acuan(m_p,"pos").nilai,1)).nilai,1).nilai,"nama"))))){
let m_aksi=m_maju(m_p);
let m_nama=m_variabelJS(m_p);
if(benar(setara(m_aksi,"ubah"))){
m_wajib(m_p,"jadi");
return tambah(tambah(tambah(m_nama,"="),m_ekspresi(m_p,0)),";");
}
m_wajib(m_p,"dengan");
let m_op="+=";
if(benar(setara(m_aksi,"kurangi"))){
m_op="-=";
}
return tambah(tambah(tambah(m_nama,m_op),m_ekspresi(m_p,0)),";");
}
if(benar((benar(m_terima(m_p,"komponen"))||benar(m_terima(m_p,"modul"))))){
return m_komponenJS(m_p);
}
if(benar(m_terima(m_p,"impor"))){
return m_muatModul(m_p);
}
if(benar(m_terima(m_p,"tugas"))){
return m_deklarasiTugas(m_p);
}
if(benar(m_terima(m_p,"jika"))){
return m_cabang(m_p);
}
if(benar((benar(m_terima(m_p,"saat"))||benar(m_terima(m_p,"selama"))))){
let m_kondisi=m_ekspresi(m_p,0);
return tambah(tambah(tambah("while(benar(",m_kondisi),"))"),m_tubuhJS(m_p));
}
if(benar(m_terima(m_p,"untuk"))){
m_terima(m_p,"setiap");
let m_nama=m_variabelJS(m_p);
if(benar((!benar(m_terima(m_p,"dari"))))){
m_wajib(m_p,"dalam");
}
let m_deret=m_ekspresi(m_p,0);
return tambah(tambah(tambah(tambah(tambah("for(const ",m_nama)," of "),m_deret),")"),m_tubuhJS(m_p));
}
if(benar(m_terima(m_p,"ulangi"))){
let m_batas=m_ekspresi(m_p,0);
m_wajib(m_p,"kali");
return tambah(tambah(tambah("for(let i=0,n=",m_batas),";i<n;i++)"),m_tubuhJS(m_p));
}
if(benar(m_terima(m_p,"coba"))){
let m_tubuh="";
if(benar(setara(m_lihat(m_p),"{"))){
m_tubuh=m_blok(m_p);
}else{
m_tubuh=m_kertas(m_p,["tangkap"]);
}
m_wajib(m_p,"tangkap");
let m_nama=m_variabelJS(m_p);
return tambah(tambah(tambah(tambah(tambah(tambah("try",m_tubuh),"catch(e){const "),m_nama),"=e.message;"),m_tubuhJS(m_p)),"}");
}
if(benar(m_terima(m_p,"berhenti"))){
return "break;";
}
if(benar(m_terima(m_p,"lanjut"))){
return "continue;";
}
if(benar(m_terima(m_p,"kembalikan"))){
if(benar((benar((benar(setara(m_lihat(m_p),"}"))||benar(setara(m_lihat(m_p),";"))))||benar((!setara(m_barisKini(m_p),m_baris)))))){
return "return null;";
}
return tambah(tambah("return ",m_ekspresi(m_p,0)),";");
}
if(benar((benar((benar(setara(m_lihat(m_p),"buat"))||benar(setara(m_lihat(m_p),"tetap"))))||benar(setara(m_lihat(m_p),"simpan"))))){
let m_awalan="let ";
if(benar(setara(m_maju(m_p),"tetap"))){
m_awalan="const ";
}
let m_id=m_pengenal(m_p);
let m_nama=tambah("m_",m_id);
if(benar(setara(acuan(m_p,"kedalaman").nilai,0))){
metode(acuan(m_p,"publik").nilai,"push",tambah(tambah(tambah(tambah("get [",metode(m_JSON,"teks",m_id)),"](){return "),m_nama),";}"));
}
m_anotasi(m_p);
m_wajib(m_p,"=");
return tambah(tambah(tambah(tambah(m_awalan,m_nama),"="),m_ekspresi(m_p,0)),";");
}
if(benar((benar(metode(["tulis","bilang","ucapkan"],"contains",m_lihat(m_p)))&&benar((!setara(acuan(acuan(acuan(m_p,"deret").nilai,tambah(acuan(m_p,"pos").nilai,1)).nilai,0).nilai,"(")))))){
m_maju(m_p);
let m_bagian=[m_ekspresi(m_p,0)];
while(benar(m_terima(m_p,","))){
metode(m_bagian,"push",m_ekspresi(m_p,0));
}
return tambah(tambah("m_cetak(",m_join(m_bagian,",")),");");
}
let m_js=m_ekspresi(m_p,0);
if(benar(metode(["=","+=","-=","*=","/=","%="],"contains",m_lihat(m_p)))){
let m_token=acuan(acuan(m_p,"deret").nilai,acuan(m_p,"pos").nilai).nilai;
let m_op=m_maju(m_p);
let m_kanan=m_ekspresi(m_p,0);
if(benar(setara(m_op,"="))){
m_js=tambah(tambah(m_js,"="),m_kanan);
}else if(benar(metode(m_js,"endswith",".nilai"))){
let m_ref=metode(m_js,"potong",0,(m_panjang(m_js)-6));
m_js=tambah(tambah(tambah(tambah("perbarui(",m_ref),",lama=>"),m_biner("lama",acuan(m_op,0).nilai,m_kanan,m_token)),")");
}else{
m_js=tambah(tambah(m_js,"="),m_biner(m_js,acuan(m_op,0).nilai,m_kanan,m_token));
}
}else if(benar((benar((benar((benar(setara(m_barisKini(m_p),acuan(acuan(acuan(m_p,"deret").nilai,(acuan(m_p,"pos").nilai-1)).nilai,2).nilai))&&benar((!setara(m_lihat(m_p),";")))))&&benar((!setara(m_lihat(m_p),"}")))))&&benar((!setara(m_lihat(m_p),"")))))){
m_keliru(m_p,"Pernyataan belum didukung atau pemisah hilang");
}
return tambah(m_js,";");
}
function m_normalJalur(m_jalur){
let m_nama=metode(m_jalur,"ganti","\\","/");
let m_bagian=[];
for(const m_ruas of m_split(m_nama,"/")){
if(benar((benar(setara(m_ruas,""))||benar(setara(m_ruas,"."))))){
continue;
}
if(benar((benar((benar(setara(m_ruas,".."))&&benar((m_panjang(m_bagian)>0))))&&benar((!setara(acuan(m_bagian,(-1)).nilai,"..")))))){
metode(m_bagian,"pop");
}else{
metode(m_bagian,"push",m_ruas);
}
}
let m_awal="";
if(benar(metode(m_nama,"startswith","/"))){
m_awal="/";
}
if(benar(metode(m_nama,"startswith","//"))){
m_awal="//";
}
return tambah(m_awal,m_join(m_bagian,"/"));
}
function m_terjemahTeks(m_sumber,m_lokasi,m_dalamImpor,m_proyek){
let m_p=({["deret"]:m_pindai(m_sumber,m_lokasi),["pos"]:0,["lokasi"]:m_lokasi,["kedalaman"]:0,["publik"]:[],["dalamImpor"]:m_dalamImpor,["proyek"]:m_proyek});
let m_hasil=[];
while(benar((!setara(m_lihat(m_p),"")))){
metode(m_hasil,"push",m_pernyataan(m_p));
}
if(benar((m_dalamImpor>0))){
metode(m_hasil,"push",tambah(tambah("return {",m_join(acuan(m_p,"publik").nilai,",")),"};"));
}
return m_join(m_hasil,"\n");
}
function m_terjemah(m_lokasi,m_kedalaman,m_proyek){
acuan(acuan(m_proyek,"aktif").nilai,m_lokasi).nilai=true;
let m_kode=m_terjemahTeks(metode(m_Berkas,"bacaTeks",m_lokasi),m_lokasi,m_kedalaman,m_proyek);
acuan(acuan(m_proyek,"aktif").nilai,m_lokasi).nilai=false;
return m_kode;
}
function m_bangunSumber(m_jalur){
let m_proyek=({["aktif"]:({}),["indeks"]:({}),["modulJS"]:[]});
let m_dasar=m_terjemahTeks(m_sumberDasar,"<pustaka dasar>",0,m_proyek);
let m_kode=m_terjemah(m_normalJalur(m_jalur),0,m_proyek);
return tambah(tambah(tambah(tambah(tambah(tambah(tambah(m_prolog,m_dasar),"\ntry {\n"),m_join(acuan(m_proyek,"modulJS").nilai,"\n")),"\n"),m_kode),"\n"),m_penutup);
}
function m_argumenKompiler(){
try{
return metode(m_Sistem,"argumen");
}catch(e){const m_tanpaAntarmuka=e.message;{
return [];
}}
}
function m_arahan(){
m_cetak("Mohede 3.4.0 | kompiler mandiri");
m_cetak("mohede jalan program.mhd");
m_cetak("mohede periksa program.mhd");
m_cetak("mohede bangun program.mhd -o program.cjs");
m_cetak("mohede mandiri --uji [-o kompiler.cjs]");
}
function m_tujuanSah(m_jalur,m_diri){
m_assert(metode(metode(m_jalur,"lower"),"endswith",".cjs"),"Tujuan harus berakhiran .cjs");
metode(m_Sistem,"indukFolder",m_jalur);
let m_nama=metode(metode(m_Sistem,"lokasi",m_jalur),"lower");
m_assert((benar((!setara(m_nama,metode(m_diri,"lower"))))&&benar((!benar(metode(m_nama,"endswith","/benih.cjs"))))),"Benih dilindungi");
}
function m_utamaMandiri(m_args){
if(benar(setara(m_panjang(m_args),0))){
m_cetak(m_bangunSumber(m_masukan()));
return null;
}
let m_aksi=acuan(m_args,0).nilai;
if(benar(metode(["versi","version","--version"],"contains",m_aksi))){
m_cetak("Mohede 3.4.0 (mandiri ES2022)");
return null;
}
if(benar(metode(["--help","-h","bantuan"],"contains",m_aksi))){
m_arahan();

return null;
}
let m_jalan=metode(["jalan","run"],"contains",m_aksi);
let m_periksa=metode(["periksa","check"],"contains",m_aksi);
let m_mandiri=setara(m_aksi,"mandiri");
let m_i=1;
if(benar((benar(metode(m_aksi,"endswith",".mhd"))||benar(metode(m_aksi,"endswith",".ns"))))){
m_jalan=true;
m_i=0;
}
m_assert((benar((benar((benar((benar(m_jalan)||benar(m_periksa)))||benar(m_mandiri)))||benar(setara(m_aksi,"bangun"))))||benar(setara(m_aksi,"build"))),tambah("Perintah tidak dikenal: ",m_aksi));
let m_berkas="";
let m_tujuan="";
let m_uji=false;
while(benar((m_i<m_panjang(m_args)))){
let m_arg=acuan(m_args,m_i).nilai;
m_i=tambah(m_i,1);
if(benar((benar(setara(m_arg,"-o"))||benar(setara(m_arg,"--output"))))){
m_assert((benar((benar((benar((!benar(m_jalan)))&&benar((!benar(m_periksa)))))&&benar(setara(m_tujuan,""))))&&benar((m_i<m_panjang(m_args)))),"Tujuan -o tidak valid");
m_tujuan=acuan(m_args,m_i).nilai;
m_assert((!setara(m_tujuan,"")),"Tujuan tidak boleh kosong");
m_i=tambah(m_i,1);
}else if(benar((benar(setara(m_arg,"--uji"))&&benar(m_mandiri)))){
m_uji=true;
}else if(benar((benar(setara(m_arg,"--benih"))&&benar(m_mandiri)))){
continue;
}else if(benar(setara(m_arg,"--tanpa-python"))){
continue;
}else{
m_assert((benar(setara(m_berkas,""))&&benar(((benar(metode(metode(m_arg,"lower"),"endswith",".mhd"))||benar(metode(metode(m_arg,"lower"),"endswith",".ns")))))),tambah("Argumen tidak dikenal: ",m_arg));
m_berkas=m_arg;
}
}
let m_diri=metode(m_Sistem,"program");
let m_hasil="";
if(benar((benar(m_mandiri)&&benar(((benar(m_uji)||benar(setara(m_berkas,"")))))))){
let m_folder=m_split(m_diri,"/");
metode(m_folder,"pop");
metode(m_folder,"push","kompiler.mhd");
let m_sumber=m_join(m_folder,"/");
m_hasil=m_bangunSumber(m_sumber);
metode(m_Sistem,"periksa",m_hasil);
if(benar(m_uji)){
let m_ulang=metode(m_Sistem,"proses",m_hasil,m_sumber);
m_assert(setara(m_hasil,m_ulang),"Hasil kompilasi dua generasi berbeda");
m_cetak("Dua generasi identik");
}
}
if(benar((!setara(m_berkas,"")))){
m_hasil=m_bangunSumber(m_berkas);
metode(m_Sistem,"periksa",m_hasil);
}
m_assert((!setara(m_hasil,"")),"Nama sumber .mhd diperlukan");
if(benar(m_jalan)){
metode(m_Sistem,"mulai",m_hasil);

return null;
}
if(benar(m_periksa)){
m_cetak("Sintaks benar",m_berkas);

return null;
}
if(benar(setara(m_tujuan,""))){
if(benar(setara(m_berkas,""))){
if(benar(m_uji)){
return null;
}
m_tujuan="kompiler.cjs";
}else{
let m_bagian=m_split(m_berkas,".");
metode(m_bagian,"pop");
metode(m_bagian,"push","cjs");
m_tujuan=m_join(m_bagian,".");
}
}
m_tujuanSah(m_tujuan,m_diri);
metode(m_Sistem,"terbit",m_tujuan,tambah(m_hasil,"\n"));
m_cetak("Hasil mandiri:",m_tujuan);
}
m_utamaMandiri(m_argumenKompiler());
} catch (galat) {
    if (sesi) throw galat;
    if (qjs) { std.err.puts("Galat Mohede: " + galat.message + "\n"); std.exit(1); }
    console.error("Galat Mohede: " + galat.message);
    process.exitCode = 1;
}
