# Mercek Research Terminal — audit

Date: 2026-11-29. Scope: `MehmetCiftciUniPD/bist-mercek` (main at 74eb86c) and
`MehmetCiftciUniPD/abd-mercek` (main at 71756ce; data branch `data`, site
`gh-pages`). Development branch in both: `feature/mercek-research-upgrade`.

Every finding is labelled **confirmed** (reproduced on current code/data),
**suspected** (plausible, not yet reproduced), **fixed** (on the feature
branch, with a regression test) or **limitation** (data source or hosting).

## BIST Mercek

### Architecture (verified)
- Active production: Python collectors in `research/` → JSON in `data/` →
  `research/site.py` builds `site/dist` from `site/page.html` → `research/publish-site.sh`
  force-pushes `gh-pages`. Scheduled by `.github/workflows/analyses.yml`
  (nightly, 16:40 weekdays, Saturday, noon, hourly-ish live prices).
- Separate private app: Next.js + Cloudflare Worker + D1 (`app/`, `worker/`, `db/`,
  `drizzle/`, `lib/`, `components/`, `package.json` with wrangler). AGENTS.md says it
  is deployed privately on Sites; it reads `data/history.json` and
  `data/kap-summary-2026-09.json`. Not legacy: keep it.
- Not scheduled anywhere: `collect.py`, `history.py`, `kap-summary.py`,
  `enrich.py`, `bank_enrichment.py`, `note-enrichment.py` (manual runs).
- Service worker cache `bilanco-v1` (network first); never versioned.
- Same origin as ABD Mercek (`mehmetciftciunipd.github.io`): storage keys
  `mercek.*` vs `abd-*`, caches `bilanco-v1` vs `abd-mercek-v1` — no collision.

### Findings
| # | Finding | Status |
|---|---|---|
| B1 | Financial statements are refreshed by no workflow; `history.json` last changed 11 Nov, periods hard-coded (`2026/9`) in `history.py`/`kap-summary.py`. Prices update daily, so a page could look current while statements lag. | confirmed; detection **fixed** (statement registry + "pending" note on the stock file); automatic normalization open |
| B2 | Backtests used calendar estimates for statement availability (annual: 1 Apr). On 4,221 company-periods with a KAP date, 473 (11%) were published later (median 38 days, max 243; 358 are 2023 annual reports). | **fixed** (`point_in_time.py`, actual KAP first publication + 1 day). Same data: value Q5–Q1 +10.9% → +8.6%/yr; quality +12.4% → +10.8%; Piotroski +0.76% → +0.47%/month |
| B3 | Missing statement lines turned into zero in Piotroski, Beneish accruals, Altman, EV. | **fixed**; no current output changed (the nulls sit in statements already skipped), regression tests added |
| B4 | Historical market value uses today's share count (screens, quant size/value). | confirmed (disclosed on the page); open — needs share-count history (capital-change events exist in `market-events.json` from Jul 2026 only) |
| B5 | Universe = today's listed companies; no delisted shares. | confirmed limitation, disclosed; no free delisting archive found yet |
| B6 | Weekly bars dated by week start (read a later close); KLRHO bonus divided twice; SMC charts overwritten by stale hand publishes; dividend amounts parsed for 7 of 46; insider share-after wrong in 197 of 748 PDF notices; group/company duplicate insider filings; 30-day insider net cut at 10 trades; CI data commit silently empty. | **fixed** on main earlier on 29 Nov; regression tests now on the feature branch |
| B7 | Indicator lab: 130 files vs 109 records. | **explained and fixed**: 7 duplicates, 6 failed for lack of a `time` column (now passed, as QuantDinger does; CDC ActionZone had invented an hourly clock), 14 alert-only indicators were dropped because their only buy series is hidden (now used), 11 look-ahead. Every file now has a status and reason in `signal-lab.json` |
| B8 | Indicator causality is sampled (6 shares × 16 bars), not proven. | confirmed limitation; tested on synthetic causal/delayed/repainting indicators; full prefix test open |
| B9 | Indicator and screen statistics: no multiple-testing adjustment beyond a Bonferroni note; no out-of-sample split; fixed cost assumptions. | confirmed; open (Milestone 2) |
| B10 | Initial load: 16 requests, 6.64 MB uncompressed (`data.json` 4.18 MB, `analyses.json` 2.03 MB loaded eagerly). | confirmed baseline; open (Milestone 3) |
| B11 | No automated tests. | **fixed**: `tests/` (43 offline tests), `tests.yml`; `analyses.yml` publishes only when tests pass |
| B12 | Health checks measure age and counts only. | confirmed; partly addressed (statement registry check); confidence dimensions open |
| B13 | Off-calendar fiscal years (football clubs June–May; BANVT, IDGYO, KAYSE, MERKO, BALSU): KAP terms are fiscal, not calendar. | confirmed; flagged `offCalendar` in the registry and on the stock file |

## ABD Mercek

### Architecture (verified)
- Python collectors (`research/`) → `data/` kept off `main` on a history-free
  `data` branch (`data-branch.sh pull|push`) → `site.py` → `publish-site.sh` → `gh-pages`.
  Workflow `.github/workflows/update.yml` (weekdays 22:17 UTC, Saturday 06:41).
- Company detail lazy-loaded from `co/<SYMBOL>.json`.
- SEC: `insiders.py` (Form 4) and `institutions.py` (13F) read the repository
  **variable** `SEC_USER_AGENT` (`vars.SEC_USER_AGENT`); not set → no SEC data.

### Findings
| # | Finding | Status |
|---|---|---|
| A1 | "İkinci kaynak fiyat karşılaştırması" reported `ok` while nothing was compared. | **fixed**: `doğrulanmadı` |
| A2 | "Mali tablo tazeliği" measured collection time (`fetched`), not the reporting period. | **fixed**: renamed collection check + new reporting-period check (latest quarter, stale > 180 days; today median 60 days, 0 stale) |
| A3 | SEC Form 4 / 13F produce nothing: `SEC_USER_AGENT` not configured. | confirmed; needs owner action (below); health now says `yapılandırma gerekli` |
| A4 | `backtest.py:81`: a missing next-month return is filled with 0 (a delisted share earns 0%). | confirmed; open |
| A5 | Backtests use today's S&P 500 members. | confirmed limitation (warning shown on the site); open |
| A6 | Pairs: 1,453 Engle-Granger tests at 5% without correction (~73 false positives expected under the null; 47 pass); hedge ratio and z-history fitted on the same 2-year window. | confirmed; open |
| A7 | Yahoo fundamentals not reconciled with SEC Company Facts. | suspected; open |
| A8 | History-free data branch keeps no statement vintages. | confirmed by design; open (point-in-time store) |
| A9 | No automated tests. | **fixed**: `tests/` (5 tests), `tests.yml` |

## Required owner actions
1. ABD: set the repository variable `SEC_USER_AGENT` (Settings → Secrets and
   variables → Actions → Variables) to an application name and a contact
   e-mail, e.g. `Mercek Research your@email` (SEC fair-access policy). Not a secret.
2. Review and merge `feature/mercek-research-upgrade` in both repositories;
   nothing is published from the branch.
3. The scheduled "Mercek site geliştirme turu" task is paused (it pushed to
   main and published); re-enable only if rounds may work that way again.
