export const size = (n) =>
  n >= 1048576 ? (n / 1048576).toFixed(2).replace('.', ',') + ' МиБ' : (n / 1024).toFixed(0) + ' КиБ';
function exactCopies(g) {
  if (g.quality || g.category) return [];
  const files = g.files.filter(f=>!f.bin);
  const sets = g.exact ? [files] : (g.exactSets ?? []).map(ids =>
    files.filter(f=>ids.includes(f.assetId ?? f.id)));
  return sets.filter(set=>set.length>1).map(set=>({
    originals:set.filter(f=>f.locked ?? f.owner==='C'),
    copies:set.filter(f=>!(f.locked ?? f.owner==='C'))
  }));
}

export function quickSummary(groups) {
  const rows = [];
  let manual=0, cameraOnly=0;
  for (const group of groups) {
    for (const row of exactCopies(group)) {
      if (!row.originals.length) manual++;
      else if (!row.copies.length) cameraOnly++;
      else if (!group.files.some(f=>f.livePhoto || f.favorite)) rows.push(row);
    }
  }
  return {rows,manual,cameraOnly};
}

export function plan(groups) {
  return quickSummary(groups).rows.flatMap(row=>row.copies.map(f=>f.id));
}

export function defaults(group) {
  if (!group || group.quality || group.category) return [];
  const protectedFile = f => f.locked ?? f.owner === 'C';
  return group.files.some(protectedFile) ? group.files.filter(f => !protectedFile(f)).map(f => f.id) : [];
}
export function scopeMatches(group, scope) {
  const ids = group.files.map(f => f.owner);
  if (scope === 'noExactCamera') return exactCopies(group).some(row=>!row.originals.length);
  if (scope === 'raw') return !!group.raw;
  if (scope === 'noRaw') return !group.raw;
  if (scope === 'within') return new Set(ids).size < ids.length;
  if (scope === 'across') return new Set(ids).size > 1;
  if (scope.startsWith('within:')) return ids.filter(id => id === scope.slice(7)).length >= 2;
  return scope.split(',').filter(Boolean).every(id => ids.includes(id));
}

export const sectionOf = g => g.quality ? 'quality' : g.category ? 'cleanup' : 'duplicates';
export function matchesKind(g,kind) {
  if (g.quality && g.files.length<2) return false;
  if (g.quality && kind==='better') return g.files.some(f=>alternative(g.files,f));
  if (kind === 'resume') return !!g.inProgress;
  if (kind === 'all') return true;
  if (g.quality && kind === 'portrait') return g.files.some(f=>!!f.metric?.portrait);
  if (g.quality) return kind === g.quality || g.files.some(f=>f.metric?.issues.includes(kind));
  if (g.category) return g.category === kind;
  return kind === 'exact' ? g.exact || !!g.exactSets?.length : !g.exact;
}

// Prefer an unflagged alternative. Scores are compared within the same series.
export function alternative(files, shot) {
  if (!shot.metric.issues.length) return null;
  return files.find(f=>f.id!==shot.id && !f.metric.issues.length &&
    (f.metric.score>=shot.metric.score+5 ||
     (shot.metric.issues.includes('motion') && f.metric.score>=shot.metric.score))) ?? null;
}

// Recommendations never modify the user's keep/trash choices.
export function candidates(files) {
  const clear = files.filter(f => !f.metric.issues.length);
  const peak = Math.max(...clear.map(f=>f.metric.score));
  return clear.filter(f=>peak-f.metric.score<=3).sort((a,b)=>b.metric.score-a.metric.score);
}
