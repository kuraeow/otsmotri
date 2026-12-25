const sharp=require("sharp"),fs=require("fs")
sharp.cache(false);sharp.concurrency(1)
const rows=JSON.parse(fs.readFileSync(0,'utf8'))
async function run(){
 let index=0
 await Promise.all(Array.from({length:3},async()=>{
 while(index<rows.length){
 const [id,path]=rows[index++]
 try{
 if(!path.startsWith('/')||!path.includes('/thumbs/')||path.includes('..'))throw Error()
 const b=await sharp(await fs.promises.readFile(path)).removeAlpha().resize(96,96,{fit:'fill'}).greyscale().raw().toBuffer()
 if(b.length!==9216)throw Error()
 console.log(JSON.stringify([id,b.toString('base64')]))
 }catch{console.log(JSON.stringify([id,null]))}
 }
 }))
}
run()
