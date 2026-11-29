#!/usr/bin/env bash
# Build the static site and push it to the gh-pages branch (served by GitHub Pages).
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
python3 "$root/research/site.py"
work="$(mktemp -d)"
cp -a "$root/site/dist/." "$work/"
# Smart Money files are rebuilt once a day; between rebuilds reuse the published ones.
if [ ! -d "$root/data/smc" ]; then
  if git -C "$root" fetch -q --depth 1 origin gh-pages 2>/dev/null; then
    git -C "$root" archive FETCH_HEAD smc 2>/dev/null | tar -x -C "$work" || true
  fi
fi
# Delayed prices (live.json) are not committed: a hand publish from a checkout
# with an old copy must not replace the newer one CI already published.
if git -C "$root" fetch -q --depth 1 origin gh-pages 2>/dev/null && git -C "$root" show FETCH_HEAD:live.json > "$work/.published-live.json" 2>/dev/null; then
  python3 - "$work/live.json" "$work/.published-live.json" <<'PY'
import json, shutil, sys
mine, published = sys.argv[1], sys.argv[2]
def stamp(p):
    try:
        return json.load(open(p)).get('fetchedAt') or ''
    except (OSError, ValueError):
        return ''
if stamp(published) > stamp(mine):
    shutil.copy(published, mine)
    print('live.json: yayındaki daha yeni sürüm korundu')
PY
fi
rm -f "$work/.published-live.json"
cd "$work"
git init -q -b gh-pages
git add -A
git -c user.name="${GIT_AUTHOR_NAME:-Mercek}" -c user.email="${GIT_AUTHOR_EMAIL:-noreply@anthropic.com}" commit -q -m "Publish static site"
# Reuse the checkout's credentials (GitHub Actions stores them as an extra header).
header="$(git -C "$root" config --get-regexp '^http\..*\.extraheader$' | head -1 | cut -d' ' -f2- || true)"
if [ -n "$header" ]; then
  git -c http.extraheader="$header" push -f "$(git -C "$root" remote get-url origin)" gh-pages
else
  git push -f "$(git -C "$root" remote get-url origin)" gh-pages
fi
rm -rf "$work"
