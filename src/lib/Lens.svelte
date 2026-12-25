<script>
  import { placement, point } from './lens.js';
  let {cursor=$bindable(), scale=1, disabled=false, children}= $props();
  let root, width=$state(0),height=$state(0),iw=$state(0),ih=$state(0);
  let timer,held=false,initial,blockClick=false;
  const box=$derived(placement(width,height,iw||1,ih||1));
  const size=$derived(Math.min(248,Math.floor(width*.69),Math.floor(height*.85)));
  function read(){
    const img=root.querySelector('img');
    iw=img.naturalWidth; ih=img.naturalHeight;
  }
  function draw(canvas){
    $effect(()=>{
      if(!cursor||!iw||!ih||!size)return;
      const ctx=canvas.getContext('2d');
      ctx.imageSmoothingEnabled=false;
      ctx.fillStyle='#121212';
      ctx.fillRect(0,0,size,size);
      ctx.drawImage(root.querySelector('img'),Math.round(size/2-cursor.u*iw*scale),
        Math.round(size/2-cursor.v*ih*scale),iw*scale,ih*scale);
    });
  }
  $effect(()=>{
    const el=root;
    if(!el)return;
    read();
    el.addEventListener('load',read,true);
    return ()=>{el.removeEventListener('load',read,true); clearTimeout(timer)};
  });
  function move(e) {
    if(disabled || !scale || (e.pointerType==='touch' && !held)){
      if(initial && Math.hypot(e.clientX-initial.x,e.clientY-initial.y)>9)clearTimeout(timer);
      return;
    }
    const rect=root.getBoundingClientRect();
    cursor=point(box,e.clientX-rect.left,e.clientY-rect.top);
  }
  function down(e){
    blockClick=false;
    if(disabled||!scale||e.pointerType!=='touch')return;
    initial={x:e.clientX,y:e.clientY};
    timer=setTimeout(()=>{held=blockClick=true;move(e)},320);
  }
  function end(){
    clearTimeout(timer);initial=null;held=false;cursor=null;
  }
  function touchMove(e){
    if(held && e.cancelable)e.preventDefault();
  }
  function track(el){
    el.addEventListener('touchmove',touchMove,{passive:false});
    return {destroy(){el.removeEventListener('touchmove',touchMove)}};
  }
</script>

<div class="lens-host" bind:this={root} bind:clientWidth={width} bind:clientHeight={height}
  use:track role="presentation" onpointermove={move} onpointerdown={down} onpointerleave={end}
  onpointerup={e=>{if(e.pointerType==='touch')end()}} onpointercancel={end}
  oncontextmenu={e=>{if(held)e.preventDefault()}}
  onclickcapture={e=>{if(blockClick){blockClick=false;e.preventDefault();e.stopPropagation()}}}>
  {@render children()}
  {#if !disabled && scale && cursor && iw && ih && size>0}
    <div class="lens" style:left={box.x+box.w*cursor.u+'px'} style:top={box.y+box.h*cursor.v+'px'} aria-hidden="true">
      <canvas width={size} height={size} use:draw></canvas>
      <span>{scale*100}% · превью</span>
    </div>
  {/if}
</div>
<style>
  .lens-host {position:relative; width:100%;height:100%; user-select:none; -webkit-touch-callout:none}
  .lens-host :global(img){-webkit-user-drag:none}
  .lens {position:absolute; z-index:2; transform:translate(-50%,-50%); border-radius:50%; overflow:hidden; pointer-events:none;
    border:2px solid white; outline:1px solid #0007;box-shadow:0 5px 22px #0009;}
  canvas {display:block;max-width:none}
  span {position:absolute;bottom:12%;left:50%;transform:translateX(-50%);border-radius:12px;
    background:#000b;color:white;padding:2px 7px;font-size:11px;white-space:nowrap}
</style>
