# Architecture

## Public static site (production)
```
KAP, İş Yatırım, Yahoo, Foreks (public), Paratic, QNB, TCMB/Şeker/Bizim
        │  research/*.py  (GitHub Actions: .github/workflows/analyses.yml)
        ▼
data/*.json  (committed; data/smc/ and the daily price cache are not)
        │  research/site.py  (+ site/page.html, site/static/)
        ▼
site/dist/   ──  research/publish-site.sh  ──▶  gh-pages  ──▶  mehmetciftciunipd.github.io/bist-mercek
```
- Entry points: `python3 research/site.py` (build), `bash research/publish-site.sh` (publish).
- Tests: `python3 -m pytest -q tests` (offline fixtures). CI: `.github/workflows/tests.yml`;
  `analyses.yml` publishes only when they pass.
- Publish safeguards: newer published `live.json` and newer SMC files are kept;
  SMC files rejected by a local build are not restored.

## Key data flows
| Output | Producer | Consumers |
|---|---|---|
| `market-latest.json` | `prices.py` (İş Yatırım) | everything |
| `history.json` (statements, fixed periods) | `history.py` (manual) | `scorecard.py`, `quant.py`, `screens.py`, private app |
| `statement-registry.json` | `statement-registry.py` (KAP, daily) | `point_in_time.py` → `quant.py`, `screens.py`; `site.py` (stock file), `health.py` |
| `/tmp/mercek-daily.json.gz` | `daily-prices.py` (Yahoo OHLCV) | `quant.py`, `screens.py`, `signal-lab.py` |
| `market-events.json` | `market-events.py` (KAP, 400 days) | `site.py`, `event_calendar.py` (days ahead), `price-history.py` (bonus issues) |
| `report-dates.json` | `report_dates.py` (KAP, expected reports) | `event_calendar.py` → `site/dist/calendar.json` |
| `signal-lab.json` | `signal-lab.py` (vendored QuantDinger indicators) | site view `#/indikator-lab` |

## Private app (not part of the public site)
Next.js + Cloudflare Worker + D1: `app/`, `worker/`, `db/`, `drizzle/`, `lib/`,
`components/`, `hooks/`, `package.json`. Deployed privately on Sites; reads
`data/history.json` and `data/kap-summary-2026-09.json`. Do not move or delete.

## Generated / do not edit by hand
`site/dist/`, `dist/`, `data/*.json` (regenerate with the producing script),
`research/vendor/quantdinger/` (third-party, unchanged; see NOTICE.md).
`docs/DATA_SOURCES.md` and `docs/DATA_SCHEMA.md` (`python research/docs-index.py`, offline; rerun after
adding a script, a data file or a workflow step). `docs/METHODOLOGY.md` is written by hand.
