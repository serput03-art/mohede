// Mohede 3.4.0 | ES2022
"use strict";
const fs = require("node:fs");
function periksa(ok, pesan) { if (!ok) throw Error(pesan); return true; }
function benar(x) {
    if (Array.isArray(x)) return x.length !== 0;
    if (x?.[tipeKelas]) return true;
    if (x && typeof x === "object") return Object.keys(x).length !== 0;
    return !!x;
}
function bentuk(x, dalam = false) {
    if (x == null) return "null";
    if (x[tipeKelas]) return "<" + x[tipeKelas].nama + ">";
    if (Array.isArray(x)) return "[" + x.map(v => bentuk(v, true)).join(", ") + "]";
    if (typeof x === "object") return "{" + Object.keys(x).map(k =>
        JSON.stringify(k) + ": " + bentuk(x[k], true)).join(", ") + "}";
    return dalam && typeof x === "string" ? JSON.stringify(x) : String(x);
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
function sisa(a,b,pos) {
    periksa(b !== 0, "Modulo dengan nol" + pos);
    const r = a % b;
    return r && (r < 0) !== (b < 0) ? r+b : r;
}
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
    const keys = Object.keys(a);
    return keys.length === Object.keys(b).length &&
        keys.every(k => Object.hasOwn(b,k) && setara(a[k],b[k]));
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
        case "peta": return o.map(x => a[0](x));
        case "saring": return o.filter(x => benar(a[0](x)));
        case "jumlah": return o.reduce(tambah, 0);
        default: throw Error("Metode tidak dikenal: " + k);
    }
}
function m_rentang(a,b,s=1) {
    if (b === undefined) { b=a; a=0; }
    periksa(s !== 0, "Langkah rentang tidak boleh nol");
    const xs=[]; for(let i=a; s>0 ? i<b : i>b; i+=s) xs.push(i);
    return xs;
}
function m_cetak(...args) { console.log(m_join(args," ")); }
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
const m_JSON = {teks: (x,rapi) => rapi ? JSON.stringify(x,null,2) : bentuk(x,true), urai: JSON.parse};
const m_Kripto = {sha256: s => require("node:crypto").createHash("sha256").update(s).digest("hex")};
const m_Berkas = {bacaTeks: p => fs.readFileSync(p,"utf8").replace(/^\uFEFF/,"").replace(/\r\n?/g,"\n")};
let masukanBaris;
function m_masukan() {
    masukanBaris ??= fs.readFileSync(0,"utf8").split(/\r?\n/);
    return masukanBaris.shift() ?? "";
}
try {
const m_prolog="// Mohede 3.4.0 | ES2022\n\"use strict\";\nconst fs = require(\"node:fs\");\nfunction periksa(ok, pesan) { if (!ok) throw Error(pesan); return true; }\nfunction benar(x) {\n    if (Array.isArray(x)) return x.length !== 0;\n    if (x?.[tipeKelas]) return true;\n    if (x && typeof x === \"object\") return Object.keys(x).length !== 0;\n    return !!x;\n}\nfunction bentuk(x, dalam = false) {\n    if (x == null) return \"null\";\n    if (x[tipeKelas]) return \"<\" + x[tipeKelas].nama + \">\";\n    if (Array.isArray(x)) return \"[\" + x.map(v => bentuk(v, true)).join(\", \") + \"]\";\n    if (typeof x === \"object\") return \"{\" + Object.keys(x).map(k =>\n        JSON.stringify(k) + \": \" + bentuk(x[k], true)).join(\", \") + \"}\";\n    return dalam && typeof x === \"string\" ? JSON.stringify(x) : String(x);\n}\nfunction tambah(a,b) {\n    if (typeof a === \"string\" || typeof b === \"string\") return bentuk(a) + bentuk(b);\n    if (Array.isArray(a) && Array.isArray(b)) return a.concat(b);\n    periksa(typeof a === \"number\" && typeof b === \"number\", \"Penjumlahan membutuhkan angka.\");\n    return a + b;\n}\nfunction perkalian(a,b) {\n    if (typeof a === \"string\" && Number.isInteger(b)) return a.repeat(Math.max(b,0));\n    if (typeof b === \"string\" && Number.isInteger(a)) return b.repeat(Math.max(a,0));\n    return a*b;\n}\nfunction bagi(a,b,pos) { periksa(b !== 0, \"Pembagian dengan nol\" + pos); return a / b; }\nfunction sisa(a,b,pos) {\n    periksa(b !== 0, \"Modulo dengan nol\" + pos);\n    const r = a % b;\n    return r && (r < 0) !== (b < 0) ? r+b : r;\n}\nfunction acuan(o,k) {\n    const teks = typeof o === \"string\";\n    if (teks) o = Array.from(o);\n    if (Array.isArray(o)) {\n        if (k < 0) k += o.length;\n        periksa(Number.isInteger(k) && k >= 0 && k < o.length, \"Indeks di luar batas: \" + k);\n    }\n    return {\n        get nilai() { periksa(Object.hasOwn(o, k), \"Kunci tidak ditemukan: \" + k); return o[k]; },\n        set nilai(v) {\n            periksa(!teks, \"Teks tidak dapat diubah.\");\n            Object.defineProperty(o,k,{value:v, enumerable:true, writable:true, configurable:true});\n        }\n    };\n}\nfunction m_panjang(x) { return typeof x === \"string\" ? Array.from(x).length :\n    Array.isArray(x) ? x.length : Object.keys(x).length; }\nfunction m_split(s,p) { return p === \"\" ? Array.from(s) : p === undefined ?\n    (s.trim() ? s.trim().split(/\\s+/) : []) : s.split(p); }\nfunction m_join(xs,p = \"\") { return xs.map(x => bentuk(x)).join(p); }\nfunction setara(a,b) {\n    if (a === b) return true;\n    if (!a || !b || typeof a !== \"object\" || typeof b !== \"object\") return false;\n    if (a[tipeKelas] || b[tipeKelas] || Array.isArray(a) !== Array.isArray(b)) return false;\n    const keys = Object.keys(a);\n    return keys.length === Object.keys(b).length &&\n        keys.every(k => Object.hasOwn(b,k) && setara(a[k],b[k]));\n}\nfunction m_contains(o,k) { return Array.isArray(o) ? o.some(x => setara(x,k)) :\n    typeof o === \"string\" ? o.includes(k) : Object.hasOwn(o,k); }\nfunction perbarui(ref, fn) { ref.nilai = fn(ref.nilai); }\nconst tipeKelas = Symbol(\"kelas\"), terikat = Symbol(\"terikat\");\nfunction kelas(nama, dasar, isi, fungsi) {\n    function buat(...args) {\n        const x = Object.create(null);\n        x[tipeKelas] = buat;\n        buat.isi(x);\n        if (buat.cari(\"baru\")) panggil(x, buat, \"baru\", args);\n        else periksa(args.length === 0, \"Kelas tanpa konstruktor menerima nol argumen\");\n        return x;\n    }\n    buat.nama = nama;\n    buat.dasar = dasar;\n    buat.isi = x => { if (dasar) dasar.isi(x); isi(x); };\n    buat.cari = k => Object.hasOwn(fungsi,k) ? {fn:fungsi[k], dasar} : dasar?.cari(k);\n    return buat;\n}\nfunction panggil(x,tipe,k,args) {\n    const entri = tipe?.cari(k);\n    periksa(entri, \"Metode kelas tidak ditemukan: \" + k);\n    const induk = {[terikat]:x, [tipeKelas]:entri.dasar};\n    return entri.fn(x,induk,...args);\n}\nfunction m_adalah(x,tipe) {\n    for (let t=x?.[tipeKelas]; t; t=t.dasar) if (tipe === t) return true;\n    return false;\n}\nfunction* inklusif(a,b,s) {\n    s ??= a<=b ? 1 : -1;\n    periksa(s !== 0, \"Langkah tidak boleh nol\");\n    for(let i=a; s>0 ? i<=b : i>=b; i+=s) yield i;\n}\nfunction metode(o,k,...a) {\n    if (o?.[tipeKelas] || o?.[terikat]) return panggil(o[terikat] || o, o[tipeKelas], k, a);\n    if (Object.hasOwn(o,k) && typeof o[k] === \"function\") return o[k](...a);\n    switch (k) {\n        case \"push\": o.push(...a); return o;\n        case \"pop\": {\n            let i = a[0] ?? -1;\n            if (i < 0) i += o.length;\n            periksa(Number.isInteger(i) && i >= 0 && i < o.length, \"Indeks pop di luar batas\");\n            return o.splice(i,1)[0];\n        }\n        case \"get\": return Object.hasOwn(o,a[0]) ? o[a[0]] : (a[1] ?? null);\n        case \"keys\": return Object.keys(o);\n        case \"values\": return Object.values(o);\n        case \"contains\": case \"includes\": return m_contains(o,a[0]);\n        case \"ganti\": case \"replace\": return o.replaceAll(a[0], () => a[1]);\n        case \"potong\": return Array.from(o).slice(...a).join(\"\");\n        case \"irisan\": return o.slice(...a);\n        case \"startswith\": return o.startsWith(a[0]);\n        case \"endswith\": return o.endsWith(a[0]);\n        case \"join\": return m_join(o,...a);\n        case \"split\": return m_split(o,...a);\n        case \"trim\": return o.trim();\n        case \"upper\": return o.toUpperCase();\n        case \"lower\": return o.toLowerCase();\n        case \"panjang\": case \"len\": case \"length\": return m_panjang(o);\n        case \"peta\": return o.map(x => a[0](x));\n        case \"saring\": return o.filter(x => benar(a[0](x)));\n        case \"jumlah\": return o.reduce(tambah, 0);\n        default: throw Error(\"Metode tidak dikenal: \" + k);\n    }\n}\nfunction m_rentang(a,b,s=1) {\n    if (b === undefined) { b=a; a=0; }\n    periksa(s !== 0, \"Langkah rentang tidak boleh nol\");\n    const xs=[]; for(let i=a; s>0 ? i<b : i>b; i+=s) xs.push(i);\n    return xs;\n}\nfunction m_cetak(...args) { console.log(m_join(args,\" \")); }\nfunction m_tipe(x) {\n    if (x?.[tipeKelas]) return x[tipeKelas].nama;\n    if (x == null) return \"null\";\n    if (Array.isArray(x)) return \"list\";\n    if (typeof x === \"number\") return Number.isInteger(x) ? \"int\" : \"float\";\n    return ({object:\"map\",boolean:\"bool\"})[typeof x] || typeof x;\n}\nconst m_teks = x => bentuk(x), m_assert = (x,p) => periksa(benar(x), p || \"Asersi gagal\");\nconst m_trim = s => s.trim(), m_keys = Object.keys, m_values = Object.values;\nconst m_int = x => Math.trunc(Number(x)), m_float = Number, m_bool = benar;\nconst m_akar = Math.sqrt, m_abs = Math.abs, m_min = Math.min, m_max = Math.max;\nconst m_bilang = m_cetak, m_ucapkan = m_cetak, m_tulis = m_cetak, m_tampilkan = m_cetak, m_print = m_cetak;\nconst m_JSON = {teks: (x,rapi) => rapi ? JSON.stringify(x,null,2) : bentuk(x,true), urai: JSON.parse};\nconst m_Kripto = {sha256: s => require(\"node:crypto\").createHash(\"sha256\").update(s).digest(\"hex\")};\nconst m_Berkas = {bacaTeks: p => fs.readFileSync(p,\"utf8\").replace(/^\\uFEFF/,\"\").replace(/\\r\\n?/g,\"\\n\")};\nlet masukanBaris;\nfunction m_masukan() {\n    masukanBaris ??= fs.readFileSync(0,\"utf8\").split(/\\r?\\n/);\n    return masukanBaris.shift() ?? \"\";\n}\ntry {\n";
const m_penutup="} catch (galat) {\n    console.error(\"Galat Mohede: \" + galat.message);\n    process.exitCode = 1;\n}";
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
let m_jalur=m_join(m_folder,"/");
if(benar((acuan(m_p,"dalamImpor").nilai>=24))){
m_keliru(m_p,"Impor melingkar atau terlalu dalam");
}
let m_hasil=m_terjemah(m_jalur,tambah(acuan(m_p,"dalamImpor").nilai,1));
return tambah(tambah(tambah(tambah("const ",m_nama),"=(()=>{\n"),m_hasil),"\n})();");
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
function m_terjemah(m_lokasi,m_dalamImpor){
let m_sumber=metode(m_Berkas,"bacaTeks",m_lokasi);
let m_p=({["deret"]:m_pindai(m_sumber,m_lokasi),["pos"]:0,["lokasi"]:m_lokasi,["kedalaman"]:0,["publik"]:[],["dalamImpor"]:m_dalamImpor});
let m_hasil=[];
while(benar((!setara(m_lihat(m_p),"")))){
metode(m_hasil,"push",m_pernyataan(m_p));
}
if(benar((m_dalamImpor>0))){
metode(m_hasil,"push",tambah(tambah("return {",m_join(acuan(m_p,"publik").nilai,",")),"};"));
}
return m_join(m_hasil,"\n");
}
let m_jalurUtama=m_masukan();
let m_kodeUtama=m_terjemah(m_jalurUtama,0);
m_cetak(tambah(tambah(tambah(m_prolog,m_kodeUtama),"\n"),m_penutup));
} catch (galat) {
    console.error("Galat Mohede: " + galat.message);
    process.exitCode = 1;
}
