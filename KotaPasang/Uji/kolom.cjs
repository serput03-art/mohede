// Audit ortografis geometri di salinan WebGL. Jalankan sesudah foto "bawah 720 ramp".
// Gunakan vertex yang benar-benar dimuat, termasuk transformasi tiap instans.
const fs=require('node:fs'), path=require('node:path'), {pathToFileURL}=require('node:url')
const {execFileSync}=require('node:child_process')
const akar=path.resolve(__dirname,'..'), temp=path.join(akar,'Temp')
const folder=path.join(akar,'Docs/Kolom/plans')
function cuplik(){
  const d=window.pentas, m=new THREE.Matrix4(), titik=new THREE.Vector3(), daftar=[]
  d.adegan.updateMatrixWorld(true)
  d.adegan.traverseVisible(o=>{
    if(!o.isMesh || o.material.transparent || !['PlaneGeometry','BoxGeometry','CylinderGeometry'].includes(o.geometry.type))return
    const p=o.geometry.attributes.position
    for(let i=0;i<(o.isInstancedMesh?o.count:1);i++){
      if(o.isInstancedMesh){o.getMatrixAt(i,m);m.premultiply(o.matrixWorld)}
      else m.copy(o.matrixWorld)
      const [x,y,z]=titik.setFromMatrixPosition(m).toArray()
      if(Math.abs(x)>14 || z< -47 || z>31 || y>7 || y< -2)continue
      const v=[]
      for(let j=0;j<p.count;j++){
        const a=titik.fromBufferAttribute(p,j).applyMatrix4(m).toArray()
        v.push(a.map(n=>Math.round(n*1000)/1000))
      }
      daftar.push({x,y,z,v})
    }
  })
  const b=document.createElement('pre')
  b.id='proyeksi'
  b.textContent=JSON.stringify({daftar,kamera:d.kamera.position.toArray(),fov:d.kamera.fov})
  document.body.appendChild(b)
}
const foto=fs.readFileSync(path.join(temp,'bawah-720-ramp.html'),'utf8')
const sumber=path.join(temp,'proyeksi.html')
fs.writeFileSync(sumber,foto.replace('</body>',()=>'<script>('+cuplik.toString()+')()</script></body>'))
const dom=execFileSync(process.env.CHROME||'C:/Program Files/Google/Chrome/Application/chrome.exe',[
  '--headless','--no-first-run','--no-default-browser-check','--user-data-dir='+path.join(temp,'ChromeQA'),
  '--dump-dom',pathToFileURL(sumber).href
],{windowsHide:true,timeout:90000,maxBuffer:12*1024*1024,encoding:'utf8',stdio:['ignore','pipe','pipe']})
const data=dom.match(/<pre id="proyeksi">(.+?)<\/pre>/)
if(!data)throw Error('Proyeksi kosong. Ulangi foto ramp terlebih dahulu.')
const {daftar,kamera,fov}=JSON.parse(data[1])
console.log('Posisi kamera',kamera,'FOV',fov,'objek',daftar.length)
if(daftar.length<100)throw Error('Koridor tidak lengkap')
// Primitif koridor semuanya konveks. Selubung titik proyeksi memberikan siluet tiap primitif.
function siluet(titik){
  const p=titik.sort((a,b)=>a[0]-b[0]||a[1]-b[1])
  function sisi(p){
    const s=[]
    for(const v of p){
      while(s.length>=2){
        const a=s.at(-2),b=s.at(-1)
        if((b[0]-a[0])*(v[1]-a[1])>(b[1]-a[1])*(v[0]-a[0]))break
        s.pop()
      }
      s.push(v)
    }
    return s.slice(0,-1)
  }
  return sisi(p).concat(sisi(p.reverse()))
}
fs.mkdirSync(folder,{recursive:true})
function bidang(nama,judul,area,proyeksi,urut,seleksi){
  const garis=daftar.filter(seleksi).sort((a,b)=>urut(a)-urut(b)).map(o=>{
    const pts=siluet(o.v.map(proyeksi))
    const tinta=o.y<0.02?'#fafafa':o.y<1?'#dedede':o.y>3.95?'#bcbcbc':'#888'
    return '<path fill="'+(pts.length>2?tinta:'none')+'" d="M'+pts.map(p=>p.join(',')).join('L')+'Z"/>'
  })
  const svg='<svg xmlns="http://www.w3.org/2000/svg" role="img" width="1600" height="'+Math.round(1600*area[3]/area[2])+'" viewBox="'+area.join(' ')+'">\n<title>'+judul+'</title>\n<rect x="'+area[0]+'" y="'+area[1]+'" width="'+area[2]+'" height="'+area[3]+'" fill="white"/>\n<g stroke="#202020" stroke-width="0.035" stroke-linejoin="round">\n'+garis.join('\n')+'\n</g></svg>\n'
  fs.writeFileSync(path.join(folder,nama+'.svg'),svg)
  console.log(nama,garis.length)
}
bidang('jalan','Tapak jalan, portal dan pilar dari atas',[-32,-10,80,20],([x,y,z])=>[-z,x],o=>o.y,o=>o.y<2.9)
bidang('langit','Proyeksi pantul balok dan armatur dari bawah',[-32,-10,80,20],([x,y,z])=>[-z,x],o=>-o.y,o=>o.y>=2.9 && o.y<6)
bidang('sisi','Tampak sisi timur dari sumbu jalan',[-32,-8,80,10],([x,y,z])=>[-z,-y],o=>-o.x,o=>o.x>=0)
bidang('portal','Portal dari simpang Pasar Sore',[-10,-7,20,9],([x,y])=>[x,-y],o=>o.z,o=>o.z>=19 && o.z<=21)
