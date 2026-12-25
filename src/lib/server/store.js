import { readFileSync, lstatSync, renameSync, mkdirSync, existsSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { join, dirname } from 'node:path';
import { plan } from '../rules.js';
import groups from './demo.json' with { type: 'json' };
const files = groups.flatMap((g) => g.files);
export function sandbox(root) {
  const path = (f, bin) => join(root, bin ? 'trash' : 'active', f.path);
  const snapshot = () =>
    groups.map((g) => ({ ...g, files: g.files.map((f) => ({ ...f, bin: existsSync(path(f, true)) })) }));
  function move({ ids, action }) {
    if (
      !['quick', 'review', 'restore'].includes(action) ||
      !Array.isArray(ids) ||
      !ids.length ||
      new Set(ids).size !== ids.length
    )
      throw Error('Некорректный выбор');
    const restore = action === 'restore',
      before = snapshot(),
      live = before.map((g) => ({ ...g, files: g.files.filter((f) => !f.bin) }));
    if (
      action === 'quick' &&
      ids.some((id) => !plan(live).includes(id))
    )
      throw Error('Состав группы изменился');
    const chosen = ids.map((id) => files.find((f) => f.id === id));
    if (chosen.some((f) => !f || f.owner === 'C')) throw Error('Camera защищена');
    for (const g of before.filter((g) => g.files.some((f) => ids.includes(f.id)))) {
      if (!restore && !g.files.some((f) => !f.bin && !ids.includes(f.id)))
        throw Error('Нужно оставить хотя бы один файл');
      for (const f of g.files) {
        let p = path(f, f.bin);
        for (let dir = p; dir !== dirname(root); dir = dirname(dir))
          if (lstatSync(dir).isSymbolicLink()) throw Error('Ссылки запрещены');
        if (!lstatSync(p).isFile() || createHash('sha256').update(readFileSync(p)).digest('hex') !== f.hash)
          throw Error('Файл изменился');
        if (ids.includes(f.id) && (f.bin !== restore || existsSync(path(f, !restore))))
          throw Error('Обновите список');
      }
    }
    const done = [];
    try {
      for (const f of chosen) {
        const dest = path(f, !restore);
        mkdirSync(dirname(dest), { recursive: true });
        for (let dir = dirname(dest); dir !== dirname(root); dir = dirname(dir))
          if (lstatSync(dir).isSymbolicLink()) throw Error('Ссылки запрещены');
        renameSync(path(f, restore), dest);
        done.push(f);
      }
    } catch (e) {
      for (const f of done.reverse()) renameSync(path(f, !restore), path(f, restore));
      throw e;
    }
    return snapshot();
  }
  return { snapshot, move };
}
