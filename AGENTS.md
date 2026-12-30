# Mercek | BIST Araştırma

Two things live in this repository. Edit the right one.

## 1. Public static site (active production)
`https://mehmetciftciunipd.github.io/bist-mercek/`, built from `data/*.json` by Python.
- Edit: `research/*.py` (collectors and studies), `site/page.html` (one file: style + script),
  `site/static/` (`valuation.js`, `strategy.js`, `scenario.js`, `sw.js`, icons).
  Put new browser logic in a `site/static/*.js` file with a Node test, not in `page.html`.
- Build: `python3 research/site.py` → `site/dist/`. Data flow and producers: `docs/ARCHITECTURE.md`;
  every script, source and data file: `docs/DATA_SOURCES.md`, `docs/DATA_SCHEMA.md`
  (generated: `python3 research/docs-index.py`); methods: `docs/METHODOLOGY.md`.
- Tests (all must pass before a release):
  - `python3 -m py_compile research/*.py`
  - `python3 -m pytest -q tests` (offline fixtures)
  - `node tests/frontend/*.test.cjs` (valuation, strategy, scenario, prochart, workspace, …)
  - `node tests/frontend/smoke.cjs` with `BASE_URL` set to a served `site/dist` (Playwright)
- Release: `bash research/release.sh` only. It pushes `rollback/main-<stamp>` and
  `rollback/pages-<stamp>` branches, merges, runs the tests, fast-forwards `main` (never a force
  push) and publishes. Undo: `bash research/rollback.sh <stamp>` (`docs/ROLLBACK.md`).
- Automation: `.github/workflows/analyses.yml` (scheduled collection, gated by `research/run_plan.py`: a run does
  only the duties whose slot passed since they last ran, so extra triggers cover dropped ones; data is committed to
  `main`, then tests, then publish) and `tests.yml` (push/PR). Do not trigger
  `workflow_dispatch` without the owner.
- `.github/workflows/kapanis.yml`: the short run after the close (owner's request, 2026-12-30). It is triggered before the close, waits
  for the day's prices (`research/close_run.py`), then reads Smart Money against Yahoo's closes (checked with İş Yatırım), tests and publishes; the full close run reads it
  again against the official table.
- A release during a run: `research/keep_stores.py` keeps the statements released meanwhile (the stores that only grow, record by record; a new store is
  added to its list), and `research/catch-up.sh` (called before the data push and before publishing) redoes the offline
  calculations when `research/*.py` changed; a new offline calculation is added to its list.
- Publish safeguards (`research/publish-site.sh`, `research/publish_guard.py`):
  - newer published `live.json` and SMC files are kept;
  - SMC files rejected by a local build are not restored;
  - a build that loses more than 10% of companies or 20% of the files in a directory is refused
    (the live site stays);
  - CI fast-forwards to the latest `main` before building.
- Generated, never edit by hand: `site/dist/`, `data/*.json`, `data/smc/`, `docs/DATA_*.md`;
  third-party: `research/vendor/quantdinger/` (see its NOTICE), `site/static/lightweight-charts-5.3.0.js`,
  `site/static/klinecharts-10.1.1.js` (both Apache 2.0).

## 2. Private app (preserved, not the public site)
Next.js + Cloudflare Worker + D1: `app/`, `worker/`, `db/`, `drizzle/`, `lib/`, `components/`,
`hooks/`, `scripts/`, `public/`, `examples/d1/`, `package.json`. Deployed privately on Sites; reads
`data/history.json` and `data/kap-summary-2026-09.json`. Do not move or delete; touch only for that
app (`npx tsc --noEmit`, Node 22+). `/api/analysis` reads `AI_API_KEY` / `OPENROUTER_API_KEY`
from the server environment only. `app/page.tsx` and `app/Research.tsx` are dense: keep edits
small and put new code in new files.

## Data rules (both)
- Missing values stay `null`; no ratio, score or signal from missing inputs.
- KAP outranks İş Yatırım. Statements are usable from the day after their first KAP publication
  (`point_in_time.py`). Stored statement versions are never overwritten (`statement_store.py`).
- Preserve dated source URLs, source values, units and periods. Keep issuer membership, dated
  quotes and financial records distinct.
- Backtests: total-return daily prices (`dividends.py`; the raw close `craw` for traded value and
  market cap), next-session fills (no buy at a limit-up close or on a session without a trade; a
  limit-down sell waits), cost scenarios (`execution.py`), NW t and BH q (`stats.py`),
  results before / from 2025. Survivorship and other limits stay stated on the pages.

## Working here
- Never commit a key, token or other secret, in any file or encoding (the repository is
  public); never commit personal portfolio data (the portfolio lab keeps it in the browser).
- More than one coding agent works here. This file is the shared source of truth (`CLAUDE.md`
  points here). Record durable decisions in `docs/HANDOVER.md`; read it before rewriting
  another agent's files. Work on `feature/mercek-research-upgrade`.
- Plan and state: `docs/IMPLEMENTATION_STATUS.md` (next actions in order), `docs/AUDIT.md`.
- Agents in `.claude/agents/`: `veri-toplayici`, `donem-guncelleyici`, `kaynak-uzlastirici`,
  `dogrulayici`, `arayuz-gelistirici`, `kod-temizleyici`, `temel-analiz-karti`, `ozetleyici`
  (cheap reader for large files). Adapted third-party agents are listed in
  `docs/THIRD_PARTY_AGENTS.md`. For visual changes run `tasarim-elestirmeni` with the
  `frontend-design` skill.
