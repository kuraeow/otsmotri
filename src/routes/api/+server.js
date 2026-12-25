import { json } from '@sveltejs/kit';
import { resolve } from 'node:path';
import { sandbox } from '../../lib/server/store.js';
const store = sandbox(resolve('sandbox'));
export function GET() {
  return json(store.snapshot(), { headers: { 'cache-control': 'no-store' } });
}
export async function POST({ request, url }) {
  if (request.headers.get('origin') !== url.origin || request.headers.get('content-type') !== 'application/json')
    return new Response(null, { status: 403 });
  try {
    return json(store.move(await request.json()));
  } catch (e) {
    return json({ error: e.code ? 'Проверьте тестовые файлы' : e.message }, { status: 409 });
  }
}
