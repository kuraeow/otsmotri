#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
pnpm build
tmp=$(mktemp -d)
HOST=127.0.0.1 PORT=5198 node build >"$tmp/build.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; rm -- "$tmp/index.html" "$tmp/build.log"; rmdir "$tmp"' EXIT
curl -fsS --retry 4 --retry-connrefused http://127.0.0.1:5198/ > "$tmp/index.html"
kill -0 "$pid"
tar -czf photo-cleaner-site.tar.gz -C build/client _app icon.svg -C "$tmp" index.html
