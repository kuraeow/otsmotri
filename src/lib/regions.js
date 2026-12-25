// Use the same image scale for every tile and ignore textureless regions.
export function gridScores(gray,w,h) {
  const cells=Array.from({length:25},()=>[]);
  for(let y=4;y<h-4;y+=2) for(let x=4;x<w-4;x+=2){
    const i=y*w+x;
    const edge=k=>Math.hypot(gray[i+k]-gray[i-k],gray[i+k*w]-gray[i-k*w]);
    const wide=Math.max(edge(4),edge(2));
    if (wide>=28) cells[Math.floor(y*5/h)*5+Math.floor(x*5/w)].push(Math.min(1,edge(1)/wide));
  }
  return cells.map(v=>v.length<20?null:Math.round(100*v.sort((a,b)=>a-b)[Math.floor(v.length*.8)]));
}

export function fromPreview(image){
  const canvas=document.createElement('canvas');
  const scale=Math.min(1,768/Math.max(image.naturalWidth,image.naturalHeight));
  const w=canvas.width=Math.round(image.naturalWidth*scale);
  const h=canvas.height=Math.round(image.naturalHeight*scale);
  const ctx=canvas.getContext('2d');
  ctx.drawImage(image,0,0,w,h);
  const pixels=ctx.getImageData(0,0,w,h).data;
  const gray=new Uint8Array(w*h);
  for(let i=0;i<gray.length;i++)gray[i]=(pixels[i*4]*77+pixels[i*4+1]*150+pixels[i*4+2]*29)>>8;
  return {scores:gridScores(gray,w,h),ratio:w/h};
}
