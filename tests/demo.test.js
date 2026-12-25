import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import groups from '../src/lib/server/demo.json' with { type: 'json' };
import { sandbox } from '../src/lib/server/store.js';
import { plan } from '../src/lib/rules.js';
const root = fs.mkdtempSync(path.resolve('tests', 'sandbox-'));
for (const f of groups.flatMap((g) => g.files)) {
  const dest = path.join(root, 'active', f.path);
  fs.mkdirSync(path.dirname(dest), { recursive: true });
  fs.copyFileSync('static' + f.src, dest, fs.constants.COPYFILE_EXCL);
}
const store = sandbox(root);
test('Политики и защита Camera', () => {
  for (const policy of ['both', 'D', 'W']) {
    const ids = plan(groups, policy);
    assert.ok(ids.every((id) => !id.endsWith('C')));
    assert.equal(ids.length, 6);
    assert.ok(!ids.includes('2D') && !ids.includes('2W'));
    store.move({ action: 'quick', policy, ids });
    assert.equal(
      store
        .snapshot()
        .flatMap((g) => g.files)
        .filter((f) => f.bin).length,
      ids.length,
    );
    store.move({ action: 'restore', ids });
  }
});
test('Нельзя забрать оригинал, последнюю копию, чужой путь или похожий снимок пакетно', () => {
  for (const ids of [['1C'], ['2W', '2D'], ['../'], ['2D', '2D']])
    assert.throws(() => store.move({ action: 'review', ids }));
  assert.throws(() => store.move({ action: 'quick', policy: 'D', ids: ['3W'] }));
  assert.throws(() => store.move({ action: 'quick', policy: 'both', ids: ['2W'] }));
});
test('Несовпадение файла блокирует всю операцию', () => {
  const f = groups[0].files[2];
  fs.appendFileSync(path.join(root, 'active', f.path), 'demo');
  assert.throws(() => store.move({ action: 'review', ids: ['1D', '1W'] }));
  assert.equal(
    store
      .snapshot()
      .flatMap((g) => g.files)
      .filter((f) => f.bin).length,
    0,
  );
});
test('После ручного выбора последнюю копию переместить нельзя. Владельца можно сменить после восстановления', () => {
  store.move({ action: 'review', ids: ['2W'] });
  assert.throws(() => store.move({ action: 'review', ids: ['2D'] }));
  store.move({ action: 'restore', ids: ['2W'] });
  store.move({ action: 'review', ids: ['2D'] });
  store.move({ action: 'restore', ids: ['2D'] });
});
