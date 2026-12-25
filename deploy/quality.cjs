// Estimate edge width at a fixed preview scale. Compare the strongest edges in
// each direction independently so a single horizon isn't evidence of motion.
function measure(b,w,h) {
  const cells=Array.from({length:25},()=>[]), directions=[[],[],[],[]]
  const steps=[1,w,w+1,w-1]
  for(let y=5;y<h-5;y+=2) for(let x=5;x<w-5;x+=2){
    const i=y*w+x, cell=cells[Math.floor(5*y/h)*5+Math.floor(5*x/w)]
    const gx=b[i+1]-b[i-1],gy=b[i+w]-b[i-w]
    const d=Math.abs(gx)>2.414*Math.abs(gy)?0:Math.abs(gy)>2.414*Math.abs(gx)?1:gx*gy>0?2:3
    const s=steps[d], delta=b[i+s]-b[i-s]
    if(Math.abs(delta)<6)continue
    const span=b[i+4*s]-b[i-4*s]
    if(Math.abs(span)<25||delta*span<=0)continue
    if(Math.abs(delta)<Math.max(Math.abs(b[i]-b[i-2*s]),Math.abs(b[i+2*s]-b[i])))continue
    const sharp=Math.min(1,Math.abs(delta)/Math.max(Math.abs(span),Math.abs(b[i+2*s]-b[i-2*s]),24))
    const v=[Math.abs(span),Math.round(100*sharp**(d<2?1:1.35))]
    cell.push(v); directions[d].push(v)
  }
  function strength(a,n){
    if(a.length<n)return 0
    const top=a.sort((x,y)=>y[0]-x[0]).slice(0,n*3).map(x=>x[1]).sort((x,y)=>x-y)
    return top[Math.floor(top.length*.55)]
  }
  const center=[],outer=[]
  cells.forEach((a,i)=>{
    const v=strength(a,8)
    if(v) (i%5>=1&&i%5<=3&&i>=5&&i<20?center:outer).push(v)
  })
  const high=a=>a.sort((x,y)=>y-x)[Math.floor(a.length*.22)]||0
  return {center:high(center),outer:high(outer),coverage:center.length,dir:directions.map(a=>strength(a,60))}
}
if(typeof module!=='undefined')module.exports=measure
if(process.env.PC_PREVIEW==='1'){
 const sharp=require('sharp'),fs=require('fs')
 sharp.cache(false);sharp.concurrency(1)
 ;(async()=>{
  for(const [id,path] of JSON.parse(fs.readFileSync(0,'utf8'))){
   try {
    if(!path.startsWith('/')||!path.includes('/thumbs/')||path.includes('..'))throw Error()
    const {data,info}=await sharp(path).resize(768,768,{fit:'inside',withoutEnlargement:true}).greyscale().raw().toBuffer({resolveWithObject:true})
    if(Math.min(info.width,info.height)<220)throw Error()
    console.log(JSON.stringify([id,measure(data,info.width,info.height)]))
   }catch{console.log(JSON.stringify([id,null]))}
  }
 })()
}
