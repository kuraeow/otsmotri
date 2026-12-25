<script>
  import '../app.css';
  import SeriesToolbar from '../lib/SeriesToolbar.svelte';
  import Lens from '../lib/Lens.svelte';
  import { fromPreview } from '../lib/regions.js';
  import {
    Select, Checkbox,
    Logo,
    TooltipProvider,
    Button,
    IconButton,
    Icon,
    Modal,
    ModalBody,
    ModalFooter,
    ListButton,
    Badge,
  } from '@immich/ui';
  import {
    mdiStar, mdiPin, mdiHelpCircleOutline,
    mdiContentCopy,
    mdiChevronRight,
    mdiChevronLeft,
    mdiLockOutline,
    mdiTrashCanOutline,
    mdiCompare,
    mdiWhiteBalanceSunny,
    mdiMoonWaningCrescent,
    mdiLightningBoltOutline,
    mdiClose,
    mdiRestore,
    mdiCheck,
    mdiCameraOutline,
    mdiCellphone,
    mdiFolderOutline,
    mdiMagnifyPlusOutline,
    mdiMagnifyMinusOutline,
    mdiImageMultipleOutline,
    mdiShieldCheckOutline,
    mdiFilterVariant,
    mdiCheckAll,
  } from '@mdi/js';
  import { selectionRules, blockedChoice, assetKey, groupKey, onPreview, selectionFor, protectedFile, migrate, revalidate } from '../lib/selection.js';
  import { size, quickSummary, defaults, scopeMatches, sectionOf, matchesKind, candidates, alternative } from '../lib/rules.js';
  let side = $state(false),
    panX = $state(50),
    panY = $state(50),
    drag = null;
  let { data } = $props();
  const owners = $derived(data.owners);
  const live = $derived(!!data.updated);
  const enabled = $derived(live && !data.readonly);

  let binRows = $derived(data.trash ?? []);
  const trashIds = $derived(new Set(binRows.map(f=>f.id)));
  let accepted = $state(false);
  function displayPath(f) {
    return live ? f.path : [owners[f.owner], ...f.path.split('/').slice(1)].join('/');
  }
  let hideCamera = $state(false);
  async function copyPath(file) {
    try {
      await navigator.clipboard.writeText(displayPath(file));
      note = 'Путь скопирован';
    } catch { window.prompt('Путь на NAS',displayPath(file)); }
  }
  function initialResume(){
    if(typeof location==='undefined'||location.hash!=='#quality')return null;
    const asset=new URL(location.href).searchParams.get('resume');
    return asset && data.groups.find(g=>g.quality && g.files.some(f=>assetKey(f)===asset));
  }
  const startingSeries=initialResume();
  let groups = $derived(data.groups),
    chosen = $state(startingSeries?.id ?? 1),
    kind = $state(startingSeries?'resume':typeof location !== 'undefined' && location.hash==='#quality'?'better':'all'),
    pair = $state(''),
    dialog = $state(''),
    mode = $state(typeof location !== 'undefined' && location.hash === '#quality' ? 'quality' : 'duplicates'),
    cleanup = $derived(mode === 'cleanup'),
    quality = $derived(mode === 'quality'),

    busy = $state(false),
    error = $state(''),
    dark = $state(true),
    zoom = $state(1),
    focus = $state(0),
    note = $state(''),
    skipped = $state([]),
    pending = $state([]),
    mobile = $state(false);
  let files = $derived(groups.flatMap((g) => g.files)),
    bin = $derived(live ? binRows : files.filter((f) => f.bin));
  let active = $derived(
    groups.map(g => {
      const files=g.files.filter(f=>!f.bin && !trashIds.has(assetKey(f)));
      return {...g,files,inProgress:!!g.quality && (g.inProgress || files.length<g.files.length || startingSeries?.id===g.id)};
    }).filter((g) => g.category && !g.quality ? g.files.length === 1 : g.files.length > 1),
  );
  const scoped = $derived(active.filter(g =>
    sectionOf(g) === mode && !(hideCamera && !quality && g.cameraOnly) &&
    scopeMatches(g,pair) && !skipped.includes(g.id)
  ));
  const shown = $derived(scoped.filter(g => matchesKind(g,kind)));
  let current = $derived(shown.find((g) => g.id === chosen) ?? shown[0]),
    index = $derived(shown.indexOf(current));
  const unfinished=$derived(active.filter(g=>g.inProgress));
  $effect(()=>{
    const url=new URL(location.href);
    if(quality && kind==='resume' && current)url.searchParams.set('resume',assetKey(current.files[0]));
    else url.searchParams.delete('resume');
    if(url.href!==location.href)history.replaceState(history.state,'',url);
  });
  const storageKey = 'photo-cleaner:selection:v1';
  function readSelection() {
    try {
      const value = JSON.parse(sessionStorage.getItem(storageKey) || '{}');
      if (value && typeof value === 'object' && Object.values(value).every(Array.isArray)) return value;
    } catch {}
    return {};
  }
  function initialSelection() { return migrate(data.groups,readSelection()); }
  let choices = $state(initialSelection());
  $effect(() => {
    const state = JSON.stringify(choices);
    try { sessionStorage.setItem(storageKey, state); } catch {}
  });
  const section = $derived(active.filter(g => sectionOf(g) === mode && !skipped.includes(g.id)));
  const shortlist = $derived(selectionFor(section, choices));
  const pickedAssets = $derived(new Set(files.filter(f=>shortlist.includes(f.id)).map(assetKey)));
  const marked = $derived(current?.files.filter(f=>pickedAssets.has(assetKey(f))).map(f=>f.id) ?? []);
  let cards = $state();
  $effect(() => {
    const group = current, container = cards;
    if (pair==='noExactCamera' || !container || !group || dialog || mobile || !defaults(group).length ||
        choices[groupKey(group)] !== undefined) return;
    const previews = [...container.querySelectorAll('.photo img')];
    const seen = new Set();
    const visible = new Set();
    let stopped = false;
    function check() {
      if (stopped || current !== group || dialog || mobile || document.visibilityState !== 'visible') return;
      for (const img of visible) {
        if (img.complete && img.naturalWidth) seen.add(img);
      }
      const candidates = onPreview(group, choices, seen.size);
      if (candidates.length) choose(candidates, true);
    }
    const observer = new IntersectionObserver(entries => {
      for (const entry of entries) {
        if (entry.intersectionRatio >= 0.25) visible.add(entry.target);
        else visible.delete(entry.target);
      }
      check();
    }, {threshold: 0.25});
    previews.forEach(img => observer.observe(img));
    container.addEventListener('load', check, true);
    document.addEventListener('visibilitychange', check);
    return () => {
      stopped = true;
      observer.disconnect();
      container.removeEventListener('load', check, true);
      document.removeEventListener('visibilitychange', check);
    };
  });
  function forget(keys) {
    const copy = {...choices};
    for (const g of section) {
      const key = groupKey(g);
      if (copy[key]?.some(id=>keys.has(id))) copy[key] = copy[key].filter(id => !keys.has(id));
    }
    choices = copy;
  }
  function exactPeers(group,file) {
    const set = group.exactSets?.find(ids=>ids.includes(assetKey(file)));
    return set ? group.files.filter(f=>f!==file && set.includes(assetKey(f)) && !trashIds.has(assetKey(f))) : [];
  }
  const rules = $derived(selectionRules(groups, trashIds, quality));
  let explainId=$state('');
  function shotLabel(file) {
    const pos=current.files.findIndex(x=>assetKey(x)===assetKey(file));
    return quality && pos>=0 ? '№'+(pos+1)+' · '+file.name : file.name;
  }
  function choose(filesToMark, automatic = false, release = null) {
    const selected = new Set(pickedAssets);
    if (release) selected.delete(assetKey(release));
    for (const f of filesToMark) if (!protectedFile(f)) selected.add(assetKey(f));
    if (rules.some(r=>r.files.every(f=>selected.has(assetKey(f))))) {
      if (!automatic && filesToMark.length===1) explainId=filesToMark[0].id;
      else note = 'Оставьте хотя бы один файл в каждой серии и каждом совпадении.';
      return;
    }
    if (release) forget(new Set([assetKey(release)]));
    explainId='';
    choices[groupKey(current)] = current.files.filter(f=>selected.has(assetKey(f))).map(assetKey);
    if (!automatic) note = '';
  }
  const titles = {duplicates:'Дубликаты',cleanup:'На разбор',quality:'Качество снимков'};
  const qualityNames = {focus:'Мимо фокуса',motion:'Смаз',series:'Серии',portrait:'Лица и глаза'};
  let mapOpen=$state(false), showEyes=$state(false), cell=$state(12), grids=$state({});
  const bestZone=$derived(Math.max(-1,...(current?.files??[]).map(f=>grids[f.id]?.scores[cell]??-1)));
  function measureGrid(img,id) {
    if(!grids[id] && img.naturalWidth) grids[id]=fromPreview(img);
  }
  function switchMode(next) {
    if (!next || mode===next) return;
    mapOpen=false; showEyes=false;
    if (detail) detail.scrollTop = 0;
    mode=next; mobile=false;
    if(next==='quality' || location.hash==='#quality') {
      history.replaceState(history.state,'',location.pathname+location.search+(next==='quality'?'#quality':''));
    }
     kind=next==='quality'?(unfinished.length?'resume':'better'):'all'; pair=''; chosen=0; note='';
  }
  const quick = $derived(quickSummary(active.filter(g=>!skipped.includes(g.id))));
  const quickIds = $derived(quick.rows.flatMap(row=>row.copies.map(f=>f.id)));
  let largeCopy = $state(null);
  function returnToCopies() {
    open('quick');
    requestAnimationFrame(()=>{
      const target=document.getElementById('quick-'+largeCopy?.id);
      target?.focus({preventScroll:true});
      target?.scrollIntoView({block:'nearest'});
    });
  }
  function toggleQuick(id, checked) {
    pending = checked ? [...new Set([...pending,id])] : pending.filter(key=>key!==id);
  }
  function manualDuplicates() {
    close();
    switchMode('duplicates');
    pair='noExactCamera';
    kind='exact';
    chosen=0;
    if(detail) detail.scrollTop=0;
  }
  let list = $derived(files.filter((f) => pending.includes(f.id)));
  const pendingAssets = $derived(new Set(list.map(assetKey)));
  const total = (rows) => size(rows.reduce((a, f) => a + f.size, 0));
  const types = {screen:'Скриншоты',meme:'Мемы',other:'Прочее'};
  const sections = $derived(Object.entries(titles).map(([value,title])=>({
    value,title,count:active.filter(g=>sectionOf(g)===value).length
  })));
  const labels = $derived(cleanup ? {all:'Все',...types} : {all:'Все',exact:'Точные',visual:'Похожие'});
  const seriesOptions = $derived.by(() => {
    if (!quality) return [];
    const filters = {better:'Есть замена',all:'Все серии',focus:qualityNames.focus,
      motion:qualityNames.motion,portrait:qualityNames.portrait};
    const options = Object.entries(filters).map(([value,title]) => ({
      value, label:title+' · '+scoped.filter(g=>matchesKind(g,value)).length
    }));
    if (unfinished.length) options.unshift({
      value:'resume',label:'Продолжить разбор · '+(kind==='resume'?shown.length:unfinished.length)
    });
    return options;
  });
  function changeKind(id) {
    if (!id) return;
    kind = id;
    if (id==='resume') {
      pair='';
      skipped=skipped.filter(k=>!unfinished.some(g=>g.id===k));
    }
    note='';
    if (detail) detail.scrollTop=0;
  }
  const pairs = $derived.by(() => {
    const ids = Object.keys(owners);
    const options = {'':'Все библиотеки'};
    if(quality) return {'':'Все снимки',raw:'Серии RAW'};
    if(cleanup) return {...options,...owners};
    options.noExactCamera='Без точной копии в Camera';
    options.raw='Похожие RAW';options.noRaw='Без похожих RAW';
    options.within='Внутри одной библиотеки';options.across='Между библиотеками';
    for(const id of ids) options['within:'+id]='Внутри · '+owners[id];
    for(const [i,a] of ids.entries()) for(const b of ids.slice(i+1)) options[a+','+b] = owners[a]+' и '+owners[b];
    return options;
  });
  let detail = $state();
  let paneHeight=$state(0), noticeHeight=$state(0), toolsHeight=$state(0);
  function pick(id) {
    if (quality && detail) detail.scrollTop = 0;
    chosen = id;

    note = '';
    mobile = false;
  }
  function step(d) {
    if (shown[index + d]) pick(shown[index + d].id);
  }
  function exclude(f) {
    accepted = false;
    pending = pending.filter(id => id !== f.id);
    if (dialog === 'review') forget(new Set([assetKey(f)]));
  }
  function open(s) {
    accepted = false;
    dialog = s;
    error = '';
  }
  function close() {
    if (!busy) {
      dialog = '';
      error = '';
    }
  }
  function review(ids, mode) {
    pending = [...ids];
    open(mode);
  }
  let compareWith=$state(0);
  let cursor=$state(null), largeCursor=$state(null), lensScale=$state(1);
  let paired=$state(true), pinId=$state(''), peerId=$state(''), strip=$state();
  const picks=$derived(quality && current ? candidates(current.files) : []);
  const pin=$derived(quality && current ? (current.files.find(f=>f.id===pinId) ?? picks[0] ?? current.files[0]) : null);
  const peer=$derived(quality && current ? (current.files.find(f=>f.id===peerId && f!==pin) ??
    flagged.find(f=>f!==pin) ?? current.files.find(f=>f!==pin)) : null);
  const duo=$derived(quality && paired && !!pin && !!peer);
  const visibleFiles=$derived(duo ? [pin,peer] : (current?.files ?? []));
  const numberOf=f=>current.files.indexOf(f)+1;
  function selectPeer(f){
    if(f===pin)return;
    peerId=f.id; cursor=null;
    strip?.querySelectorAll('button')[numberOf(f)-1]?.scrollIntoView({block:'nearest',inline:'nearest'});
  }
  function cycle(d){
    const pool=current.files.filter(f=>f!==pin);
    selectPeer(pool[(pool.indexOf(peer)+d+pool.length)%pool.length]);
  }
  function fix(f){
    if(f!==pin)peerId=pin.id;
    pinId=f.id; paired=true; cursor=null;
  }
  function comparePair(){view(numberOf(peer)-1,true,numberOf(pin)-1)}
  const dialogFiles=$derived(!current ? [] : quality && side ?
    [current.files[compareWith],current.files[focus===compareWith?(focus===0?1:0):focus]] :
    side ? current.files : [current.files[focus]]);
  function nextInDialog(d){
    const pool=current.files.filter((f,i)=>i!==compareWith);
    focus=current.files.indexOf(pool[(pool.indexOf(current.files[focus])+d+pool.length)%pool.length]);
    if(duo && current.files[compareWith]===pin)peerId=current.files[focus].id;
    largeCursor=null;
  }
  function view(i, split = false, other = 0) {
    cursor=largeCursor=null;
    compareWith=other;
    focus = i;
    zoom = 1;
    side = split;
    panX = panY = 50;
    open('view');
  }
  const flagged = $derived(quality && current ? current.files.filter(f =>
    f.metric.issues.length && (kind==='better' ? alternative(current.files,f) : !['focus','motion'].includes(kind) || f.metric.issues.includes(kind))) : []);
  function startDrag(e) {
    if (zoom === 1) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    drag = [e.clientX, e.clientY, panX, panY];
  }
  function moveDrag(e) {
    if (!drag) return;
    const rect = e.currentTarget.getBoundingClientRect();
    panX = Math.min(100, Math.max(0, drag[2] - ((e.clientX - drag[0]) * 100) / (rect.width * (zoom - 1))));
    panY = Math.min(100, Math.max(0, drag[3] - ((e.clientY - drag[1]) * 100) / (rect.height * (zoom - 1))));
  }
  function keep(f) {
    forget(new Set([assetKey(f)]));
    choices[groupKey(current)] ??= [];
    note = '';
  }
  function skip() {
    const next = shown[index + 1] ?? shown[index - 1];
    forget(new Set(current.files.map(assetKey)));
    choices[groupKey(current)] = [];
    skipped = [...skipped, current.id];
    pick(next?.id ?? 0);
  }

  function key(e) {
    if(e.target?.closest?.('input,select,[role=combobox],[role=option],[role=listbox]') || mobile)return;
    const d=e.key==='ArrowRight'?1:e.key==='ArrowLeft'?-1:0;
    if(d && dialog==='view' && side && quality){e.preventDefault();nextInDialog(d);return;}
    if(dialog)return;
    if(d && duo && !e.shiftKey){e.preventDefault();cycle(d);return;}
    if (e.key === 'ArrowRight') step(1);
    if (e.key === 'ArrowLeft') step(-1);
  }
  async function apply(action) {
    if (busy || (live && (!enabled || (action!=='restore' && !accepted)))) return;
    busy = true;
    error = '';
    try {
      let ids = pending, version = data.updated;
      if (enabled && action !== 'restore') {
        const fresh = await (await fetch('/api', {cache:'no-store'})).json();
        if(fresh.readonly || fresh.days!==data.days) throw Error('Проверьте доступ к корзине и обновите страницу.');
        if(fresh.updated!==version){
          ids = revalidate(groups, pending, fresh, trashIds);
          version = fresh.updated;
        }
      }
      const res = await fetch('/api', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Photo-Cleaner':'confirm' },
        body: JSON.stringify({ action, ids, version }),
      });
      const v = await res.json();
      if (!res.ok) throw Error(v.error);
      if (live) {
        if(!Array.isArray(v.trash)) throw Error('Обновите страницу и проверьте корзину.');
        const before=current?.id;
        const touched=new Set(groups.filter(g=>g.quality && g.files.some(f=>pending.includes(f.id))).map(g=>g.id));
        binRows = v.trash;
        for(const key of Object.keys(choices)) {
          if(choices[key].some(id=>trashIds.has(id))) choices[key]=choices[key].filter(id=>!trashIds.has(id));
        }
        dialog=''; accepted=false;
        note=(action==='restore'?'Восстановлено: ':'Перемещено в корзину: ')+pending.length;
        if(quality && action==='review'){
          const remaining=unfinished.filter(g=>touched.has(g.id));
          const stay=remaining.find(g=>g.id===before) ?? remaining[0];
          if(stay){
            chosen=stay.id; kind='resume';pair='';
            note+=' · В серии осталось '+stay.files.length+'. Можно продолжить разбор.';
            if(detail)detail.scrollTop=0;
          } else if(kind==='resume' && !unfinished.length){
            kind='better';note+=' · Разбор серии завершён.';
          }
        }
        return;
      }
      if (action !== 'restore') forget(pendingAssets);
      groups = v;
  
      dialog = '';
      skipped = skipped.filter((id) => !groups.find((g) => g.id === id).files.some((f) => pending.includes(f.id)));
      note =
        (action === 'restore' ? 'Восстановлено файлов: ' : 'В тестовой корзине новых файлов: ') + pending.length;
    } catch (e) {
      error = e.message;
    } finally {
      busy = false;
    }
  }
</script>

<svelte:head><title>Otsmotri · {titles[mode]}</title></svelte:head>
<svelte:window onkeydown={key} />
<TooltipProvider>
  <header class:live class="flex items-center justify-between border-b border-dark/10">
    <div class="brand flex items-center gap-3">
      <Logo variant="icon" size="small" /><span class="text-xl font-semibold tracking-tight">
        Otsmotri
      </span><span class="demo"><Badge color="secondary" size="small" shape="round">{enabled ? 'Immich' : live ? 'Только чтение' : 'Демо'}</Badge></span>
    </div>
    {#if live}
      <nav aria-label="Разделы">
        {#each sections as section}
          {@const selected=section.value===mode}
          <div class:selected>
            <Button size="small" variant="ghost" color={selected?'primary':'secondary'}
              aria-current={selected?'page':undefined} onclick={()=>switchMode(section.value)}>
              {section.title}
              <span class="section-count">{section.count}</span>
            </Button>
          </div>
        {/each}
      </nav>
    {/if}
    <div class="flex items-center gap-2">
      <IconButton
        icon={dark ? mdiWhiteBalanceSunny : mdiMoonWaningCrescent}
        variant="ghost"
        color="secondary"
        shape="round"
        aria-label="Сменить тему"
        onclick={() => {
          dark = !dark;
          document.documentElement.classList.toggle('dark', dark);
        }}
      />
      <Button
        variant="ghost"
        color="secondary"
        leadingIcon={mdiTrashCanOutline}
        shape="round"
        onclick={() => open('bin')}
      >
        Корзина · {bin.length}
      </Button>
      {#if !quality}<div class="quick-full">
        <Button
          shape="round"
          leadingIcon={mdiLightningBoltOutline}
          onclick={() => review(quickIds,'quick')}
        >
          Быстрая очистка
        </Button>
      </div>
      <div class="quick-small">
        <IconButton
          icon={mdiLightningBoltOutline}
          aria-label="Быстрая очистка"
          shape="round"
          onclick={() => review(quickIds,'quick')}
        />
      </div>
    {/if}</div>
  </header>
  <div class="shell">
    <aside class:mobile class="border-r border-dark/10">
      <div class="px-5 pt-5 pb-3">
        <div class="flex items-center justify-between gap-2">
          <div class="narrow">
            <IconButton
              aria-label="Закрыть список"
              variant="ghost"
              icon={mdiClose}
              onclick={() => (mobile = false)}
            />
          </div>
          {#if quality}
            <div class="min-w-0 flex-1">
              <Select options={seriesOptions} value={kind} onChange={changeKind} placeholder="Фильтр серий" size="small" />
            </div>
          {:else}
            <h1 class="text-sm font-medium text-dark/70">{cleanup?'Файлов':'Совпадений'} · {shown.length}</h1>
          {/if}
          <IconButton
            icon={mdiFilterVariant}
            size="small"
            color={pair ? 'primary' : 'secondary'}
            variant={pair ? 'outline' : 'ghost'}
            aria-label={quality?"Фильтр RAW":"Фильтр библиотек"}
            onclick={() => open('filter')}
          />
        </div>
        {#if !quality}
          <div class="mt-3 flex flex-wrap gap-1">
            {#each Object.entries(labels) as [id, label]}
              <Button size="small" shape="round"
                variant={kind === id ? 'filled' : 'ghost'}
                color={kind === id ? 'primary' : 'secondary'}
                class="px-3" onclick={() => changeKind(id)}>
                {label}
              </Button>
            {/each}
          </div>
        {/if}
        {#if hideCamera && mode==="duplicates"}<div class="mt-3"><Badge onClose={()=>hideCamera=false}>Скрыты пары Camera</Badge></div>{/if}
        {#if pair}<div class="mt-3">
            <Badge
              onClose={() => {
                pair = '';
            
              }}
            >
              {pairs[pair]}
            </Badge>
          </div>{/if}
      </div>
      <div class="list overflow-y-auto px-2">
        {#each shown as g}
          <ListButton
            selected={current?.id === g.id}
            selectedIcon={false}
            class="group-row mb-1 justify-start gap-3 rounded-xl p-2 text-left"
            onclick={() => pick(g.id)}
          >
            <img class="size-16 shrink-0 rounded-lg object-cover" loading="lazy" src={g.files[0].src} alt="" />
            <span class="flex flex-1 flex-col gap-1 min-w-0">
              <span class="text-sm font-medium">{g.date}</span><span class="text-xs text-dark/65 truncate">
                {g.quality ? (g.inProgress?'Продолжить · ':'Серия · ')+g.files[0].metric.time : g.category ? types[g.category]+' · '+owners[g.files[0].owner] : (g.raw ? 'RAW · ' : '') + [...new Set(g.files.map((f) => owners[f.owner]))].join(' · ')}
              </span>
            </span>
            <span class="mr-2 text-sm text-dark/60">{g.files.some(f=>pickedAssets.has(assetKey(f))) ? '✓' : g.category ? '' : g.files.length}</span>
          </ListButton>
        {:else}<p class="p-4 text-sm">По этим фильтрам ничего не найдено.</p>{/each}
      </div>
      {#if skipped.length}<Button
          variant="ghost"
          onclick={() => {
            skipped = [];
        
          }}
        >
          Вернуть пропущенные ({skipped.length})
        </Button>{/if}
      <div class="border-t border-dark/10 p-4 text-xs text-dark/65 flex items-center gap-2">
        <Icon icon={mdiShieldCheckOutline} size={18} />{live ? 'Immich · '+new Date(data.updated).toLocaleTimeString('ru-RU') : 'Только тестовые файлы'}
      </div>
    </aside>
    <main bind:this={detail} bind:clientHeight={paneHeight} class="overflow-auto">
      <div class="flow-root" bind:clientHeight={noticeHeight}>
      <div class="narrow mb-2">
        <div class="flex gap-2 items-center">
          <Button variant="ghost" leadingIcon={mdiImageMultipleOutline} onclick={() => (mobile = true)}>Список ({shown.length})</Button>
        </div>
      </div>
      {#if note}<div
          role="status"
          class="mb-4 flex justify-between items-center rounded-xl bg-primary/10 px-4 py-2 text-sm"
        >
          {note}<IconButton
            icon={mdiClose}
            variant="ghost"
            size="small"
            aria-label="Скрыть"
            onclick={() => (note = '')}
          />
        </div>{/if}
      </div>
      {#if current}
        <div class="flow-root" bind:clientHeight={toolsHeight}>
        <div class="heading" class:quality-head={quality}>
          <div class="heading-title">
            <h2 class="text-2xl font-medium">{current.date}</h2>
            {#if quality}
              <button class="candidate-count text-[#805900] dark:text-[#ffd054]" onclick={()=>open('guide')} title="Как выбираются кандидаты">
                <Icon icon={mdiStar} size={17}/> {picks.length?'Кандидаты · '+picks.length:'Нет лидера'}
              </button>
            {:else}
              <Badge shape="round" color={current.exact ? 'primary' : 'warning'} size="small">
                {current.category ? types[current.category] : current.exact ? 'Байт в байт' : current.exactSets?.length ? 'Похожие и точные копии' : current.raw ? 'Похожие RAW' : 'Визуально похожи'}
              </Badge>
            {/if}
          </div>
          <p class="subheading text-sm text-dark/60">
            Файлов: {current.files.length} · {total(current.files)} · {quality ? (current.files[0].metric.ranking?'Лицо и глаза · '+(current.files[0].metric.ranking==='original'?'оригиналы':'превью'):'Общая резкость · превью') : current.category ? current.reason+' · Проверьте вручную' : current.raw ? 'Возможна серия кадров. Сравните фокус и движение.' : current.exact
              ? 'Содержимое совпадает' : 'Проверьте детали и разрешение'}
          </p>
          <div class="pager">
            {#if quality}<IconButton icon={mdiHelpCircleOutline} size="small" variant="ghost" color="secondary" aria-label="Как сравнивать кадры" onclick={()=>open('guide')}/>{/if}
            <IconButton
              variant="ghost"
              shape="round"
              color="secondary"
              icon={mdiChevronLeft}
              aria-label={quality ? 'Назад' : cleanup ? 'Предыдущий файл' : 'Предыдущий дубликат'}
              disabled={!index}
              onclick={() => step(-1)}
            /><span class="text-sm tabular-nums">{#if quality}<span class="series-label">Серия&nbsp;</span>{/if}{index + 1} из {shown.length}</span><IconButton
              variant="ghost"
              shape="round"
              color="secondary"
              icon={mdiChevronRight}
              aria-label={quality ? 'Вперёд' : cleanup ? 'Следующий файл' : 'Следующий дубликат'}
              disabled={index === shown.length - 1}
              onclick={() => step(1)}
            />
          </div>
        </div>
        {#if quality}
          {#key current.id}
            <SeriesToolbar files={current.files} names={qualityNames} {picks} {pin} {peer} {marked}
              bind:paired bind:lensScale bind:mapOpen bind:showEyes bind:strip {cycle} {selectPeer} {measureGrid}
              compare={()=>duo?comparePair():view(0,true)}/>
          {/key}
        {:else}
          <div class="lens-picker mt-3">
            <Select size="small" placeholder="Лупа" value={String(lensScale)}
              options={[{value:'0',label:'Без лупы'},...[1,2,4].map(z=>({value:String(z),label:'Лупа · '+(z*100)+'%'}))]}
              onChange={v=>{lensScale=Number(v);cursor=null;}}/>
          </div>
        {/if}
        </div>
        {#key current.id}<div bind:this={cards} class="cards" class:duo
          style:--room={Math.floor(paneHeight-noticeHeight-toolsHeight)+'px'} style:--cols={Math.min(3,visibleFiles.length)}>
            {#each visibleFiles as f (f.id)}
              {@const i=current.files.indexOf(f)}
              {@const locked = protectedFile(f)}
              {@const grid=grids[f.id]}
              {@const remove = marked.includes(f.id)}
              {@const block = blockedChoice(rules,pickedAssets,f)}
              <article class="overflow-hidden rounded-xl border border-dark/15" class:remove class:quality-card={quality}>
                <div class="card-top flex items-center justify-between px-4">
                  <div class="flex items-center gap-2 font-medium {f.locked ? 'text-[#805900] dark:text-[#ffd054]' : ''}">
                    <Icon icon={f.locked ? mdiCameraOutline : mdiCellphone} size={20} />{owners[f.owner]}
                  </div>
                  {#if quality && picks.includes(f)}
                    <span class="star-label"><Icon icon={mdiStar} size={16}/>Кандидат</span>
                  {/if}
                  {#if quality && f===pin}<span class="flex gap-1 items-center text-sm text-primary"><Icon icon={mdiPin} size={16}/>№{i+1}</span>
                  {:else if quality}<Button size="small" shape="round" variant="ghost" leadingIcon={mdiPin} onclick={()=>fix(f)}>Закрепить</Button>
                  {:else if f.cameraOnly}<span class="text-xs text-dark/60">Выбор вручную</span>{/if}
                  {#if locked}<span class="flex items-center gap-1 text-xs text-primary">
                      <Icon icon={mdiLockOutline} size={15} />Оригинал
                    </span>{/if}
                </div>
                <div class="photo-frame">
                <div class="clip-lens">
                <Lens bind:cursor scale={lensScale} disabled={!!dialog || (quality && mapOpen)}>
                <button
                  class="photo relative w-full block bg-black"
                  onclick={() => view(i)}
                  aria-label={'Увеличить ' + f.name}
                >
                  <img src={f.src} class="w-full h-full object-contain" alt={f.name} onload={(e)=>{if(quality) measureGrid(e.currentTarget,f.id)}} />
                  <span class="absolute right-2 top-2 bg-black/50 text-white rounded-full p-2">
                    <Icon icon={mdiMagnifyPlusOutline} size={19} />
                  </span>
                </button>
                </Lens>
                </div>
                {#if quality && grid && (mapOpen || (showEyes && f.metric.portrait))}
                <div class="overlay-frame" style:--ratio={grid.ratio}>
                {#if showEyes && f.metric.portrait}
                  {@const portrait=f.metric.portrait}
                  {@const box=portrait.box}
                  <div aria-hidden="true" class="absolute inset-0 m-auto pointer-events-none photo-bounds">
                    <div class="face-region" style:left={100*box[0]+'%'} style:top={100*box[1]+'%'}
                      style:width={100*(box[2]-box[0])+'%'} style:height={100*(box[3]-box[1])+'%'}></div>
                    {#each portrait.points as point}
                      <div class="eye-region" style:left={100*point[0]+'%'} style:top={100*point[1]+'%'}
                        style:width={31*(box[2]-box[0])+'%'}></div>
                    {/each}
                  </div>
                {/if}
                {#if quality && mapOpen && grid}
                  <div class="zones photo-bounds">
                    {#each grid.scores as score, n}
                      <button aria-label={'Участок '+(n+1)+' · '+(score??'мало деталей')} aria-pressed={cell===n}
                        onclick={()=>cell=n} class:selected={cell===n}
                        style:background={score==null?'transparent':'hsla('+score*1.45+',75%,42%,0.25)'}>
                        <span>{score??'—'}</span>
                      </button>
                    {/each}
                  </div>
                {/if}
                </div>
                {/if}
                </div>
                  <div class="decision">
                    {#if locked}<div class="locked"><Icon icon={mdiLockOutline} size={17} />Всегда оставляем</div>
                    {:else}<div class="choice">
                        <Button
                          fullWidth
                          size="small"
                          shape="round"
                          color={remove ? 'secondary' : 'success'}
                          variant={remove ? 'ghost' : 'outline'}
                          leadingIcon={remove ? undefined : mdiCheck}
                          aria-pressed={!remove}
                          onclick={() => keep(f)}
                        >
                          Оставить
                        </Button>
                        <Button
                          fullWidth
                          size="small"
                          shape="round"
                          color={remove ? 'danger' : 'secondary'}
                          variant={remove ? 'outline' : 'ghost'}
                          leadingIcon={mdiTrashCanOutline}
                          aria-pressed={remove}
                          aria-expanded={block ? explainId===f.id : undefined}
                          onclick={() => { if(block) explainId=explainId===f.id?'':f.id; else if(!remove) choose([f]); }}
                        >
                          {block?'В корзину…':'В корзину'}
                        </Button>
                      </div>
                      {#if block}
                        <div class="mt-2 rounded-xl bg-dark/5 p-3 text-sm" role="status">
                          {#if !block.others.length}
                            Это последний доступный файл. Другие кадры из этого совпадения уже в корзине.
                          {:else}
                            {#if block.type==='series'}В серии должен остаться хотя бы один кадр.
                            {:else if block.type==='exact'}Нужно сохранить одну точную копию.
                            {:else}Оставьте один файл в совпадении из «Дубликатов».{/if}
                            {#if block.others.length===1}
                              <p class="mt-1 break-all">Уже отмечен в корзину {shotLabel(block.others[0])}.</p>
                            {/if}
                            {#if explainId===f.id}
                              <p class="mt-2 text-dark/75">Чтобы отметить {shotLabel(f)}, снимите отметку с другого файла.</p>
                              {#if block.others.length>1}
                                <div class="flex flex-wrap gap-1 mt-1">
                                  {#each block.others as other}
                                    <Button size="small" variant="ghost" onclick={()=>{keep(other);explainId='';}}>Оставить {shotLabel(other)}</Button>
                                  {/each}
                                </div>
                              {/if}
                            {/if}
                            {#if block.swap}
                              {@const pos=current.files.findIndex(x=>assetKey(x)===assetKey(block.swap))}
                              <div class="flex flex-wrap gap-1 mt-2">
                                {#if quality && pos>=0}
                                  <Button size="small" variant="ghost" leadingIcon={mdiCompare} onclick={()=>view(i,true,pos)}>Сравнить с №{pos+1}</Button>
                                {/if}
                                <Button size="small" variant="outline" shape="round" onclick={()=>choose([f],false,block.swap)}>
                                  Оставить {quality && pos>=0?'№'+(pos+1):block.swap.name}, в корзину {quality?'№'+(i+1):f.name}
                                </Button>
                              </div>
                            {:else if block.others.length===1}
                              <Button size="small" variant="ghost" onclick={()=>keep(block.others[0])}>Снять отметку с {shotLabel(block.others[0])}</Button>
                            {/if}
                          {/if}
                        </div>
                      {/if}{/if}
                  </div>
                <div class="p-4 pt-1">
                  <div class="font-medium truncate">{quality && current.quality==='series' ? '№'+(i+1)+' · ' : ''}{f.name}</div>
                  <div class="text-sm text-dark/65 mt-1">{f.dim} · {size(f.size)}</div>
                  {#if quality}
                    {@const m=f.metric}
                    {#if mapOpen && grid}
                      <div class="mt-2 flex flex-wrap gap-2 text-sm font-medium text-primary">
                        Участок №{cell+1} · {grid.scores[cell]??'мало деталей'}
                        {#if current.files.length>1 && grid.scores[cell]===bestZone} · Максимум участка{/if}
                        <Button variant="ghost" size="small" onclick={()=>view(i)}>Увеличить</Button>
                      </div>
                    {/if}
                    <div class="mt-3 rounded-xl bg-dark/5 p-3 text-sm">
                      <div class="flex flex-wrap justify-between gap-1 font-medium">
                        <span>{m.ranking?'Портрет':'Общая резкость'} · {m.score}/100</span>
                        {#if duo && f===peer && m.score!==pin.metric.score}
                          <span class="text-primary">{m.score>pin.metric.score?'+':''}{m.score-pin.metric.score} к №{numberOf(pin)}</span>
                        {/if}
                      </div>
                      <div class="my-2 h-1 rounded-full bg-dark/10"><div class="h-full rounded-full bg-primary" style:width={m.score+'%'}></div></div>
                      <div class="text-xs text-dark/70">{m.time} · Центр {m.center || '—'} · Края {m.edge || '—'}</div>
                      {#if m.portrait}
                        {@const p=m.portrait}
                        <div class="mt-3 border-t border-dark/10 pt-2">
                          <div class="flex justify-between flex-wrap gap-1 text-xs font-medium text-primary">
                            <span>{p.count>1?'Крупнейшее лицо':'Лицо и глаза'}</span>
                            <span>{p.source==='original'?'Оригинал':'Превью'}</span>
                          </div>
                          <div class="mt-2 flex justify-between gap-2 tabular-nums">
                            <span>Лицо <b>{p.face}</b></span>
                            <span>Глаза <b>{p.eyes[0]} · {p.eyes[1]}</b></span>
                          </div>
                        </div>
                      {/if}
                      {#if m.issues.includes('focus')}<p class="mt-2 text-warning">{m.softEyes?'Проверьте резкость глаз. Возможен промах фокуса.':m.edge>=m.center+17?'Края резче центра. Проверьте фокус.':'Мало резких деталей в центре. Возможен промах фокуса.'}</p>{/if}
                      {#if m.issues.includes('motion')}<p class="mt-2 text-warning">Контуры размыты сильнее в одном направлении. Возможен смаз.</p>{/if}
                      {#if locked}<p class="mt-2">Оригинал защищён в совпадении с телефоном.</p>{/if}
                    </div>
                    {@const replacement=alternative(current.files,f)}
                    {#if !duo && replacement}
                      {@const peer=current.files.indexOf(replacement)}
                      <Button size="small" variant="ghost" leadingIcon={mdiCompare} onclick={()=>view(i,true,peer)}>Сравнить с №{peer+1} · {replacement.metric.score}/100</Button>
                    {:else if !duo && i>0}<Button size="small" variant="ghost" leadingIcon={mdiCompare} onclick={()=>view(i,true)}>Сравнить с первым</Button>{/if}
                  {/if}
                  {#if exactPeers(current,f).length}
                    <p class="mt-2 text-sm text-primary">Байт в байт · {exactPeers(current,f).map(x=>owners[x.owner]+' / '+x.name).join(', ')}</p>
                  {/if}
                  <div class="flex items-center gap-2 mt-3 text-xs text-dark/65 break-all">
                    <Icon icon={mdiFolderOutline} size={17} /><span class="flex-1">{displayPath(f).slice(0, -f.name.length - 1)}</span>
                    {#if live}<IconButton icon={mdiContentCopy} variant="ghost" size="small" aria-label={'Скопировать путь '+f.name} onclick={()=>copyPath(f)}/>{/if}
                  </div>

                </div>
              </article>
            {/each}
          </div>{/key}
        {#if !quality}<div class="flex items-center justify-between flex-wrap gap-3 mt-5">
          {#if current.files.length>1}<Button shape="round" leadingIcon={mdiCompare} variant="outline" onclick={() => duo ? comparePair() : view(0,true)}>
            Сравнить крупно
          </Button>{:else}<Button shape="round" variant="outline" onclick={()=>view(0)}>Увеличить</Button>{/if}
          {#if !quality && current.cameraOnly}<Button shape="round" variant="ghost" onclick={()=>hideCamera=true}>Скрыть пары Camera</Button>{/if}
          {#if !cleanup && defaults(current).length && marked.length < defaults(current).length}<Button
              shape="round"
              variant="ghost"
              leadingIcon={mdiCheckAll}
              onclick={() => choose(current.files)}
            >
              Оставить только защищённые
            </Button>{/if}
        </div>{/if}
        <div class="summary border-t border-dark/10">
          <div>
            <p class="font-medium">
              {titles[mode]} · выбрано {shortlist.length} · {total(files.filter(f=>shortlist.includes(f.id)))}
            </p>
            <p class="text-sm text-dark/60 mt-1">
              {quality ? 'Оставьте хотя бы один кадр серии.' : defaults(current).length && marked.length ? 'Camera остаётся. Выбрано здесь: '+marked.length+'. «Оставить» снимает отметку.' : current.cameraOnly ? 'Выберите вручную. Один файл Camera должен остаться.' : current.files.every(f => f.locked) ? 'Все оригиналы защищены' : 'В этом совпадении выбрано: '+marked.length}
            </p>
          </div>
          <div class="flex gap-2">
            <Button variant="ghost" color="secondary" shape="round" onclick={skip}>Пропустить</Button>
            <Button shape="round" disabled={!shortlist.length} onclick={() => review(shortlist, 'review')}>
              Подтвердить выбор ({shortlist.length})
            </Button>
          </div>
        </div>
      {:else}<div class="py-20 text-center">
          <h2 class="text-xl mb-5">{quality?'Нет серий по выбранному фильтру':'Нет файлов для сравнения'}</h2>
          {#if shortlist.length}<Button shape="round" onclick={() => review(shortlist, 'review')}>Подтвердить выбор ({shortlist.length})</Button>{/if}
          <div class="flex justify-center">
            <Button
              onclick={() => {
                pair = '';
                hideCamera=false; kind = 'all';
                skipped = [];
            
              }}
            >
              Показать все оставшиеся
            </Button>
          </div>
        </div>{/if}
    </main>
  </div>
  {#if dialog === 'guide'}
    <Modal title="Как сравнивать кадры" size="small" icon={mdiHelpCircleOutline} onClose={close}>
      <ModalBody>
        <div class="space-y-4 text-sm leading-relaxed">
          <p><b>★ Кандидаты.</b> Среди кадров без предупреждений отмечаем лучший по резкости и все в пределах трёх баллов от него. Если предупреждения есть у всех, звёзд нет.</p>
          <p><b>Попарно.</b> Слева закреплён ориентир. Выберите миниатюру для сравнения справа. «Закрепить» меняет ориентир. Отметки корзины меняются только вручную.</p>
          <p><b>Лупа.</b> Наведите курсор или удерживайте палец на снимке. 100% соответствует пикселям превью. Карта резкости временно отключает лупу.</p>
          <p><b>Лицо и глаза.</b> Разметка показывает одно оценённое лицо. На групповых снимках проверьте остальных людей вручную.</p>
          <p><b>← →</b> Листать кадры в паре. <b>Shift + ← →</b> Переключать серии.</p>
        </div>
      </ModalBody>
    </Modal>
  {:else if dialog === 'filter'}
    <Modal title="Фильтры" size="small" icon={mdiFilterVariant} onClose={close}>
      <ModalBody>
        {#if mode==="duplicates"}<ListButton selected={hideCamera} onclick={()=>{ hideCamera=!hideCamera;close(); }}>Скрыть совпадения только из Camera</ListButton>{/if}
        {#each Object.entries(pairs) as [id, label]}<ListButton
            selected={pair === id}
            onclick={() => {
              pair = id;
              if (id==='noExactCamera') kind='exact';
          
              close();
            }}
          >
            {label}
          </ListButton>{/each}
      </ModalBody>
    </Modal>
  {:else if dialog === 'view' && current}
    <Modal
      title={side ? (quality?'Сравнение резкости':'Сравнение копий') : current.files[focus].name}
      icon={mdiCompare}
      size="full"
      onClose={close}
    >
      <ModalBody>
        <div class="flex flex-col gap-3 items-center">
          <div class="flex items-center gap-3">
            <IconButton
              icon={mdiMagnifyMinusOutline}
              disabled={zoom <= 1}
              variant="ghost"
              aria-label="Уменьшить"
              onclick={() => zoom--}
            />{zoom * 100}%<IconButton
              icon={mdiMagnifyPlusOutline}
              disabled={zoom >= 4}
              variant="ghost"
              aria-label="Увеличить"
              onclick={() => zoom++}
            />
          </div>
          {#if quality && side && current.files.length>2}
            <div class="flex gap-2 items-center text-sm">
              <IconButton size="small" icon={mdiChevronLeft} aria-label="Предыдущий кадр пары" onclick={()=>nextInDialog(-1)}/>
              Закреплён №{compareWith+1} · сравнение с №{current.files.indexOf(dialogFiles[1])+1}
              <IconButton size="small" icon={mdiChevronRight} aria-label="Следующий кадр пары" onclick={()=>nextInDialog(1)}/>
            </div>
          {/if}
          <div class="flex w-full gap-2">
            {#each dialogFiles as f (f.id)}
              {@const i=current.files.indexOf(f)}
                <div class="flex-1 min-w-0">
                  <div class="text-sm pb-2 text-center truncate">{quality ? '№'+(i+1)+' · '+f.name+' · '+f.metric.score+'/100' : owners[f.owner]+' · '+f.dim}</div>
                  <div
                    role="group"
                    aria-label={'Область сравнения ' + owners[f.owner]}
                    class="overflow-hidden flex items-center bg-black h-[53dvh] touch-none select-none"
                    style:cursor={zoom > 1 ? 'grab' : 'default'}
                    onpointerdown={startDrag}
                    onpointermove={moveDrag}
                    onlostpointercapture={() => (drag = null)}
                  >
                    <Lens bind:cursor={largeCursor} scale={lensScale} disabled={zoom!==1}>
                    <img
                      src={f.src}
                      alt={f.name}
                      draggable="false"
                      class="w-full h-full object-contain pointer-events-none"
                      style:transform={'scale(' + zoom + ')'}
                      style:transform-origin={panX + '% ' + panY + '%'}
                    />
                    </Lens>
                  </div>
                </div>
            {/each}
          </div>
          <div class="flex flex-wrap gap-1 justify-center max-h-32 overflow-y-auto">
            {#if current.files.length>1}<Button size="small" variant={side ? 'outline' : 'ghost'} onclick={() => (side = true)}>
              Рядом
            </Button>{/if}{#each current.files as f, i}<Button
                size="small"
                variant={!side && focus === i ? 'outline' : 'ghost'}
                onclick={() => {
                  side = false;
                  focus = i;
                }}
              >
                {quality ? (i+1)+' · '+f.metric.score : owners[f.owner]}
              </Button>{/each}
          </div>
          <p class="text-xs text-dark/65">
            {zoom > 1
              ? 'Перетаскивайте снимок, чтобы рассмотреть детали'
              : 'Увеличьте снимки для сравнения деталей'}
          </p>
        </div>
      </ModalBody>
    </Modal>
  {:else if dialog === 'quick'}
    <Modal title="Быстрая очистка" size="large" icon={mdiLightningBoltOutline} onClose={close}>
      <ModalBody>
        <div class="space-y-3 text-sm">
          <p class="text-dark/75">В корзину попадут только точные копии. Оригиналы останутся в <strong class="text-[#805900] dark:text-[#ffd054]">Camera</strong>.</p>
          {#if quick.manual || quick.cameraOnly}
            <details class="quick-exclusions text-dark/70">
              <summary class="flex items-center gap-1 cursor-pointer w-fit rounded-md hover:text-primary focus-visible:outline-primary">
                <Icon icon={mdiChevronRight} size={17}/>Вне очистки · {quick.manual+quick.cameraOnly}
              </summary>
              <div class="ml-2 mt-2 border-l border-dark/15 pl-3 space-y-1">
                {#if quick.manual}
                  <button class="text-primary hover:underline text-left" onclick={manualDuplicates}>
                    Без точной копии в Camera · {quick.manual} →
                  </button>
                {/if}
                {#if quick.cameraOnly}<p>Только в Camera · {quick.cameraOnly}</p>{/if}
              </div>
            </details>
          {/if}
          {#if quick.rows.length}
            <div class="flex items-center justify-between gap-2">
              <span class="font-medium">Совпадений · {quick.rows.length}</span>
              <Button size="small" variant="ghost" onclick={()=>pending=pending.length?[]:[...quickIds]}>
                {pending.length?'Снять все отметки':'Выбрать все'}
              </Button>
            </div>
            <div class="divide-y divide-dark/10 border-y border-dark/10">
              {#each quick.rows as row}
                {@const original=row.originals[0]}
                <div class="flex gap-3 py-3">
                  <button id={'quick-'+original.id} class="shrink-0 self-start rounded-lg overflow-hidden relative" aria-label={'Увеличить '+original.name}
                    onclick={()=>{largeCopy=original;open('quickPreview')}}>
                    <img class="size-20 object-cover" loading="lazy" src={original.src} alt={original.name}/>
                    <span class="absolute bottom-1 right-1 rounded-full p-1 bg-black/60 text-white"><Icon icon={mdiMagnifyPlusOutline} size={15}/></span>
                  </button>
                  <div class="min-w-0 flex-1 space-y-1">
                    {#each row.originals as f}
                      <div class="flex flex-wrap items-center gap-x-2 text-xs">
                        <span class="flex items-center gap-1 font-medium text-[#805900] dark:text-[#ffd054]"><Icon icon={mdiCameraOutline} size={16}/>Camera</span>
                        <span class="break-all" title={displayPath(f)}>{f.name}</span>
                        <span class="text-dark/60">{size(f.size)}</span>
                      </div>
                    {/each}
                    {#each row.copies as f}
                      {@const checked=pending.includes(f.id)}
                      <div class="flex items-center gap-2 py-1">
                        <Checkbox checked={checked} aria-label={'В корзину · '+owners[f.owner]+' · '+f.name}
                          onCheckedChange={(value)=>toggleQuick(f.id,value)}/>
                        <button class="flex flex-1 min-w-0 text-left items-center flex-wrap gap-x-2 gap-y-1" title={displayPath(f)}
                          onclick={()=>toggleQuick(f.id,!checked)}>
                          <span class="font-medium">{owners[f.owner]}</span>
                          <span class="break-all text-xs text-dark/65">{f.name}</span>
                          <span class={'ml-auto text-xs flex gap-1 items-center rounded-full px-2 py-1 '+(checked?'text-danger bg-danger/10':'text-dark/65 bg-dark/5')}>
                            <Icon icon={checked?mdiTrashCanOutline:mdiCheck} size={14}/>{checked?'В корзину':'Оставить'}
                          </span>
                        </button>
                      </div>
                    {/each}
                  </div>
                </div>
              {/each}
            </div>
          {:else}
            <p class="py-6 text-center">Нет точных копий Camera для очистки.</p>
          {/if}
        </div>
      </ModalBody>
      <ModalFooter>
        <div class="flex items-center flex-wrap gap-2 w-full justify-end">
          <span class="mr-auto text-sm" aria-live="polite">{total(list)}</span>
          <Button variant="ghost" onclick={close}>Отмена</Button>
          <Button disabled={!pending.length} onclick={()=>open('batch')}>Подтвердить выбор ({pending.length})</Button>
        </div>
      </ModalFooter>
    </Modal>
  {:else if dialog==='quickPreview' && largeCopy}
    <Modal title={largeCopy.name} size="full" onClose={returnToCopies}>
      <ModalBody>
        <img src={largeCopy.src} alt={largeCopy.name} class="mx-auto max-h-[72dvh] object-contain"/>
        <p class="mt-2 text-center text-sm break-all">{displayPath(largeCopy)}</p>
      </ModalBody>
      <ModalFooter><Button onclick={returnToCopies}>К списку</Button></ModalFooter>
    </Modal>
  {:else if ['review', 'batch', 'bin'].includes(dialog)}
    {@const trash = dialog === 'bin'}
    {@const items = trash ? bin : list}
    <Modal
      title={trash ? (enabled ? 'Корзина · Otsmotri' : live ? 'Корзина недоступна' : 'Тестовая корзина') : dialog === 'batch' ? 'Быстрая очистка' : titles[mode]+' · подтверждение'}
      icon={mdiTrashCanOutline}
      onClose={close}
    >
      <ModalBody>
        <p class="mb-4 text-sm">
          {items.length ? 'Файлов: ' + items.length + ' · ' + total(items) : 'В корзине пока нет файлов.'}
          {enabled ? (items.length && items.every(f=>f.cameraOnly || f.nas) ? 'Файлы Camera можно вернуть на исходное место.' : trash ? 'Здесь только файлы из Otsmotri. Срок хранения телефонных копий в Immich — '+data.days+' дней.' : 'Телефонные копии исчезнут из личных лент. Корзина Immich хранит их '+data.days+' дней, если её не очистят раньше.') : live ? 'Режим просмотра. Файлы останутся на месте.' : trash ? '' : 'Перемещение затронет только тестовые копии.'}
        </p>
        {#if items.some(f=>f.cameraOnly || f.nas)}
          <p class="mb-3 text-sm text-warning">Camera · Выбранные файлы хранятся в отдельной корзине NAS без автоматической очистки. Восстановление доступно здесь.</p>
        {/if}
        {#if dialog==='review'}
          <div class="mb-3 flex flex-wrap gap-2 items-center justify-between">
            <span class="text-sm">Все отметки раздела, включая скрытые фильтром</span>
            <Button size="small" variant="ghost" disabled={busy || !items.length} onclick={()=>{forget(pendingAssets); close();}}>Снять все отметки</Button>
          </div>
        {/if}
        <div class="max-h-[48dvh] overflow-auto">
          {#each items as f}
            {@const group = groups.find((g) => g.files.some((x) => x.id === f.id))}
            <div class="flex items-center gap-3 py-3 border-b border-dark/10">
              <img loading="lazy" class="size-14 object-cover rounded-lg" src={f.src} alt="" />
              <div class="flex-1 min-w-0">
                <p class="font-medium text-sm">{owners[f.owner]} · {f.name}</p>
                <p class="text-xs text-dark/65 break-all">{displayPath(f)}</p>
                {#if enabled}<p class="text-xs mt-1 font-medium">{f.nas || f.cameraOnly ? 'Корзина NAS · Camera' : 'Корзина Immich · '+owners[f.owner]}</p>{/if}
                {#if f.favorite || f.livePhoto}<p class="text-sm text-warning">{f.favorite?'Избранное · ':''}{f.livePhoto?'Live Photo · проверьте видеочасть':''}</p>{/if}
                {#if trash && f.deleted}<p class="text-xs">В корзине с {new Date(f.deleted).toLocaleDateString('ru-RU')}</p>{/if}
                {#if !trash && (group.category || group.quality)}<p class="text-sm text-warning">Возможен единственный экземпляр</p>{/if}
                {#if !trash && !group.quality && !group.category && !group.exact && !exactPeers(group,f).some(x=>!pendingAssets.has(assetKey(x)))}
                  <p class="text-sm text-warning">Останется визуально похожий файл. Содержимое отличается.</p>
                {/if}
                {#if !trash && !group.category}<p class="text-xs mt-1 text-primary">
                    Остаётся: {group.files
                      .filter((x) => !x.bin && !trashIds.has(x.assetId) && !pendingAssets.has(assetKey(x)))
                      .map((x) => group.quality ? x.name : owners[x.owner])
                      .join(', ')}
                  </p>{/if}
              </div>
              {#if trash}<IconButton
                  variant="ghost"
                  icon={mdiRestore}
                  aria-label={'Восстановить ' + f.name}
                  disabled={busy}
                  onclick={() => {
                    pending = [f.id];
                    apply('restore');
                  }}
                />{:else}<IconButton
                  variant="ghost"
                  icon={mdiClose}
                  aria-label={'Исключить ' + f.name}
                  disabled={busy}
                  onclick={() => exclude(f)}
                />{/if}
            </div>
          {/each}
        </div>
        {#if enabled && !trash && items.length}
          <label class="flex items-start gap-3 mt-4 cursor-pointer">
            <input type="checkbox" class="mt-1 size-4 shrink-0" bind:checked={accepted}/>
            <span>Проверил выбор. Переместить в корзину ({items.length})</span>
          </label>
        {/if}
        {#if error}<p role="alert" class="text-danger">{error}</p>{/if}
      </ModalBody>
      <ModalFooter>
        <Button variant="ghost" disabled={busy} onclick={() => (dialog === 'batch' ? open('quick') : close())}>
          {dialog === 'batch' ? 'Назад' : 'Закрыть'}
        </Button>
        {#if items.length && (!live || enabled)}
          {#if trash}<Button
              loading={busy}
              onclick={() => {
                pending = bin.map((f) => f.id);
                apply('restore');
              }}
            >
              Восстановить всё
            </Button>
          {:else}<Button
              loading={busy}
              color="danger"
              disabled={enabled && !accepted}
              onclick={() => apply(dialog === 'batch' ? 'quick' : 'review')}
            >
              {enabled ? (items.some(f=>f.cameraOnly) ? 'В корзину' : 'В корзину Immich') : 'В тестовую корзину'} ({items.length})
            </Button>{/if}
        {/if}
      </ModalFooter>
    </Modal>
  {/if}
</TooltipProvider>

<style>
  header {
    height: 76px;
    padding: 0 24px;
  }
  .brand {min-width:276px;margin-right:32px}
  nav, nav > div {display:flex;align-items:center;height:100%}
  nav {margin-right:auto;gap:6px}
  nav > div {position:relative}
  nav > .selected::after {
    content:"";position:absolute;inset:auto 12px 0;height:3px;
    border-radius:3px 3px 0 0;background:var(--color-primary);
  }
  .section-count {
    font-variant-numeric:tabular-nums;font-size:12px;line-height:20px;
    padding:0 7px;border-radius:12px;background:color-mix(in srgb,currentColor 10%,transparent);
  }
  .quick-exclusions summary::-webkit-details-marker {display:none}
  .quick-exclusions[open] summary :global(svg) {transform:rotate(90deg)}
  .quick-small {display:none}
  @media(max-width:1340px){
    .brand {min-width:245px;margin-right:16px}
    .quick-full {display:none}
    .quick-small {display:block}
    nav {gap:0}
  }
  @media(min-width:1101px) and (max-width:1220px){
    .brand .demo {display:none}
    .brand {min-width:210px}
  }
  @media(max-width:1100px){
    header.live {flex-wrap:wrap;height:104px}
    .brand {min-width:0;margin-right:0}
    nav {order:3;width:100%;height:44px;justify-content:center}
    header.live + .shell {height:calc(100dvh - 104px)}
  }
  @media(max-width:560px){
    .section-count {display:none}
    nav {justify-content:space-evenly}
    nav :global(button) {font-size:13px;padding-inline:5px!important}
  }
  @media(max-width:360px){
    header .demo {display:none}
    nav :global(button) {font-size:12px;padding-inline:2px!important}
  }
  .shell {
    height: calc(100dvh - 76px);
    display: grid;
    grid-template-columns: 300px minmax(0, 1fr);
  }
  aside {
    display: flex;
    flex-direction: column;
    min-height: 0;
  }
  .list {
    flex: 1;
  }
  .heading{display:grid;align-items:center;grid-template-columns:minmax(0,1fr) auto;row-gap:3px}
  .heading-title,.candidate-count,.pager{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
  .pager{grid-column:2;grid-row:1/3;gap:3px;flex-wrap:nowrap;white-space:nowrap}
  .candidate-count{font-size:13px;font-weight:500;gap:4px;cursor:pointer}
  .candidate-count:hover{text-decoration:underline}
  .subheading{grid-column:1}
  @container (max-width:630px){
    .heading-title h2{font-size:18px}
    .pager{grid-row:1;gap:0}
    .subheading{grid-column:1/-1;font-size:12px}
    .series-label{display:none}
    .heading-title{gap:4px}
    .candidate-count{font-size:12px}
    .pager :global(button){width:30px;height:32px}
  }
  @container (max-width:490px){
    .candidate-count{display:none}
  }
  main {
    container-type:inline-size;
    --pane-pad:22px;
    padding: var(--pane-pad) clamp(18px, 2.25vw, 48px);
  }
  .cards {
    display: grid;
    grid-template-columns: repeat(var(--cols), minmax(0, 1fr));
    gap: 16px;
    --cards-gap:16px;
    margin-top:var(--cards-gap);
  }
  .clip-lens { overflow:hidden; }
  .lens-picker { width:151px; }
  .star-label {display:flex;gap:4px;align-items:center;font-size:13px;color:#714800;background:#ffdf87;padding:3px 8px;border-radius:24px}
  .cards:has(.quality-card) {--cards-gap:0px}
  .card-top {height:56px;flex:none}
  .decision {padding:10px 16px;flex:none}
  .photo-frame {position:relative;flex:none;padding:0}
  .overlay-frame {position:absolute;inset:0;container-type:size;pointer-events:none}
  .photo-bounds {width:min(100cqw,calc(100cqh * var(--ratio)));height:min(100cqh,calc(100cqw / var(--ratio)))}
  .zones {pointer-events:auto}
  .cards:has(article:only-child) {max-width:760px;margin-inline:auto}
  .photo {
    aspect-ratio: 3/2;
    /* Keep room for the card header, action row and a small bottom gutter. */
    max-height:max(120px,calc(var(--room) - var(--pane-pad) - var(--cards-gap) - 132px));
    cursor: zoom-in;
  }
  .quality-card { display: flex; flex-direction: column; }
  .face-region, .eye-region {
    position:absolute; border:2px solid #ffd054; border-radius:8px;
    box-shadow:0 0 0 1px #0009, inset 0 0 0 1px #0005;
  }
  .eye-region { transform: translate(-50%,-50%); border-color:#9ae6ff; aspect-ratio:1.39; border-radius:50%; }
  .zones {
    position:absolute; inset:0; margin:auto; display:grid;
    grid-template-columns:repeat(5,minmax(0,1fr)); grid-template-rows:repeat(5,minmax(0,1fr));
  }
  .zones button { cursor:pointer; border:1px solid #ffffff40; color:white; font-size:12px; }
  .zones span { background:#000a; border-radius:5px; padding:1px 4px; }
  .zones button.selected, .zones button:hover { box-shadow:inset 0 0 0 3px #ffd054; }
  .quality-card > div:last-child { display: flex; flex-direction: column; flex: 1; }

  .remove {
    border-color: var(--immich-ui-danger-500);
    background: color-mix(in srgb, var(--immich-ui-danger-500) 5%, transparent);
  }
  .choice {
    display: flex;
    align-items: center;
    gap: 3px;
  }
  .choice :global(button) {
    white-space: nowrap;
    padding-inline: 6px;
  }
  .locked {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 7px;
    color: var(--immich-ui-primary-500);
    background: color-mix(in srgb, var(--immich-ui-primary-500) 10%, transparent);
    border-radius: 30px;
    height: 38px;
    font-size: 14px;
  }
  .summary {
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
    align-items: center;
    justify-content: space-between;
    margin-top: 28px;
    padding: 22px 0;
  }
  .narrow {
    display: none;
  }
  @media (max-width: 1220px) {
    .shell {
      grid-template-columns: 258px minmax(0, 1fr);
    }
    .cards {
      gap: 9px;
    }
    .choice :global(button) {min-width:0;}
    .choice :global(button) {
      font-size: 13px;
    }
    article > div:not(.photo-frame) {
      padding-inline: 10px;
    }
  }
  @media (max-width: 1050px) {
    .shell {
      display: block;
    }
    main {
      height: 100%;
    }
    aside {
      display: none;
    }
    aside.mobile {
      display: flex;
      height: 100%;
      border: none;
    }
    aside.mobile + main {
      display: none;
    }
    .narrow {
      display: block;
    }

    header {
      padding: 0 12px;
    }
    header > div {
      gap: 2px;
    }
  }
  @media (max-width: 760px) {
    .cards {
      display: flex;
      overflow-x: auto;
      scroll-snap-type: x mandatory;
      padding-bottom: 8px;
    }
    .cards article {
      flex: none;
      width: min(84vw, 380px);
      scroll-snap-align: start;
    }
    .summary {
      margin-top: 18px;
    }
    header {
      height: 62px;
    }
    .shell {
      height: calc(100dvh - 62px);
    }
    header span.text-xl {
      display: none;
    }
    main {
      --pane-pad:12px;
      padding: var(--pane-pad);
    }
    .summary > div {
      flex-wrap: wrap;
    }
    header :global(button) {
      padding-inline: 9px;
    }
  }
</style>
