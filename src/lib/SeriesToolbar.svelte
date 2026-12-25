<script>
  import { Button, IconButton, Icon, Select } from '@immich/ui';
  import { mdiCompare, mdiStar, mdiGrid, mdiFaceRecognition,
    mdiTuneVariant, mdiChevronLeft, mdiChevronRight, mdiPin } from '@mdi/js';
  let { files, picks, pin, peer, marked, names, paired=$bindable(), lensScale=$bindable(),
    mapOpen=$bindable(), showEyes=$bindable(), strip=$bindable(), cycle, selectPeer, measureGrid, compare }=$props();
  let expanded=$state(false);
  const hasFaces=$derived(files.some(f=>f.metric.portrait));
  const rail=$derived(paired && files.length>2);
</script>

{#snippet tools()}
  <div class="lens">
    <Select size="small" placeholder="Лупа" value={String(lensScale)}
      options={[{value:'0',label:'Без лупы'},...[1,2,4].map(z=>({value:String(z),label:'Лупа · '+(z*100)+'%'}))]}
      onChange={v=>{lensScale=Number(v);mapOpen=false;}}/>
  </div>
  <div class="tool large">
    <Button leadingIcon={mdiGrid} size="small" shape="round" color={mapOpen?'primary':'secondary'} variant={mapOpen?'filled':'ghost'} aria-pressed={mapOpen}
      onclick={()=>{mapOpen=!mapOpen;showEyes=false;}}>Карта резкости</Button>
    {#if hasFaces}
      <Button leadingIcon={mdiFaceRecognition} size="small" shape="round" color={showEyes?'primary':'secondary'} variant={showEyes?'filled':'ghost'} aria-pressed={showEyes}
        onclick={()=>{showEyes=!showEyes;mapOpen=false;}}>Лицо и глаза</Button>
    {/if}
  </div>
  <div class="tool compact">
    <IconButton icon={mdiGrid} size="small" shape="round" color={mapOpen?'primary':'secondary'} variant={mapOpen?'filled':'ghost'} aria-pressed={mapOpen}
      aria-label="Карта резкости" onclick={()=>{mapOpen=!mapOpen;showEyes=false;}}/>
    {#if hasFaces}
      <IconButton icon={mdiFaceRecognition} size="small" shape="round" color={showEyes?'primary':'secondary'} variant={showEyes?'filled':'ghost'} aria-pressed={showEyes}
        aria-label="Показать лицо и глаза" onclick={()=>{showEyes=!showEyes;mapOpen=false;}}/>
    {/if}
  </div>
{/snippet}

<div class="bar">
  <div class="modes bg-dark/5" role="group" aria-label="Режим просмотра">
    <Button shape="round" size="small" color={paired?'primary':'secondary'} variant={paired?'filled':'ghost'} aria-pressed={paired} onclick={()=>paired=true}>Попарно</Button>
    <Button shape="round" size="small" color={!paired?'primary':'secondary'} variant={!paired?'filled':'ghost'} aria-pressed={!paired} onclick={()=>paired=false}>Все кадры</Button>
  </div>
  <div class="tools" class:expanded>{@render tools()}</div>
  <div class="reveal">
    <IconButton icon={mdiTuneVariant} aria-label="Инструменты просмотра" size="small" shape="round"
      variant={expanded||mapOpen||showEyes?'filled':'ghost'} aria-expanded={expanded} onclick={()=>expanded=!expanded}/>
  </div>
  <div class="primary">
    <Button size="small" shape="round" leadingIcon={mdiCompare} onclick={compare}>Сравнить<span class="long"> крупно</span></Button>
  </div>
  <div class="mini">
    <IconButton icon={mdiCompare} size="small" shape="round" aria-label="Сравнить крупно" onclick={compare}/>
  </div>
</div>
{#if mapOpen}
  <p class="text-sm text-dark/65 mb-2">Выберите участок для сравнения. Прочерк означает, что в нём мало деталей. Чтобы вернуть лупу, выключите карту.</p>
{/if}
{#if rail}
  <div class="rail">
    <IconButton icon={mdiChevronLeft} aria-label="Предыдущий кадр" size="small" variant="ghost" onclick={()=>cycle(-1)}/>
    <div class="film" bind:this={strip}>
      {#each files as f,i (f.id)}
        <button class:pinned={f===pin} class:peer={f===peer} class:trashed={marked.includes(f.id)}
          title={f.name+' · '+(f.metric.issues.map(t=>names[t]).join(', ')||'Без предупреждений')}
          aria-label={'Кадр №'+(i+1)+' · '+f.metric.score} aria-pressed={f===peer} disabled={f===pin} onclick={()=>selectPeer(f)}>
          <img src={f.src} alt="" onload={e=>measureGrid(e.currentTarget,f.id)}/>
          <span class="film-icon">{#if picks.includes(f)}<Icon icon={mdiStar} size={15}/>{/if}{#if f===pin}<Icon icon={mdiPin} size={14}/>{/if}</span>
          {#if marked.includes(f.id)}<span class="alert">×</span>{:else if f.metric.issues.length}<span class="alert">!</span>{/if}
          <span class="film-score">№{i+1} · {f.metric.score}</span>
        </button>
      {/each}
    </div>
    <IconButton icon={mdiChevronRight} aria-label="Следующий кадр" size="small" variant="ghost" onclick={()=>cycle(1)}/>
  </div>
{/if}
<style>
  .bar,.tools,.modes,.tool,.rail{display:flex;align-items:center}
  .bar{gap:12px;border-block:1px solid color-mix(in srgb,currentColor 10%,transparent);padding:9px 0;margin:12px 0}
  .modes{padding:3px;border-radius:28px}
  .modes :global(button){padding-inline:14px;white-space:nowrap}
  .primary{margin-left:auto;white-space:nowrap}
  .tools{gap:8px}
  .lens{width:150px}
  .compact,.mini,.reveal{display:none}
  .rail > :global(:not(.film)){flex:none}
  .rail{gap:6px;width:100%;justify-content:center;max-width:100%;margin:0 auto 10px}
  .film{min-width:0;flex:0 1 auto; scrollbar-width:thin}
  @container (max-width: 965px){
    .compact{display:flex}.large{display:none}.bar,.tools{gap:6px}
  }
  @container (max-width: 660px){
    .bar{flex-wrap:wrap}.reveal{display:flex;margin-left:auto}.tools{display:none}
    .tools.expanded{display:flex;order:5;width:100%;justify-content:space-between}
    .tools.expanded .large{display:flex}.tools.expanded .compact{display:none}
    .primary{margin:0}.long{display:none}
  }
  @container (max-width: 490px){
    .tools.expanded .large{display:none}.tools.expanded .compact,.mini{display:flex}
    .primary{display:none}.modes :global(button){padding-inline:10px}
    .rail{gap:1px}
  }
  .film {display:flex;gap:8px;overflow-x:auto;padding:1px 0 3px}
  .film button {flex:none;width:82px;height:62px;position:relative;overflow:hidden;border-radius:10px;cursor:pointer;border:2px solid transparent}
  .film button:hover,.film .peer {border-color:var(--immich-ui-primary-500)}
  .film .pinned {border-color:#ffbb37;cursor:default}
  .film .trashed {border-color:var(--immich-ui-danger-500)}
  .film img {height:100%;width:100%;object-fit:cover}
  .film-icon,.film-score,.alert {position:absolute;display:flex;color:white;background:#000b;font-size:12px;line-height:18px;padding:1px 4px;border-radius:5px}
  .film-score {bottom:2px;left:3px}
  .film-icon {top:2px;left:3px;color:#ffd054}
  .film-icon:empty {display:none}
  .alert {right:3px;top:2px;background:#9b3d16;font-weight:bold}
</style>
