#!/usr/bin/env bash
# Reversible release: feature branch -> main -> published site.
#
#   bash research/release.sh            # release feature/mercek-research-upgrade
#   bash research/rollback.sh <stamp>   # undo (see docs/ROLLBACK.md)
#
# Before anything changes, two branches are pushed (the session's git proxy
# refuses tag pushes, so rollback points are branches):
#   rollback/main-<stamp>   the main commit before the merge
#   rollback/pages-<stamp>  the gh-pages commit that was live
# main is only fast-forwarded or merged (never force-pushed); the site is
# published only when tests pass.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
branch="${1:-feature/mercek-research-upgrade}"
cd "$root"
[ -z "$(git status --porcelain)" ] || { echo "Uncommitted changes; commit or stash first." >&2; exit 1; }
stamp="$(date -u +%Y%m%d-%H%M%S)"
git fetch -q origin main
git fetch -q --depth 1 origin gh-pages
pages="$(git rev-parse FETCH_HEAD)"
git push -q origin "$(git rev-parse origin/main):refs/heads/rollback/main-$stamp" "$pages:refs/heads/rollback/pages-$stamp"
echo "rollback points: rollback/main-$stamp rollback/pages-$stamp"
git checkout -q "$branch"
git merge -q origin/main -m "Merge main into $branch before release" || { echo "Merge conflict: resolve on $branch, then rerun." >&2; exit 1; }
PY=python3
"$PY" -c "import sys" >/dev/null 2>&1 || PY=python
export PYTHONUTF8=1
"$PY" -m py_compile research/*.py
"$PY" -m pytest -q tests
node tests/frontend/valuation.test.cjs
node tests/frontend/strategy.test.cjs
node tests/frontend/scenario.test.cjs
node tests/frontend/portfolio.test.cjs
node tests/frontend/walkforward.test.cjs
node tests/frontend/aitext.test.cjs
node tests/frontend/prochart.test.cjs
node tests/frontend/workspace.test.cjs
node tests/frontend/marketstrip.test.cjs
node tests/frontend/columns.test.cjs
node tests/frontend/lazylist.test.cjs
node tests/frontend/urlstate.test.cjs
node tests/frontend/statements.test.cjs
node tests/frontend/palette.test.cjs
node tests/frontend/heatmap.test.cjs
node tests/frontend/provenance.test.cjs
node tests/frontend/screens.test.cjs
node tests/frontend/snapshot.test.cjs
node tests/frontend/roe.test.cjs
node tests/frontend/timeline.test.cjs
node tests/frontend/returns.test.cjs
node tests/frontend/live-agent.test.cjs
node tests/frontend/indicators.test.cjs
node tests/frontend/egitim.test.cjs
node tests/frontend/kripto.test.cjs
node tests/frontend/kripto-compare.test.cjs
node tests/frontend/filters.test.cjs
node tests/frontend/freshness.test.cjs
node tests/frontend/smcchart.test.cjs
node tests/frontend/smcfilters.test.cjs
node tests/frontend/calendar.test.cjs
node tests/frontend/changes.test.cjs
node tests/frontend/flip-radar.test.cjs
# Frontend smoke test on the site about to be published (skipped only when Playwright is absent).
"$PY" research/site.py >/dev/null
if node -e "require('playwright')" 2>/dev/null; then
  "$PY" research/serve.py 8797 site/dist >/dev/null 2>&1 & server=$!
  sleep 1
  # Port in use: the test would look at another site (ABD's release uses 8798; both ran at once on 2026-12-27).
  kill -0 $server 2>/dev/null || { echo "Smoke test failed: port 8797 is in use; nothing was released." >&2; exit 1; }
  if ! BASE_URL=http://127.0.0.1:8797 node tests/frontend/smoke.cjs; then
    kill $server; echo "Frontend smoke test failed: nothing was released." >&2; exit 1
  fi
  kill $server
else
  echo "Playwright not installed: frontend smoke test skipped (CI runs it)."
fi
git push -q origin "$branch"
git checkout -q main
git merge -q --ff-only origin/main
git merge -q --ff-only "$branch"
git push -q origin main
git checkout -q "$branch"
bash research/publish-site.sh
echo "released $stamp; undo with: bash research/rollback.sh $stamp"
