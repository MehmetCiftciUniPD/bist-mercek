#!/usr/bin/env bash
# A release during a scheduled run changes the calculation, but the run's files in data/ came from the code it was
# checked out with (a run takes up to 80 minutes). When a script in research/ changed, everything that needs no
# download is redone with the released code, so old results neither replace the released ones on main nor meet a newer
# page. Nothing changed: nothing is done.
#   bash research/catch-up.sh <commit>    # after the data commit is replayed on main: <commit> is the run's old code
#   MERCEK_REDO=1                          # redo although no script changed (keep_stores.py brought back released statements)
#   bash research/catch-up.sh --publish   # before publishing: takes a release made while the tests ran, and pushes
# The redone files are committed. A script that fails keeps the committed file; without this run's daily cache the ones
# that need it are left out (quant.py would write a poorer file instead of failing).
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
PY="${PYTHON:-python3}"
cd "$root"
export PYTHONUTF8=1
if [ "${1:-}" = "--publish" ]; then
  before="$(git rev-parse HEAD)"
  if ! git fetch -q --depth 50 origin main; then
    echo "::warning::catch-up: main could not be read; going on with this run's code"
    exit 0
  fi
  if [ "$before" = "$(git rev-parse FETCH_HEAD)" ]; then echo "catch-up: main has not moved"; exit 0; fi
  if ! git merge-base --is-ancestor "$before" FETCH_HEAD || ! git merge -q --ff-only FETCH_HEAD; then
    echo "::warning::catch-up: main cannot be fast-forwarded; going on with this run's code"
    exit 0
  fi
else
  before="$(git rev-parse --verify "${1:?commit or --publish}^{commit}")"
fi
if [ -z "${MERCEK_REDO:-}" ] && git diff --quiet "$before" HEAD -- 'research/*.py'; then echo "catch-up: no calculation changed"; exit 0; fi
echo "catch-up: calculations or stored statements changed since ${before:0:8}"
redo() {   # script, then the files it writes
  local script="$1" f files=()
  shift
  for f in "$@"; do files+=("data/$f"); done
  echo "catch-up: $script"
  if "$PY" -W ignore "research/$script.py"; then
    git add -- "${files[@]}"
  else
    echo "::warning::catch-up: $script failed; its earlier file stays"
    git checkout -q HEAD -- "${files[@]}" || true
  fi
}
# The order of the workflow; each reads data/ and the run's daily cache (macro-lp also reads FRED). About three minutes.
redo validate-sources validation-report.json data-confidence.json
redo scorecard scorecard.json
daily="${MERCEK_DAILY:-/tmp/mercek-daily.json.gz}"
if [ -f "$daily" ]; then
  redo price_checks price-anomalies.json   # the flags the next four trim their series by
  redo quant quant.json
  redo screens screens.json
  redo event-study event-study.json event-study-events.csv event-study-codebook.json
  redo panel panel.json panel-observations.csv
else
  echo "::warning::catch-up: no daily cache in this run; quant, screens and the studies keep the stored files"
fi
redo macro-lp macro-lp.json
# Too long to redo here (tens of minutes): said, and the next run uses the new code.
for s in signal-lab madp crypto smc; do
  git diff --quiet "$before" HEAD -- "research/$s.py" || echo "::warning::catch-up: $s.py changed; its results stay from the earlier code until its next run"
done
if ! git diff --cached --quiet; then git commit -q -m "Recompute results with the released code"; fi
if [ "${1:-}" = "--publish" ]; then
  if ! git push -q origin HEAD:main; then
    # Someone pushed in between: replay the redone files on top, once, and redo them if that push changed the code.
    at="$(git rev-parse HEAD)"
    if ! { git pull -q --rebase -X theirs origin main && bash research/catch-up.sh "$at" && git push -q origin HEAD:main; }; then
      git rebase --abort 2>/dev/null || true
      echo "::warning::catch-up: the redone results could not be stored on main; they are published only"
    fi
  fi
fi
