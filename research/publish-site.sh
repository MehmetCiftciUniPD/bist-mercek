#!/usr/bin/env bash
# Build the static site and push it to the gh-pages branch (served by GitHub Pages).
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
PY=python3
"$PY" -c "import sys" >/dev/null 2>&1 || PY=python
# In CI, a run that started before a release would otherwise publish its older code: fast-forward to the
# latest main first when that is possible (it is not when this run holds unpushed commits).
if [ "${GITHUB_ACTIONS:-}" = "true" ] && git -C "$root" fetch -q --depth 50 origin main 2>/dev/null; then
  if [ "$(git -C "$root" rev-parse HEAD)" != "$(git -C "$root" rev-parse FETCH_HEAD)" ] && git -C "$root" merge-base --is-ancestor HEAD FETCH_HEAD; then
    git -C "$root" merge -q --ff-only FETCH_HEAD && echo "publish: fast-forwarded to the latest main before building"
  fi
fi
# The live site, fetched once and pinned to its commit: the SMC merge, live.json and the guard below all
# compare against the same tree. A failed fetch is retried and reported instead of being skipped silently
# (2026-12-08 13:28 UTC: the SMC carry-over saw nothing and only the guard kept the live site).
live=""
for try in 1 2 3; do
  if git -C "$root" fetch -q --depth 1 origin gh-pages; then live="$(git -C "$root" rev-parse FETCH_HEAD)"; break; fi
  echo "publish: gh-pages could not be fetched (try $try of 3)" >&2
  [ "$try" = 3 ] || sleep $((10 * try))
done
# Smart Money files (data/smc) are rebuilt once a day by CI and not committed. Between rebuilds, and when a hand
# publish runs from a checkout with an older copy, the published file is taken wherever its last bar is newer. Before
# the build: the one-year return, the 52-week range and the relative volume are read from these daily bars (until
# 2027-01-02 they came after it, and every run without a new reading published a return a week old and no volume).
if [ -n "$live" ]; then
  pub="$(mktemp -d)"
  if git -C "$root" archive "$live" smc > "$pub/smc.tar" && tar -x -C "$pub" -f "$pub/smc.tar"; then
    mkdir -p "$root/data/smc"
    "$PY" "$root/research/smc_merge.py" "$root/data/smc" "$pub/smc" "$root/data/smc-summary.json"
  else
    echo "publish: smc/ could not be read from the live site; the guard decides" >&2
  fi
  rm -rf "$pub"
fi
"$PY" "$root/research/site.py"
work="$(mktemp -d)"
cp -a "$root/site/dist/." "$work/"
"$PY" - "$work/data.json" <<'PY'
import json, sys
perf = [r['perf'] for r in json.load(open(sys.argv[1], encoding='utf-8'))['companies'] if r.get('perf')]
daily = sum('from' in p for p in perf)
print(f'publish: one-year return from daily closes for {daily} of {len(perf)} shares')
if daily < len(perf) / 2:
    print('::warning::Bir yıllık getirilerin çoğu haftalık seriden; günlük çubuklar derlemeye girmemiş ya da eski.')
PY
# Intraday chart files (data/intraday) are rebuilt with the Smart Money reading and not committed: carry the
# published ones over where the build has none or an older one.
if [ -n "$live" ]; then
  pub="$(mktemp -d)"
  if git -C "$root" archive "$live" intraday > "$pub/intraday.tar" 2>/dev/null && tar -x -C "$pub" -f "$pub/intraday.tar"; then
    "$PY" "$root/research/intraday_merge.py" "$work/intraday" "$pub/intraday"
  else
    echo "publish: intraday/ is not on the live site yet"
  fi
  rm -rf "$pub"
fi
# MADP detail files (data/madp) are rebuilt by CI and not committed either: carry the published ones.
if [ -n "$live" ]; then
  pub="$(mktemp -d)"
  if git -C "$root" archive "$live" madp madp.json > "$pub/madp.tar" 2>/dev/null && tar -x -C "$pub" -f "$pub/madp.tar"; then
    "$PY" "$root/research/madp_merge.py" "$work" "$pub/madp"
  else
    echo "publish: madp/ is not on the live site yet"
    "$PY" "$root/research/madp_merge.py" "$work" "$pub/none"
  fi
  rm -rf "$pub"
fi
# Crypto chart files (data/crypto) are rebuilt by CI on the night duty and not committed: carry the published ones.
if [ -n "$live" ]; then
  pub="$(mktemp -d)"
  if git -C "$root" archive "$live" crypto > "$pub/crypto.tar" 2>/dev/null && tar -x -C "$pub" -f "$pub/crypto.tar"; then
    "$PY" "$root/research/crypto_merge.py" "$work" "$pub/crypto"
  else
    echo "publish: crypto/ is not on the live site yet"
    "$PY" "$root/research/crypto_merge.py" "$work" "$pub/none"
  fi
  rm -rf "$pub"
fi
# Delayed prices (live.json) are not committed: a hand publish from a checkout
# with an old copy must not replace the newer one CI already published.
if [ -n "$live" ] && git -C "$root" show "$live:live.json" > "$work/.published-live.json" 2>/dev/null; then
  "$PY" - "$work/live.json" "$work/.published-live.json" <<'PY'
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
# Without the live tree nothing can be compared, so nothing is published (the live site stays).
if [ -z "$live" ]; then
  echo "publish: the live site could not be read; keeping it" >&2
  rm -rf "$work"; exit 1
fi
# Compute only after merging the dated daily and intraday archives.
git -C "$root" show "$live:flip.json" > "$work/.prior-flip.json" 2>/dev/null || true
# A fault in this one screen must not hold back the prices and statements: the page then says that its scan is not up to date.
"$PY" "$root/research/flip_radar.py" "$work" "$work/.prior-flip.json" || echo "::warning::Flip Radar hesaplanamadı; ekran geçmişsiz yayımlanıyor."
rm -f "$work/.prior-flip.json"
"$PY" "$root/research/publish_guard.py" "$work" "git:$root:$live" || { rm -rf "$work"; exit 1; }
cd "$work"
git init -q -b gh-pages
git add -A
git -c user.name="${GIT_AUTHOR_NAME:-Mercek}" -c user.email="${GIT_AUTHOR_EMAIL:-noreply@anthropic.com}" commit -q -m "Publish static site"
# Reuse the checkout's credentials (GitHub Actions stores them as an extra header).
header="$(git -C "$root" config --get-regexp '^http\..*\.extraheader$' | head -1 | cut -d' ' -f2- || true)"
# Retried: 2026-12-18 21:32 UTC GitHub timed out once and the run's collection (MADP detail is not committed)
# was never published. The lease makes a retry fail instead of overwriting a site published after $live was read.
push() {
  if [ -n "$header" ]; then
    git -c http.extraheader="$header" push --force-with-lease="gh-pages:$live" "$(git -C "$root" remote get-url origin)" gh-pages
  else
    git push --force-with-lease="gh-pages:$live" "$(git -C "$root" remote get-url origin)" gh-pages
  fi
}
pushed=""
for try in 1 2 3; do
  if push; then pushed=1; break; fi
  echo "publish: gh-pages could not be pushed (try $try of 3)" >&2
  [ "$try" = 3 ] || sleep $((20 * try))
done
[ -n "$pushed" ] || { cd "$root"; rm -rf "$work"; exit 1; }
rm -rf "$work"
