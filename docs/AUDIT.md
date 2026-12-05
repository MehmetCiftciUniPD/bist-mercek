# Mercek Research Terminal — audit

Date: 2026-11-29; statuses updated 2026-12-03. Scope: `MehmetCiftciUniPD/bist-mercek` (main at 74eb86c) and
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
| B1 | Financial statements are refreshed by no workflow; `history.json` last changed 11 Nov, periods hard-coded (`2026/9`) in `history.py`/`kap-summary.py`. Prices update daily, so a page could look current while statements lag. | detection **fixed** (statement registry + "pending" note); automatic update **fixed**: `statement-update.py` runs in `analyses.yml` and appends new KAP periods with per-period provenance (`statement_store.py`, versions never overwritten); `history.py` keeps fixed periods only for a full re-collection |
| B2 | Backtests used calendar estimates for statement availability (annual: 1 Apr). On 4,221 company-periods with a KAP date, 473 (11%) were published later (median 38 days, max 243; 358 are 2023 annual reports). | **fixed** (`point_in_time.py`, actual KAP first publication + 1 day). Same data: value Q5–Q1 +10.9% → +8.6%/yr; quality +12.4% → +10.8%; Piotroski +0.76% → +0.47%/month |
| B3 | Missing statement lines turned into zero in Piotroski, Beneish accruals, Altman, EV. | **fixed**; no current output changed (the nulls sit in statements already skipped), regression tests added |
| B4 | Historical market value uses today's share count (screens, quant size/value). | **fixed**: `point_in_time.Shares`: paid-in capital of the latest statement usable that day (1 TL nominal per share) × the split/bonus ratios after that period, calibrated against today's count (±2%, else today's count is used and counted). Latest runs: quant 22,792 point-in-time lookups vs 679 fallbacks, screens 15,015 vs 607; 6–7 companies rejected by the calibration |
| B5 | Universe = today's listed companies; no delisted shares. | confirmed limitation, disclosed; no free delisting archive found yet |
| B6 | Weekly bars dated by week start (read a later close); KLRHO bonus divided twice; SMC charts overwritten by stale hand publishes; dividend amounts parsed for 7 of 46; insider share-after wrong in 197 of 748 PDF notices; group/company duplicate insider filings; 30-day insider net cut at 10 trades; CI data commit silently empty. | **fixed** on main earlier on 29 Nov; regression tests now on the feature branch |
| B7 | Indicator lab: 130 files vs 109 records. | **explained and fixed**: 7 duplicates, 6 failed for lack of a `time` column (now passed, as QuantDinger does; CDC ActionZone had invented an hourly clock), 14 alert-only indicators were dropped because their only buy series is hidden (now used), 11 look-ahead. Every file now has a status and reason in `signal-lab.json` |
| B8 | Indicator causality is sampled (6 shares × 16 bars), not proven. | **fixed** for every indicator that matters: the sampled test still screens all of them; those with a class above exploratory also get a full prefix test (8 shares × 700 days, every bar; `signal-lab@5`). Latest local run: 29 of 29 pass with 9,255 marks, none late, none repainted; known look-ahead indicators fail it |
| B9 | Indicator and screen statistics: no multiple-testing adjustment beyond a Bonferroni note; no out-of-sample split; fixed cost assumptions. | **fixed**: BH q within each family, chronological holdout classes (chosen before 2025 or on the first half, confirmed later with BH q among the chosen: `screens@4`, `signal-lab@4`, `quant@3`), cost scenarios (`execution.py`) |
| B10 | Initial load: 16 requests, 6.64 MB uncompressed (`data.json` 4.18 MB, `analyses.json` 2.03 MB loaded eagerly). | partly fixed: `data.json` 2.16 MB (from 4.18), analysis texts and statement items moved to per-company files, `reports.json` lazy; mobile load about 2 s (was 6.4 s; the bottleneck was live-price parsing). 2026-12-05: the statement status note (`fs`) and KAP profile link (`kap`), read only by the stock file, moved to `co/<CODE>.json`: `data.json` 2.16 → 2.00 MB (gzip 534 → 507 KB). Later on 2026-12-05: buyback and insider records older than 35 days (the list views look back at most 31) and the fund-sale, insider and SPK notice texts moved to `co/<CODE>.json` too: `data.json` 2.00 → 1.72 MB (gzip 507 → 434 KB); every list, feed, weekly and tape result is unchanged (old and new build compared in the browser). The remaining large fields (`sc`, `h`, `q`, `rep`, `ev_*`) feed the list and screens in full. The 750 KB target would need a columnar rewrite; deferred with measurements |
| B11 | No automated tests. | **fixed**: `tests/` (43 offline tests), `tests.yml`; `analyses.yml` publishes only when tests pass |
| B12 | Health checks measure age and counts only. | mostly fixed: data contract on every data file (`validationStatus`, coverage, limitations), per-company data confidence (`data-confidence.json`), health checks for AI-analysis currency, macro projections and price breaks |
| B13 | Off-calendar fiscal years (football clubs June–May; BANVT, IDGYO, KAYSE, MERKO, BALSU): KAP terms are fiscal, not calendar. | confirmed; flagged `offCalendar` in the registry and on the stock file |
| B14 | Backtests filled trades at limit-up / limit-down closes (3.0% / 1.4% of share-days) and screens filled a halted share at an earlier, stale close (master prompt §11). | **fixed** (2026-12-03; screens@5, signal-lab@6, quant@4): no buy at a limit-up close or on a session without a trade; a limit-down or halted sell waits for the first close off the limit and is marked at the last close if the data end first (never dropped, validator finding); rejected, delayed and unsold counts reported. The factor test applies the sell rule too since 2026-12-04 (quant@6; 1.0% of sells waited). A holding without a fill within 7 days after the next rebalance used to leave its quintile one rebalance early (look-ahead); since 2026-12-04 (quant@7) it is kept and valued at the close a sell would get (`quant.executor`, fixture tests); no case in the current cache, results unchanged |
| B15 | Daily backtests used closes not adjusted for cash dividends: a holding across an ex-date lost the dividend, so dividend payers (value, low volatility, quality) looked worse, and a large ex-date drop could read as a limit-down close. | **fixed** (2026-12-04; screens@6, signal-lab@7, quant@5; `research/dividends.py`): Yahoo cash-dividend events, backward total-return adjustment with no look-ahead, raw close kept for traded value and market cap, implausible events skipped and counted (2 of 1,108), checked against KAP notices. BIST 100 is a price index with no free total-return history: an estimated total-return benchmark is used from 2026-12-04 (100 largest shares' dividends; +1.73% vs the published 1.6-point gap over the last year). Open: gross dividends, no withholding tax |
| B16 | Point-in-time share counts took Yahoo split ratios that Yahoo never applied to the closes (TNZTP 763,587:1 on 2025-03-06: past market cap 7.6 × 10^5 too high, the largest company in every size ranking and index weight) and mis-timed bonuses: a bonus already in the statement before its ex-date counted twice (LINK 41:1, BERA, AGROT, … 2:1), or a split missing from a statement registered after it (AZTEK 10:1). | **fixed** (2026-12-04; `point_in_time.Shares`): equal paid-in capital across a split corrects the row on the wrong side by the ratio (23 companies; the next statement or today's count decides); a count still above twice a later one is not used (fallback to today's count, counted; 6 companies). Left: falls up to 1.6× (AYGAZ, PAMEL real decreases; ESEN, NATEN, AGESA, MAGEN 2021/12). Effect: factor value Q5 +17.7% → +17.2% a year, Graham screen −0.16 → −0.18%/month; other screens unchanged |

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
| A3 | SEC Form 4 / 13F produce nothing: `SEC_USER_AGENT` not configured. | needs owner action (below); health says `yapılandırma gerekli` |
| A4 | `backtest.py:81`: a missing next-month return is filled with 0 (a delisted share earns 0%). | **fixed** (2026-11-30): reported, not counted as 0% (0 cases today) |
| A5 | Backtests use today's S&P 500 members. | **fixed** (2026-11-30): point-in-time membership (`membership.py`); unpriced former members listed, so the bias is reduced, not removed (warning stays) |
| A6 | Pairs: 1,453 Engle-Granger tests at 5% without correction; hedge ratio and z-history fitted on the same window. | **fixed**: MacKinnon p, BH q, out-of-sample re-test with next-close fills, hedge stability (`pairs@3`) |
| A7 | Yahoo fundamentals not reconciled with SEC Company Facts. | blocked: needs `SEC_USER_AGENT` |
| A8 | History-free data branch keeps no statement vintages. | **fixed** (ABD 20261203-132614): append-only `statement-vintages.json` with a lost-store guard; versions from 2026-12-03 on |
| A9 | No automated tests. | **fixed**: `tests/` (5 tests), `tests.yml` |
| A10 | No data-error check of the Yahoo daily series (no price limit to test against). | **fixed** (`price_checks.py`, 20261203-122759; departed series 20261203-124111) |

## Required owner actions (updated 2026-12-03)
1. ABD: `gh secret set SEC_USER_AGENT --repo MehmetCiftciUniPD/abd-mercek` with an application name and a
   contact e-mail (SEC fair-access policy). The workflow reads the secret (masked in logs) and falls back
   to a repository variable.
2. BIST: `gh secret set EVDS_API_KEY --repo MehmetCiftciUniPD/bist-mercek` (free TCMB EVDS key) for CPI and
   the funding rate (real returns, the policy factor).
3. Releases no longer wait for a merge: `research/release.sh` fast-forwards `main` from the branch after the
   tests, with rollback branches (owner, 2026-11-30: "onay almana gerek yok, sadece geri dönülebilir yap").
   The scheduled "Mercek site geliştirme turu" task runs on that rule.
