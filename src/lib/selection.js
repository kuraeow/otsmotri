import { defaults } from './rules.js';
export const assetKey = file => file.assetId ?? file.id;
export const protectedFile = file => !file.cameraOnly && (file.locked ?? file.owner === 'C');

// Position in the catalog changes after each scan.
export function groupKey(group) {
  return JSON.stringify([group.quality ? "quality-"+group.quality : group.category ?? group.exact, group.files.map(assetKey).sort()]);
}

export function selectionFor(groups, choices) {
  const unique = new Map();
  for (const group of groups) {
    const ids = choices[groupKey(group)];
    if (!Array.isArray(ids)) continue;
    for (const f of group.files) {
      const key = assetKey(f);
      if (!protectedFile(f) && ids.includes(key) && !unique.has(key)) unique.set(key, f.id);
    }
  }
  return [...unique.values()];
}

// A sync can renumber groups. Require the same files and review metadata.
export function revalidate(groups, ids, snapshot, priorTrash=new Set()) {
  const signature = g => JSON.stringify([groupKey(g),g.exactSets,g.files.map(f=>JSON.stringify([assetKey(f), f.owner, f.path, f.size, f.locked, f.cameraOnly, f.livePhoto, f.favorite])).sort()]);
  const byId = new Map(groups.flatMap(g=>g.files.map(f=>[f.id,[g,f]])));
  const fresh = new Map(snapshot.groups.map(g=>[signature(g),g]));
  const trash = new Set(snapshot.trash.map(f=>f.id));
  return ids.map(id=>{
    const [g,f] = byId.get(id);
    let next = fresh.get(signature(g));
    if (!next && g.quality==='series') {
      const files=g.files.filter(file=>!(priorTrash.has(assetKey(file)) && trash.has(assetKey(file))));
      if(files.length>=2) next=fresh.get(signature({...g,files}));
    }
    if (!next || protectedFile(f) || trash.has(assetKey(f))) throw Error('Список изменился. Обновите страницу и проверьте отметки.');
    return next.id+'/'+assetKey(f);
  });
}


export function migrate(groups, choices) {
  const next = {...choices};
  for (const group of groups) {
    if (!group.previous) continue;
    const key = groupKey(group);
    for (const part of group.previous) {
      const oldKey = JSON.stringify(part);
      if (oldKey === key || !Array.isArray(next[oldKey])) continue;
      const ids = new Set([...(next[key] ?? []),...next[oldKey]]);
      next[key] = group.files.filter(f=>ids.has(assetKey(f)) && !protectedFile(f)).map(assetKey);
      delete next[oldKey];
    }
  }
  return next;
}

// An empty selection is an explicit decision, including after a reload.
export function onPreview(group, choices, seenCount) {
  if (seenCount !== group.files.length || group.cameraOnly || choices[groupKey(group)] !== undefined) return [];
  const ids = new Set(defaults(group));
  return group.files.filter(f => ids.has(f.id) && !protectedFile(f));
}

// A shot can be a member of a quality series and a smaller duplicate match.
// Keep the original constraints even when a match has only one live file.
export function selectionRules(groups, trash, seriesReview=false) {
  const rules = [];
  for (const g of groups) {
    if (g.category || g.files.length < 2) continue;
    if (seriesReview && g.cameraOnly && !g.quality && !g.exact && !g.exactSets?.length && g.files.every(f=>f.locked)) continue;
    const live = g.files.filter(f => !f.bin && !trash.has(assetKey(f)));
    if (!live.length || live.some(protectedFile)) continue;
    rules.push({files:live, type:g.quality?'series':g.exact?'exact':'match'});
    for (const ids of g.exactSets ?? []) {
      const files = live.filter(f=>ids.includes(assetKey(f)));
      if (files.length) rules.push({files,type:'exact'});
    }
  }
  return rules.sort((a,b)=>a.files.length-b.files.length);
}

export function blockedChoice(rules, picked, file, visible = null) {
  const id=assetKey(file);
  if (picked.has(id) || protectedFile(file)) return null;
  const conflicts=rules.filter(r=>r.files.some(f=>assetKey(f)===id) &&
    r.files.every(f=>assetKey(f)===id || picked.has(assetKey(f))));
  if (!conflicts.length) return null;
  const rule=conflicts[0];
  const others=rule.files.filter(f=>assetKey(f)!==id);
  // Only switch an on-screen choice that resolves every overlapping constraint.
  const candidates=others.filter(other=>
    (!visible || visible.some(f=>assetKey(f)===assetKey(other))) &&
    conflicts.every(r=>r.files.some(f=>assetKey(f)===assetKey(other))));
  const swap=candidates.length===1 ? candidates[0] : null;
  return {type:rule.type,others,swap};
}
