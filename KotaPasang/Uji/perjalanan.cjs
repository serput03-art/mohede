// CLI pengujian lokal. Sisipkan pengemudi uji setelah skrip produksi dalam salinan di Temp.
// Mode biasa memakai waktu nyata. Foto memakai jam deterministik dan event yang sama.
const fs = require("node:fs"), path = require("node:path"), {spawn}=require("node:child_process")
const base = path.resolve(__dirname,".."), temp=path.join(base,"Temp")
const url=require("node:url").pathToFileURL
const browser = process.env.CHROME || "C:/Program Files/Google/Chrome/Application/chrome.exe"
const [rute="bawah", tinggi="720", foto=""]=process.argv.slice(2)
if(!["atas","bawah"].includes(rute)||!["720","1080"].includes(tinggi)|| !/^[a-z]*$/.test(foto))throw Error("Gunakan bawah/atas 720/1080 [foto]")
const nama = [rute,tinggi,foto||"run"].join("-")
const berkas = path.join(temp,nama+".html")
const hasil = path.join(temp,nama+".log")
fs.mkdirSync(temp,{recursive:true})
function perjalanan(atas,res,foto){
  const g=window.kota, d=window.pentas, p=g.kurir, m=g.mobil
  const q=s=>document.querySelector(s)
  const cetak=s=>console.log("BUKTI "+s)
  const tekan=(code,aktif)=>window.dispatchEvent(new KeyboardEvent(aktif?"keydown":"keyup",{code,bubbles:true}))
  const ketuk=code=>{tekan(code,true);tekan(code,false)}
  const tahan=new Set()
  function tombol(...daftar){
    for(let code of tahan) if(!daftar.includes(code)){tekan(code,false);tahan.delete(code)}
    for(let code of daftar)if(code && !tahan.has(code)){tekan(code,true);tahan.add(code)}
  }
  function cek(b,pesan){if(!b)throw Error(pesan)}
  let selesai=false
  const gambar=[]
  let sebelum=0
  function frame(t){
    if(sebelum && !g.jeda) gambar.push(t-sebelum)
    sebelum=t
    if(!selesai)requestAnimationFrame(frame)
  }
  function* diam(n){
    tombol()
    for(let i=0;i<n;i++)yield
  }
  function* kaki(x,z,r=0.35){
    for(let i=0;i<950;i++){
      if(Math.hypot(p.x-x,p.z-z)<r){tombol();return}
      const delta=g.beda(Math.atan2(x-p.x,p.z-z),g.arah)
      tombol(Math.abs(delta)<0.15?"KeyW":null,"ShiftLeft",delta>0.024?"ArrowRight":delta< -0.024?"ArrowLeft":null)
      yield
    }
    throw Error("jalan kaki "+JSON.stringify(p))
  }
  function* setir(x,z){
    for(let i=0;i<1500;i++){
      let jarak=Math.hypot(x-m.x,z-m.z)
      if(jarak<1.8 && Math.abs(m.v)<0.15){tombol();return}
      let a=g.beda(Math.atan2(x-m.x,m.z-z),m.a)
      let v=Math.min(10,Math.max(2.4,Math.sqrt(Math.max(0,jarak-1)*14)),Math.abs(a)>0.35?4:10)
      tombol(m.v<v && jarak>1.4?"KeyW":null,a>0.018?"KeyD":a< -0.018?"KeyA":null,jarak<=1.4 || m.v>v+0.4?"Space":null)
      yield
    }
    throw Error("macet "+JSON.stringify(m))
  }
  let tahap=""
  function pos(nama){
    tahap=nama
    cetak([tahap,g.mode,g.misi,g.f.nama,g.t.toFixed(2),g.aktif().x.toFixed(2),g.aktif().z.toFixed(2)].join(" "))
  }
  function* uji(){
    yield* diam(18);pos("awal");yield* diam(10)
    tombol("Space");yield* diamLompat()
    yield* kaki(-10,51.7)
    yield* diam(15)
    cek(g.target()==="Ambil paket","tidak di warung")
    ketuk("KeyE");ketuk("KeyE");yield* diam(40)
    cek(g.misi==="DalamPengantaran","ambil");pos("warung")
    yield* kaki(-4.6,52.8);yield* kaki(-1.85,50.4,0.2);yield* diam(20)
    pos("pintu");yield* diam(12)
    ketuk("KeyE");ketuk("KeyE");yield* diam(90)
    cek(g.mode==="Driving","masuk");pos("mobil")
    if(atas){
      tombol("KeyW")
      for(let i=0;i<320;i++)yield
      cek(m.z>=22 && m.z<23,"portal");pos("portal")
      tombol("KeyS");for(let i=0;i<144;i++)yield
      tombol("Space");for(let i=0;i<60;i++)yield
      for(const t of [[13,27],[68,27],[68,-43],[0,-43]]){
        yield* setir(...t);pos("pasar")
      }
    }else{
      yield* setir(0,26);yield* diam(20);pos("ramp")
      yield* setir(0,-8);yield* diam(20);pos("kolom");yield* diam(12)
      ketuk("KeyE");yield* diam(50);cek(g.mode==="OnFoot","keluar kolom");pos("turun");yield* diam(12)
      ketuk("KeyE");yield* diam(70);cek(g.mode==="Driving","naik kolom")
    }
    yield* setir(0,-58);yield* diam(30);pos("gudang");yield* diam(12)
    ketuk("KeyE");yield* diam(50)
    cek(g.mode==="OnFoot","turun")
    yield* kaki(2.5,-61);yield* kaki(0,-63.2);yield* diam(24)
    ketuk("KeyE");ketuk("KeyE");yield* diam(42);pos("selesai")
    cek(g.misi==="Selesai" && g.selesai===1 && g.rute===(atas?"Jalan Pasar":"Kolom Jembatan"),"hasil")
    cek(q("#judul").textContent==="Paket diterima","HUD")
    cek(q("#gagal").hidden,"error halaman")
    const a=gambar.slice(10).sort((a,b)=>a-b)
    if(!foto)cetak(JSON.stringify({lebar:q("canvas").width,tinggi:q("canvas").height,bingkai:a.length,detik:a.reduce((a,b)=>a+b,0)/1000,fps:1000*a.length/a.reduce((a,b)=>a+b,0),p95_ms:a[Math.floor(a.length*0.95)],lebih50:a.filter(x=>x>50).length,draw:d.perender.info.render.calls,segitiga:d.perender.info.render.triangles}))
    selesai=true;cetak("PASS")
  }
  function* diamLompat(){yield;tombol();yield;cek(p.h>0,"lompat");yield* diam(55)}
  window.addEventListener("error",e=>cetak("FAIL "+e.message))
  const gerak=g.langkah, aksi=uji()
  let t=0
  ketuk("Escape")
  cek(g.jeda,"jeda")
  q("#res").value=res
  q("#res").dispatchEvent(new Event("change"))
  q(atas?"#pasang":"#surut").click()
  cek(!g.jeda && g.tutup===atas,"ulang")
  cetak("viewport "+innerWidth+"x"+innerHeight)
  g.langkah=(dt,k)=>{
    if(!selesai && !g.jeda)aksi.next()
    gerak(dt,k)
    if(!Number.isFinite(d.kamera.position.x))throw Error("kamera")
  }
  if(foto){
    while(tahap!==foto && !selesai && t<110000){
      const f=window.bingkaiUji
      t+=100;f(t)
    }
    cek(tahap===foto,"foto tidak ditemukan")
    d.henti();d.gambar()
    const fotoUlang=()=>{d.gambar();window.rafAsli(fotoUlang)}
    new ResizeObserver(()=>d.gambar()).observe(q("canvas"))
    window.rafAsli(fotoUlang)
  }else{
    requestAnimationFrame(frame)
  }
}
const asli=fs.readFileSync(path.join(base,"Build/Windows/KotaPasang.html"),"utf8")
let data=asli.replace("</body>",()=>"<script>("+perjalanan.toString()+")("+[rute==="atas",JSON.stringify(tinggi),JSON.stringify(foto)].join(",")+")</script></body>")
if(foto)data=data.replace("<body>","<body><script>window.rafAsli=window.requestAnimationFrame;window.requestAnimationFrame=f=>{window.bingkaiUji=f;return 1}</script>")
fs.writeFileSync(berkas,data)
let arg=["--headless","--no-first-run","--no-default-browser-check","--enable-logging=stderr","--window-size="+(Math.round(tinggi*16/9)+(foto?0:22))+","+(Number(tinggi)+(foto?0:98)),"--user-data-dir="+path.join(temp,"ChromeQA")]
if(foto)arg.push("--screenshot="+path.join(temp,nama+".png"))
const c=spawn(browser,[...arg,url(berkas).href],{windowsHide:true,stdio:["ignore","ignore","pipe"]})
let log="",sukses=false
const batas=setTimeout(()=>{console.error("Batas waktu");c.kill()},175000)
c.stderr.setEncoding("utf8")
c.stderr.on("data",s=>{
  for(let m of s.matchAll(/BUKTI (.*?)(?:", source:|\r?\n|$)/g)){
    console.log(m[1])
    log+=m[1]+"\n"
    if(m[1].startsWith("PASS"))sukses=true
    if(!foto && (sukses || m[1].startsWith("FAIL"))) c.kill()
  }
  if(/Uncaught|GL_INVALID|CONTEXT_LOST/.test(s)) console.error(s.slice(0,500))
})
c.on("exit",code=>{
  clearTimeout(batas)
  fs.writeFileSync(hasil,log)
  if(foto?code!==0||log.includes("FAIL"):!sukses)process.exitCode=1
})
