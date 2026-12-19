// Regresi tombol Windows dari hasil kompilasi. Simulasi DOM kecil, tanpa mesin grafis.
const vm = require('node:vm'), fs = require('node:fs'), path=require('node:path')
const assert = require('node:assert/strict')
const html=fs.readFileSync(path.join(__dirname,'../Build/Windows/KotaPasang.html'),'utf8')
const daftar=html.slice(html.indexOf('const asetGim =')).split('(function() {').slice(1).map(s=>'(function() {'+s.split('\n})();')[0]+'\n})();')
const elem=new Map()
function buat(){
  const events={}
  return {events,style:{setProperty(){}},checked:false,hidden:true,value:100,tabIndex:0,
    classList:{add(){},remove(){},toggle(){}},setPointerCapture(){},setAttribute(){},
    focus(){doc.activeElement=this},blur(){},click(){this.kirim('click')},
    addEventListener(k,f){(events[k]??=[]).push(f)},
    kirim(k,v={}){for (let f of events[k]||[]) f({target:this,currentTarget:this,preventDefault(){},...v})}}
}
const ambil=k=>{if(!elem.has(k))elem.set(k,buat());return elem.get(k)}
const doc=Object.assign(buat(),{body:buat(),hasFocus:()=>true,querySelector:ambil,querySelectorAll:k=>[ambil(k)],activeElement:buat(),hidden:false})
let pad=null,langkah
const win=Object.assign(buat(),{document:doc,ResizeObserver:class{observe(){}},navigator:{getGamepads:()=>[pad]},
  pentas:{perender:{setPixelRatio(){},setSize(){}},kamera:{updateProjectionMatrix(){}},mulai(f){langkah=f}},
  audioKota:{buka(){},main(){}},matchMedia:()=>({matches:false})})
const konteks=vm.createContext({...win,window:win,asetGim:{},performance,innerWidth:1280,innerHeight:720,console})
for(const skrip of daftar)if(skrip.includes('window.kota = g')||skrip.includes('window.bacaKendali =')||skrip.includes('d.mulai(langkah, gambar)'))vm.runInContext(skrip,konteks)
const g=win.kota
function bingkai(n){while(n-->0)langkah(1/60)}
function key(active,k){win.kirim(active?'keydown':'keyup',typeof k==='string'?{code:k,key:""}:k)}
function ketuk(k){key(true,k);key(false,k)}
ketuk({code:"Unidentified",key:"w"});bingkai(12)
assert.ok(g.kurir.z<58.85,'Ketukan W hilang sebelum frame')
const z=g.kurir.z;bingkai(5);assert.equal(z,g.kurir.z)
ketuk('Space');bingkai(2);assert.ok(g.kurir.h>0)
bingkai(60);key(true,{code:'',key:'',keyCode:87});bingkai(25);assert.ok(g.kurir.z<z-1)
win.kirim('blur');const jam=g.t;bingkai(10);assert.equal(g.t,jam)
win.kirim('focus');key(true,'KeyW');bingkai(30);key(false,'KeyW');assert.ok(g.t>jam)
ketuk({code:'',key:'Escape'});bingkai(2);assert.ok(g.jeda)
ketuk('KeyW');bingkai(6);assert.ok(g.jeda);ketuk('Escape');assert.ok(!g.jeda)
const l=ambil('#panggung'),a=g.arah
l.kirim('pointerdown',{pointerId:5,clientX:10,clientY:10,pointerType:'mouse',button:0})
l.kirim('pointermove',{pointerId:5,clientX:100,clientY:30,movementX:90,movementY:20})
l.kirim('pointerup',{pointerId:5,clientX:100,clientY:30})
assert.ok(g.arah>a+0.1)
const sesudah=g.arah
l.kirim('pointermove',{pointerId:5,movementX:80,movementY:20});assert.equal(g.arah,sesudah)
console.log('PASS ketuk W, lepas, spasi, keyCode, fokus kembali, jeda manual, seret')
assert.equal(doc.activeElement,l)
l.kirim('wheel',{deltaY:100});assert.equal(g.zoom,0.4)
l.kirim('wheel',{deltaY:-100});assert.equal(g.zoom,0)
ketuk('KeyC');assert.match(g.pesan,/seret mouse/i)
l.requestPointerLock=()=>{doc.pointerLockElement=l;doc.kirim('pointerlockchange')}
doc.exitPointerLock=()=>{doc.pointerLockElement=null;doc.kirim('pointerlockchange')}
ketuk('KeyC');assert.equal(g.terkunci,true)
doc.kirim('mousemove',{movementX:40,movementY:-5});assert.ok(g.arah>sesudah+0.1)
ketuk('KeyP');assert.ok(g.jeda&&!g.terkunci)
const sudut=g.arah
doc.kirim('mousemove',{movementX:40,movementY:-5});assert.equal(g.arah,sudut)
ambil('#lanjutkan').click();assert.ok(!g.jeda);assert.equal(doc.activeElement,l)
l.kirim('pointerdown',{pointerId:8,clientX:10,clientY:10,pointerType:'mouse'})
l.kirim('pointercancel',{pointerId:8})
l.kirim('pointermove',{pointerId:8,clientX:100,clientY:50});assert.equal(g.arah,sudut)
console.log('PASS roda mouse, C dengan/tanpa kunci, P, lanjut, pointercancel')
g.mulaiUlang()
key(true,'KeyW');bingkai(138);key(false,'KeyW')
assert.equal(g.target(),'Ambil paket')
ketuk('KeyE');bingkai(30);assert.equal(g.misi,'DalamPengantaran')
Object.assign(g.kurir,{x:-1.9,z:49})
ketuk('KeyF');bingkai(54);assert.equal(g.mode,'Driving')
g.bunyi.length=0;ketuk('KeyH');assert.equal(g.bunyi.filter(x=>x==='klakson').length,1)
ketuk('KeyW');bingkai(8);assert.ok(g.mobil.v>0)
key(true,'ArrowUp');key(true,'ArrowRight');bingkai(54);assert.ok(g.mobil.a>0.04)
key(false,'ArrowUp');key(false,'ArrowRight');key(true,'Space');bingkai(60);key(false,'Space');assert.equal(g.mobil.v,0)
ketuk('KeyE');bingkai(52);assert.equal(g.mode,'OnFoot')
console.log('PASS W sampai warung, E, F, H, gas, panah, rem tangan, keluar')
g.mulaiUlang()
pad={connected:true,index:0,mapping:'standard',axes:[0.08,0,0,0],buttons:Array.from({length:18},()=>({value:0,pressed:false}))}
bingkai(10);assert.equal(g.kurir.x,-10)
pad.axes[1]=-1;pad.axes[2]=0.55;bingkai(29);assert.ok(g.kurir.z<58 && g.arah>0.17)
pad.axes.fill(0);Object.assign(g.kurir,{x:-1.9,z:49})
pad.buttons[3].pressed=true;bingkai(67);assert.equal(g.mode,'Driving')
pad.buttons[3].pressed=false;pad.buttons[7].value=0.65;bingkai(40);assert.ok(g.mobil.v>0)
pad=null;bingkai(3);assert.ok(g.jeda)
console.log('PASS stik simulasi, zona mati, kamera, Y ditahan, RT, putus')
