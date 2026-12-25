export const ssr = false;
export async function load({ fetch }) {
  const result = await (await fetch('/api')).json();
  if (Array.isArray(result)) return { groups: result, readonly: false, owners: {C:'Camera',D:'Alex',W:'Sam'},protected:['C'] };
  for (const g of result.groups) {
    g.raw = !g.exact && g.files.filter(f=>/\.(arw|raf|dng|nef|nrw|cr[23]|rw2|orf|pef|srw|raw|x3f)$/i.test(f.name)).length>=2;
    g.date = new Date(g.date+'T12:00:00').toLocaleDateString('ru-RU',{day:'numeric',month:'long',year:'numeric'});
    for(const file of g.files) { file.assetId=file.id; file.id = g.id + '/' + file.id; }
  }
  return result;
}
