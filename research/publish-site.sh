#!/usr/bin/env bash
# Build the static site and push it to the gh-pages branch (served by GitHub Pages).
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
# In CI, a run that started before a release would otherwise publish its older code: fast-forward to the
# latest main first when that is possible (it is not when this run holds unpushed commits).
if [ "${GITHUB_ACTIONS:-}" = "true" ] && git -C "$root" fetch -q --depth 50 origin main 2>/dev/null; then
  if [ "$(git -C "$root" rev-parse HEAD)" != "$(git -C "$root" rev-parse FETCH_HEAD)" ] && git -C "$root" merge-base --is-ancestor HEAD FETCH_HEAD; then
    git -C "$root" merge -q --ff-only FETCH_HEAD && echo "publish: fast-forwarded to the latest main before building"
  fi
fi
python3 "$root/research/site.py"
work="$(mktemp -d)"
cp -a "$root/site/dist/." "$work/"
# Smart Money files (data/smc) are rebuilt once a day by CI and not committed.
# Between rebuilds, and when a hand publish runs from a checkout with an older
# copy, keep the published file wherever its last bar is newer.
if git -C "$root" fetch -q --depth 1 origin gh-pages 2>/dev/null; then
  pub="$(mktemp -d)"
  git -C "$root" archive FETCH_HEAD smc 2>/dev/null | tar -x -C "$pub" || true
  if [ -d "$pub/smc" ]; then
    mkdir -p "$work/smc"
    python3 - "$work/smc" "$pub/smc" <<'PY'
import json, shutil, sys
from pathlib import Path
mine, published = Path(sys.argv[1]), Path(sys.argv[2])
def last_bar(p):
    try:
        return json.loads(p.read_text())['bars']['d'][-1]
    except (OSError, ValueError, KeyError, IndexError):
        return -1
# With a local build, a missing file is a share SMC rejected on purpose: do not bring it back.
local = any(mine.glob('*.json'))
kept = 0
for path in published.glob('*.json'):
    target = mine / path.name
    if (target.exists() or not local) and last_bar(path) > last_bar(target):
        shutil.copy(path, target)
        kept += 1
if kept:
    print(f'smc: {kept} dosyada yayındaki daha yeni sürüm korundu')
PY
  fi
  rm -rf "$pub"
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
# Keep the live site (last known good) when the new build is clearly smaller (partial or failed collection).
if git -C "$root" fetch -q --depth 1 origin gh-pages 2>/dev/null; then
  python3 "$root/research/publish_guard.py" "$work" "git:$root:FETCH_HEAD" || { rm -rf "$work"; exit 1; }
fi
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
