// Jalankan kode hasil kompilasi Mohede yang sama dengan yang dipakai pemain.
const fs = require("node:fs"), vm = require("node:vm"), assert = require("node:assert/strict")
const path = require("node:path")
const html = fs.readFileSync(process.argv[2] || path.join(__dirname,"../Build/Windows/KotaPasang.html"),"utf8")
const kode = html.slice(html.indexOf("(function() {", html.indexOf("const asetGim =")),html.indexOf("window.kota = g);")+"window.kota = g);".length)
const ruang = {window:{}}
vm.runInNewContext(kode+"\n})();",ruang)
const g=ruang.window.kota, m=g.mobil, p=g.kurir
const dt=1/60
function jalan(n,k={}) {for(let i=0;i<n;i++) g.langkah(dt,k)}
function tekan(){g.aksi();g.aksi();jalan(48)}
function kaki(x,z,jarak=0.6){
  for(let i=0;i<2400;i++){
    if(Math.hypot(x-p.x,z-p.z)<jarak)return
    g.arah=Math.atan2(x-p.x,p.z-z)
    jalan(1,{KeyW:true,ShiftLeft:true})
  }
  assert.fail("Kurir tersangkut "+JSON.stringify(p))
}
function naik(){
  kaki(-10,51.5)
  assert.equal(g.target(),"Ambil paket")
  tekan()
  assert.equal(g.misi,"DalamPengantaran")
  kaki(-1.85,50.4,0.23)
  tekan()
  assert.equal(g.mode,"Driving")
}
function setir(x,z) {
  for(let i=0;i<3000;i++){
    let jarak=Math.hypot(x-m.x,z-m.z)
    if(jarak<1.8 && Math.abs(m.v)<0.15) return
    let a=g.beda(Math.atan2(x-m.x,m.z-z),m.a)
    let v=Math.min(10,Math.max(2.4,Math.sqrt(Math.max(0,jarak-1)*14)),Math.abs(a)>0.35?4:10)
    jalan(1,{KeyW:m.v<v && jarak>1.4,KeyD:a>0.018,KeyA:a< -0.018,Space:jarak<=1.4 || m.v>v+0.4})
  }
  assert.fail("Mobil tersangkut menuju "+[x,z]+" "+JSON.stringify(m))
}
function skenario(judul,cek){
  g.mulaiUlang()
  cek()
  console.log("PASS",judul)
}
skenario("A01 · lari, lompat dan batas pagar",()=>{
  jalan(1,{Space:true})
  assert.ok(p.h>0)
  jalan(60)
  assert.equal(p.h,0)
  for (let [x,z,a] of [[-73,28,-Math.PI/2],[86,64,Math.PI/2],[0,71,Math.PI],[18,-70,0]]){
    Object.assign(p,{x,z});g.arah=a
    jalan(160,{KeyW:true,ShiftLeft:true})
    assert.ok(p.x> -78 && p.x<90 && Math.abs(p.z)<74)
    Object.assign(m,{x,z,a,v:0})
    g.mode="Driving";jalan(180,{KeyW:true})
    assert.ok(m.x> -78 && m.x<90 && Math.abs(m.z)<74)
    g.mulaiUlang()
  }
})
skenario("A02 · naik, maju, belok, tolak E, rem, mundur, turun ×3",()=>{
  kaki(-1.85,50.4,0.23)
  for(let i=0;i<3;i++){
    tekan();assert.equal(g.mode,"Driving")
    jalan(65,{KeyW:true,KeyD:true})
    assert.ok(m.a>0 && m.v>0); g.aksi();assert.equal(g.mode,"Driving")
    jalan(35,{KeyS:true});assert.ok(m.v>=0)
    jalan(44,{KeyS:true});assert.ok(m.v<0)
    jalan(45,{Space:true});tekan();assert.equal(g.mode,"OnFoot")
  }
})
skenario("A03 · sisi pengemudi terhalang, kedua sisi, empat sisi",()=>{
  g.mode="Driving"
  let n=g.tapak.length
  function kotak(x,z){g.tapak.push({x,z,l:0.5,p:0.5,t:3})}
  kotak(1.65,48.45);assert.ok(g.pintuKeluar().x<0)
  kotak(-1.65,48.45);assert.ok(g.pintuKeluar().z>51)
  kotak(0,51.9);kotak(0,46.1);tekan()
  assert.match(g.pesan,/terhalang/);assert.equal(g.mode,"Driving")
  g.tapak.length=n
})
for(let n of [0,2]) skenario(n?"A05 · pasang, ditolak, antar via pasar":"A04 · surut, antar via kolom",()=>{
  g.mulaiUlang(n);naik()
  if(n){
    jalan(320,{KeyW:true});assert.ok(m.z>22 && m.z<23)
    jalan(144,{KeyS:true});jalan(60,{Space:true})
    for(let t of [[13,27],[68,27],[68,-43],[0,-43]])setir(...t)
  }
  setir(0,-58)
  tekan()
  assert.equal(g.mode,"OnFoot")
  kaki(2.5,-61);kaki(0,-64)
  tekan();tekan()
  assert.equal(g.selesai,1);assert.equal(g.misi,"Selesai")
  assert.equal(g.rute,n?"Jalan Pasar":"Kolom Jembatan")
  assert.equal(g.bunyi.filter(b=>b=="selesai").length,1)
  console.log("  durasi simulasi",g.durasi.toFixed(2),"s")
})
skenario("A06 · transisi saat di ramp, keluar kedua arah dan ambang",()=>{
  for(let [z,a] of [[-8,0],[-8,Math.PI],[21,0],[-37,Math.PI]]){
    g.mulaiUlang(1);g.mode="Driving";Object.assign(m,{x:0,z,a})
    g.aturAir(1,23.99);jalan(420,{KeyW:true})
    assert.ok(a?m.z>20:m.z< -36);assert.equal(g.pulih,0)
  }
  g.mulaiUlang(2);Object.assign(p,{x:0,z:24});g.arah=0
  jalan(240,{KeyW:true});assert.ok(p.z>=20)
  g.aturAir(3,23.98);jalan(80,{KeyW:true});assert.ok(p.z<20)
})
skenario("A07 · gudang awal, jeda saat transisi, pemulihan, reset",()=>{
  Object.assign(p,{x:0,z:-63});tekan();assert.match(g.pesan,/Warung/)
  g.mulaiUlang();naik();jalan(180,{KeyW:true});jalan(90,{Space:true})
  g.aksi();assert.ok(g.jarak(m,p)<3,"kamera tujuan keluar harus dekat");g.jeda=true
  let saat=g.t,w=g.waktu; jalan(1600,{KeyW:true});assert.equal(g.t,saat);assert.equal(g.waktu,w)
  g.jeda=false;jalan(60);tekan()
  jalan(100,{KeyR:true});assert.equal(g.pulih,1)
  assert.equal(g.misi,"DalamPengantaran");assert.equal(g.mobil,m)
  Object.assign(m,{x:0,z:-8,v:0});g.aturAir(2);jalan(620)
  assert.equal(g.pulih,2);assert.ok(m.z>20);assert.equal(g.misi,"DalamPengantaran")
  g.mulaiUlang(2);assert.equal(g.t,0);assert.equal(g.misi,"BelumDiambil");assert.ok(g.tutup)
})
skenario("A08 · jalur pejalan kaki tanpa mobil",()=>{
  kaki(-10,51.5);tekan();kaki(-3,53);kaki(-3,-62);kaki(0,-64);tekan()
  assert.equal(g.selesai,1)
})
skenario("A09 · turun di bawah kolom dan kembali naik",()=>{
  naik();setir(0,-8);tekan();assert.equal(g.mode,"OnFoot")
  tekan();assert.equal(g.mode,"Driving")
  g.aturAir(2);tekan();assert.equal(g.mode,"Driving");assert.match(g.pesan,/tergenang/)
})
if(process.argv.includes("--ekspor")) {
  let folder=path.join(__dirname,"../Data")
  fs.mkdirSync(folder,{recursive:true})
  let data=["Name,Jenis,X_cm,Y_cm,Z_cm,UkuranX_cm,UkuranY_cm,UkuranZ_cm,Label"]
  for(let [i,b] of g.tapak.entries()){
    data.push(["Blok_"+i,b.jenis,-b.z*100,b.x*100,b.t*50,b.p*100,b.l*100,b.t*100,b.nama].map(x=>typeof x==="number"?Math.round(x):x).join(","))
  }
  fs.writeFileSync(path.join(folder,"Tapak.csv"),data.join("\n")+"\n")
  fs.writeFileSync(path.join(folder,"Pasang.csv"),"Name,Detik,Awal_cm,Akhir_cm,Indikator,Arahan\n"+g.fase.map(f=>[f.nama,f.detik,f.awal*100,f.akhir*100,f.warna,f.info].join(",")).join("\n")+"\n")
}
