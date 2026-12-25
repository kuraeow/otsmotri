const input=JSON.parse(require('fs').readFileSync(0,'utf8'))
function signature([id,[,data]]){
 const b=Buffer.from(data,'base64')
 let total=0,sq=0,lo=0,hi=0
 for(let y=0;y<8;y++){
 let prev=0
 for(let x=0;x<9;x++){
 let sum=0
 for(let j=y*12;j<y*12+12;j++)for(let k=x*10+3;k<x*10+13;k++)sum+=b[j*96+k]
 if(x && sum>prev){if(y<4)lo|=1<<(y*8+x-1);else hi|=1<<(y*8+x-1)}
 prev=sum
 }}
 for(const c of b){total+=c;sq+=c*c}
 const avg=total/b.length
 return {id,b,lo,hi,avg,std:Math.sqrt(sq/b.length-avg*avg)}
}
function pop(x){x-=(x>>>1)&0x55555555;x=(x&0x33333333)+((x>>>2)&0x33333333);return (((x+(x>>>4))&0x0f0f0f0f)*0x01010101)>>>24}
function score(a,b){
 let sum=0
 for(let y=0;y<96;y+=8)for(let x=0;x<96;x+=8){
 let u=0,v=0,aa=0,bb=0,ab=0
 for(let j=y;j<y+8;j++)for(let k=j*96+x;k<j*96+x+8;k++){
 let p=a[k],q=b[k];u+=p;v+=q;aa+=p*p;bb+=q*q;ab+=p*q}
 u/=64;v/=64
 sum+=((2*u*v+6.5025)*(2*(ab/64-u*v)+58.5225))/((u*u+v*v+6.5025)*(aa/64-u*u+bb/64-v*v+58.5225))
 if((y/8*12+x/8+1)-sum>9)return 0
 }
 return sum/144
}
const list=Object.entries(input).map(signature),out=[]
for(let i=0;i<list.length;i++)for(let j=0;j<i;j++){
 const a=list[i],b=list[j]
 if(Math.min(a.std,b.std)<9||Math.abs(a.avg-b.avg)>20||Math.abs(a.std-b.std)>14)continue
 if(pop(a.lo^b.lo)+pop(a.hi^b.hi)>13)continue
 const s=score(a.b,b.b)
 if(s>=.946)out.push([a.id,b.id,Math.round(s*10000)])
}
console.log(JSON.stringify(out))
