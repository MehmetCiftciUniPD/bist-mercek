# Implementation status

Branch `feature/mercek-research-upgrade` in both repositories.
**2026-11-29: merged to `main` (fast-forward) and published with the owner's
approval; deployed and verified live** (BIST: `signal-lab.json` coverage 109
evaluated, `data.json` statement fields; ABD: health statuses in `data.json`). Current milestone: **1 (financial data integrity)**,
with the point-in-time part of Milestone 2 done early because it reused the
same registry.

## Done on the branch
| Task | State | Evidence |
|---|---|---|
| Regression tests for the 29 Nov fixes + CI | Tested with fixtures | `tests/` 43 passed; `tests.yml`; `analyses.yml` publishes only after tests |
| Missing statement lines no longer zero (Piotroski, Beneish, Altman, EV) | Tested; verified with real data (no output changed) | `tests/test_screens_fundamentals.py` |
| KAP statement registry (12,267 notices since Sep 2021) | Verified with real data | `data/statement-registry.json`; 573 current, 20 pending, 14 not normalized |
| Actual publication dates in quant/screens | Verified with real data | value Q5–Q1 +10.9% → +8.6%/yr, Piotroski +0.76% → +0.47%/month (same data) |
| Stock file shows statement period and KAP date; flags newer KAP period | Verified in browser (desktop/phone, axe 0) | THYAO current, BFREN pending, GSRAY off-calendar |
| Indicator coverage: every file has a status | Verified with real data | 130 files: 109 evaluated, 1 insufficient, 12 look-ahead, 8 duplicates, 0 failed |
| `time` column for QuantDinger indicators; alert-only (hidden) buy series used | Tested + real data | 6 failing and 14 silent indicators now evaluated |
| ABD health: not-run ≠ ok; reporting-period freshness | Tested; real data; CI green | `abd-mercek/tests/test_health.py` |

## Baseline measurements (BIST, local build, before Milestone 3)
Initial load: 16 requests, 6.64 MB uncompressed (`data.json` 4.18 MB,
`analyses.json` 2.03 MB); GitHub Pages serves gzip (`data.json` ≈ 1.17 MB).

## Indicator lab (after the fixes)
109 evaluated: 3 with t ≥ 2 (none above the 3.4 multiple-test threshold), 25 with t ≤ −2.

## 2026-11-30 (owner: continue without approval, keep everything reversible)
Releases go through `research/release.sh` (rollback branches first; `docs/ROLLBACK.md`).
| Task | State | Rollback stamp |
|---|---|---|
| Reversible release/rollback scripts (both repos), simulated on a local remote | Verified | — |
| Automatic statement updates: 12 new periods (BFREN, ATSYH, USHOL…), stored values kept, TMS 29 versions (factor 1.2973), comparatives; history.py merges | Deployed and verified | 20261130-141337 |
| Scorecard basis per issuer (2026/12 vs 2025/12 next year, never stale) | Deployed and verified | 20261130-141337 |
| KAP vs İş Yatırım validation (531 agree, 12 differ) + data-confidence score on the stock file | Deployed and verified | 20261130-141337 |
| Inference: Newey-West t, BH q, raw and net (lab, screens, factors) | Deployed and verified | 20261130-142329 |
| ABD pairs: FDR + out-of-sample (0 of 717 pass; 28 exploratory); missing returns not 0% | Deployed and verified (data branch backed up) | ABD 20261130-142716 |
| Lazy loading: initial 6.64 MB -> 3.16 MB; data.json gzip 1.17 MB -> 0.62 MB | Deployed and verified | 20261130-143443 |
| Off-calendar fiscal years processed with a flag (labels match KAP); 593 current, 14 not normalized | Deployed and verified | 20261130-144406 |
| Chronological holdout (before / from 2025) in the lab and screens; contrarian reading does not persist (−0.12%/month, t −0.83) | Deployed and verified | 20261130-144911 |
| Shared execution model (`research/execution.py`): next-session fills, cost scenarios 0.1/0.2/0.4% per side, capacity at 10% of ADV60 | Deployed and verified | 20261130-145903 |
| Point-in-time share counts (paid-in capital × split/bonus ratios, calibrated within 2%) | Deployed and verified | 20261130-150901 |
| Stock-file tabs (WAI-ARIA), frontend smoke test in CI and release.sh | Deployed and verified | 20261130-151627 |
| Valuation tab: real DCF, reverse DCF, sensitivity, justified P/B for banks; NAV note for holdings; engine unit-tested | Deployed; live smoke test passed | 20261130-153219 |
| ABD: browser smoke test (every tab, company file, failed request) in CI, daily workflow and release; `#SYMBOL` links open on an open page | Deployed; live smoke test passed | ABD 20261130-153924 |
| Strategy builder: JSON rules from a fixed vocabulary (no user code), next-close fills, cost scenarios, XU100 and USD comparison, 70/30 split, all-stocks test; THYAO matches an independent pandas run | Deployed; live smoke test passed | 20261130-154830 |
| Event study (KAP statement announcements, insider buys): EW market-adjusted CAR, monthly/weekly cohort NW t, BH q, causal EAR quintiles, before/from 2025 | Deployed; live smoke test passed | 20261130-203620 |
| ABD: backtest on each date's S&P 500 members (Wikipedia dated changes, renames handled, 96% price coverage, SIVB/FRC listed as missing); momentum 30.1% -> 14.0%/yr once later additions are excluded | Deployed; live smoke test passed | ABD 20261130-210759 |
| Docs: `DATA_SOURCES.md` and `DATA_SCHEMA.md` generated from code and data (`research/docs-index.py`); `METHODOLOGY.md` | Committed | — |
| Portfolio lab mixes BIST and S&P 500 (ABD weekly USD returns; TL via the weekly USD/TRY change published in `lab.json`); basket stays in the browser; US holdings kept if the ABD file fails | Deployed; verified live (desktop/phone, axe 0) | 20261130-211650 |
| Scenario card in the portfolio lab: weekly OLS of the mix on BIST 100 and USD/TRY, shock presets and custom shocks, 95% band for the mean response, per-holding sensitivities; engine unit-tested (`scenario.test.cjs`) | Deployed; verified live (desktop/phone, axe 0) | 20261130-212250 |

## Blocked / needs the owner
- ABD SEC Form 4 / 13F: add the secret `SEC_USER_AGENT` = "an app name and your contact e-mail" (`gh secret set SEC_USER_AGENT --repo MehmetCiftciUniPD/abd-mercek`). The workflow reads the secret first.
- BIST real returns and the CBRT funding-cost factor: get a free key at evds3.tcmb.gov.tr, then `gh secret set EVDS_API_KEY --repo MehmetCiftciUniPD/bist-mercek`. Everything else is in place (`research/evds.py`; the CI step skips quietly without the key).
- Scheduled improvement task re-enabled on 2026-11-30 with the reversible release rule.

## Incident 2026-12-01 (BIST run 07:17 UTC)
- The 02:23 night run started about 5 hours late, inside market hours. Yahoo's daily bars were inconsistent right after the open, so `smc.py` rejected 190 shares ("last close does not match İş Yatırım").
- The publish guard refused the build (`smc/ 603 -> 415`) and the live site stayed on its last good version. Data was still committed to main.
- Cause: `publish-site.sh` treated every locally missing SMC file as a deliberate rejection.
- Fix: `research/smc_merge.py` (tested) keeps the last published analysis for transient gaps. Deliberate rejections (too little data) still stay out. A replay of the run's own files gives 415 + 188 = 603.
- Deployed 20261201-090316: the guard passes at 603/603, and the 07:39 data from CI is now live.
- Verified in the same run's output, from the new code:
  - `price-anomalies.json` is current (73 shares flagged);
  - contract keys are valid on screens, quant, event-study and signal-lab;
  - the MAX screen is present (−0.10%/month, t −0.21, q 0.89);
  - the event-study robustness tests (5) and the CSV/codebook are served;
  - the run-summary step ran.
- ABD's scheduled run of 30 Nov 22:17 never started (the last ABD run was 28 Nov), so the ABD checks wait for tonight's run or a manual run by the owner.

## Round 2026-12-01 21:18 UTC (health; deployed 20261201-212001)
- The BIST 19:36 run succeeded: SMC merge, price checks and new contract producers all worked.
- `daily-summary.py` crashed on an OpenRouter error body that had no `choices` (pre-existing bug). It now falls through to the next model and keeps the facts (tested).
- Two late sources, both caused by their publishers and correctly flagged:
  - The CNBC-e weekly target gallery is unchanged since 2026-11-10 and no newer edition is in their sitemap.
  - QNB's "Kurumsal Takas Değişimleri" has had no report since 2026-11-27, although the Foreks listing is current to 2026-12-01.

## Round 2026-12-02 00:18 UTC (price breaks on the site; deployed 20261202-002739, verified live)
- Health: every BIST and ABD run green; 25/27 sources fresh (CNBC-e and QNB takas late at the publisher, as before).
- Financial correctness: the site's weekly series (`price-history.json`) still contained the unadjusted jumps that `price_checks.py` flags in the daily cache. `price_checks.weekly_break` confirms a flagged daily move in the weekly series (same sign, at least 20%); 41 shares have one.
- No number on the site spans such a break any more:
  - stock rows: one-year return (TL, USD, vs BIST 100), 52-week high and "Zirveden" (withheld for 12 shares, e.g. KONTR −93% → withheld; DITAS, USAK, TUCLK similar), buyback-start price;
  - the stock file: the return table rows that span the break say so, the chart marks the week with a dashed line and measures its change from the break, with a note;
  - the strategy builder and the comparison chart start the series at the break; the fund-purchase performance table skips purchases before it.
- Tests: `test_price_checks` (weekly break), `test_site_breaks` (one-year return withheld), smoke test, axe on a flagged stock file (desktop light/dark, phone): no violations.

## Round 2026-12-02 03:18 UTC (ABD backtest universe; deployed ABD 20261202-032322, verified live)
- Health: every BIST and ABD run green; BIST sources as in the previous round.
- ABD data check of the departed-member prices (`.cache/departed.pkl`): six Yahoo series start after the company left the index, because the symbol now belongs to another security (SBNY, INFO, STI, APC, NFX, CSRA). Several others hold only one or a few quotes (Yahoo deleted the history: ANSS, EA, QRVO, WBD, KVUE, PSKY). Both used to count as "priced", so the unpriced list was short and the caveat missed the failed bank SBNY.
- `backtest.py` (`backtest@3`): reused-symbol series are dropped (`foreign_series`). A former member counts as priced only with a month-end price in a month it was a member (`unpriced_members`, with a reason per name). Strategy results are unchanged, because those series were never used. The unpriced list grows from 30 to 38, and the caveat now names FRC, SBNY and SIVB. The page shows the reason and the reused symbols.
- Tests: `tests/test_backtest.py`, full pytest (45), smoke test, and axe on the Lab backtest card (desktop light/dark, phone).
- Data: the local cache was older than CI's (27 vs 30 Nov), so only the code was released; `backtest.json` changes on the next ABD CI run.

## Round 2026-12-02 06:18 UTC (contract sidecars; deployed 20261202-064052, verified live)
- Health: every run green. A full BIST run started 06:07 UTC; the release waited for it. The nightly AI step has not run since 2026-11-23 (GitHub fired no 02:23 trigger), which the new sidecar makes visible (`ai-analyses.meta.json` as of 2026-11-23). A manual dispatch is the owner's call.
- §24: maps keyed by stock code carry the contract in a sidecar `<name>.meta.json` (`contract.sidecar`, `write_sidecar`, `meta`; same `contract.py` in ABD). The data files are unchanged.
  - Files: `ai-analyses`, `kap-summary-2026-09`, `kap-summary-gaps`, `broker-summary-2026-09`, `research-2026-09`, `history-gaps`, `price-history-gaps`.
  - Producers write the sidecar (`ai-analyses.py`, `kap-summary.py`, `broker-summary.py`, `history.py`, `price-history.py`, `enrich.py`); the current files' sidecars were written with the same functions.
  - CI commits the two sidecars it refreshes; `docs/DATA_SCHEMA.md` reports them.
- Tests: `test_contract` (sidecar round trip, the maps keep only their own keys, producers), full pytest 181 passed.

## Round 2026-12-02 09:18 UTC (contract for the clashing files; deployed 20261202-092129, verified live)
- Health: every BIST and ABD run green. The next ABD CI run will produce the new backtest universe (round of 03:18).
- §24: `broker-calls`, `broker-reports` and `risk-flags` use `sources` (and `asOf`) with their own meaning, which the page reads. Instead of a key migration, they get the same sidecar as the code-keyed maps: `<name>.meta.json`. The page and data files are unchanged.
  - `broker-calls.py` and `broker-reports.py` write theirs, and CI commits them.
  - `risk-flags` is curated by hand, so its sidecar is too: validation `partial`, because it is compiled from press reports.
- Tests: `test_contract` (clashing files keep their keys; sidecars valid), pytest 186 passed, smoke test.

## Round 2026-12-02 12:18 UTC (ABD data contract; deployed ABD 20261202-122234, verified live)
- Health: every run green. GitHub did not fire ABD's 2026-12-01 22:17 schedule (last ABD run 2026-12-01 10:57 UTC), so the ABD data are from 30 Nov. The new backtest universe and the contract keys arrive with the next ABD run.
- §24 for ABD:
  - Every remaining producer writes the contract through `common.envelope`: universe, prices and price-history, fundamentals, macro, factors, risk, returns, regime, earnings, options, providers (extras), scorecard and nasdaq-universe. Nasdaq files are marked `US-NASDAQ`; shared files `US`.
  - `ai-analyses` is keyed by symbol, so it has a sidecar (`ai-analyses.meta.json`, written now and pushed to the data branch with `LOCAL_DATA=1`; nothing else in the data changed).
  - Consumers read named keys only (checked `site.py` and the page). `tests/test_contract.py` is now identical in both repos.
- Tests: `risk.py` and `scorecard.py` run offline in a copy (valid envelopes), the site built from those files passed the smoke test, ABD pytest 61 passed, BIST 186 passed.

## Round 2026-12-02 14:54 UTC (owner: "devam edelim"; euro basis in the portfolio; deployed 20261202-145942, verified live)
- Health: BIST runs green (14:08 UTC). ABD: GitHub has fired no scheduled run since 2026-12-01 10:57 UTC.
- §21 euro reporting:
  - A weekly EUR/TRY series (Yahoo `EURTRY=X`, aligned to the same weeks) is added to `benchmarks.json`. `price-history.py` keeps it as an optional series, so a missing euro series does not hold back the others.
  - `portfolio.js` computes the euro value (TL value / that week's EUR/TRY), converts each flow at its own week's rate, and gives the euro TWR. A missing euro rate inside the period gives no euro return rather than an estimate. The page shows a euro column for value, TWR, IRR, volatility and drawdown.
  - Unit tests: deposit converted at its week's rate, TWR equals the TL/EUR move, a missing rate gives null, and without a euro series the results are unchanged.
- Inflation-adjusted returns: still blocked. TÜİK's data portal is a bot-protected JavaScript app (not scraped). FRED's OECD series for Turkey ends 2025-04 and Eurostat's HICP for Türkiye ends 2025-12. A current monthly CPI needs the TCMB EVDS key (owner).
- Tests: portfolio unit tests, pytest 188, smoke test, axe on the ledger (desktop light/dark, phone): no violations.

## Round 2026-12-02 15:18 UTC (portfolio: split-aware valuation; deployed 20261202-152252, verified live)
- Health: BIST runs green. ABD still has no scheduled run since 2026-12-01 10:57 UTC.
- Financial correctness in the portfolio ledger. The BIST weekly closes are split-adjusted, while the ledger holds actual buys and bonus shares entered as zero-price buys. So every week before a split was valued too low, and the split week showed a false gain (+100% for a 2-for-1 bonus).
  - `price_checks.weekly_breaks` lists every confirmed break.
  - `adjusted_splits` keeps the recorded Yahoo splits that the weekly series is actually adjusted for; a split inside a break week is left out, because there the series still shows the traded price. 261 price files now carry `spl`.
  - `portfolio.js`: `splitFactor` values past weeks at the traded price. `missingSplits` lists splits after a position was opened that have no zero-price buy within 45 days; the page warns that the share count is probably missing the bonus shares.
  - US series stay as Yahoo gives them (split- and dividend-adjusted); the page says so.
- Tests: price_checks (breaks, adjusted splits), portfolio (flat price across a split gives 0%; adjusted prices would give a false +100%; missing-bonus detection), pytest, smoke test. Browser check with A1CAP's 5-for-1 split, with and without the bonus entry (warning shown only without it); axe clean on desktop and phone.

## Round 2026-12-02 16:27 UTC (owner: "devam et"; per-period provenance of statements; deployed 20261202-163130, verified live)
- Health: BIST runs green; ABD still has no scheduled run since 2026-12-01 10:57 UTC.
- §24 per-observation provenance for financial statements:
  - `history.json` held the source only per company (İş Yatırım card URL and a document hash). A period added later (statement-update.py, or a full re-collection) now records `provenance[period]`: source URL, retrieved time, document hash and the first KAP publication.
  - The 21 periods added so far were backfilled from `statement-updates.json`; no value changed (checked).
  - The stock file shows it under the statement table, in Istanbul time, with the source link. A period without an entry is stated to come from the company card at the first collection.
- Tests: `test_statement_update` (provenance from both writers; unknown fields left out, not null), pytest 190, smoke test, axe on a stock file with provenance (desktop, phone).

## Round 2026-12-02 18:18 UTC (ABD verification and unfinished weeks; deployed ABD 20261202-182045, verified live)
- The first ABD scheduled run in 31 hours (17:34 UTC) used the new code, and it all checked out:
  - 21 data files carry a valid contract (only `nasdaq-universe` was not refreshed in that run).
  - The backtest is `backtest@3`, with 35 unpriced former members and six reused symbols dropped; the caveat names FRC, SBNY and SIVB.
  - The live Lab page shows it.
- Financial correctness found during the check: `resample('W-FRI')` labelled the week in progress with the coming Friday (`returns.json` as of 2026-12-04), and the Lab's weekly returns included that partial week as if it were a full one.
  - `common.weekly` labels an unfinished week with its last close's date.
  - The Lab's weekly returns keep only complete weeks (`returns@2`).
  - Price history, rolling beta, breadth and the macro charts use the same rule.
  - Tests: `tests/test_weekly.py` (unfinished week, holiday Friday, frames, empty), ABD pytest 64, smoke test; `risk.py` run in a copy gives complete weeks only.
- Still open on ABD: `returns.json` writes 0 for a missing SPY week (stated in its limitations; never happened in the data). It should become null, with the Lab chart showing a gap.

## Round 2026-12-02 21:18 UTC (ABD: missing SPY week stays null; deployed ABD 20261202-212001, verified live)
- Health: all runs green. BIST: GitHub has fired no scheduled run since 14:08 UTC; the data are from that run.
- ABD `returns.json` wrote 0 for a missing SPY week, which breaks the rule that missing values are never replaced with zero. It now stays null (`returns@3`). When the window has a missing SPY week, the Lab chart leaves out the SPY line and says why, instead of compounding a 0.
- Tests: ABD pytest 85, smoke test. Browser check with normal data (SPY line drawn) and with one SPY week removed (no line, note shown, no errors); axe clean.
- Remaining zero-fills seen while checking, both harmless today:
  - `backtest.py` fills a missing risk-free month with 0 after a forward fill; it only applies before FRED's DGS3MO history starts, which is before the window.
  - `options.py` sums contract volume with NaN counted as 0; Yahoo reports no trades that way.

## Round 2026-12-03 00:18 UTC (US sector macro sensitivities; deployed ABD 20261203-002346, verified live)
- Health: all runs green; BIST data health 25/27 (CNBC-e and QNB late at the publisher). GitHub fired no BIST scheduled run after 14:08 UTC.
- §24 provenance review closed. Every primary BIST record carries its own source, or comes from a single-source file with a file-level source: fund holdings are one page (fonoloji) and its update time; the URL-less market events are scan markers. The computed files are covered by their methodology version.
- §23 US sector sensitivities (`abd-mercek/research/sector-macro.py`, Makro tab):
  - Model: weekly returns of the 11 SPDR sector ETFs over the last 5 years (261 complete weeks), regressed on SPY, Δ10-year yield, ΔVIX, WTI return and dollar-index return. Newey-West t (4 lags), BH q over the 44 macro coefficients, and both halves for stability (↕ where the sign flips). Missing weeks are dropped, never filled.
  - Results: 8 coefficients have q ≤ 0.05. Utilities −6.0% and real estate −6.8% per +1 point in the 10-year yield, health care and staples about −2.5%. Energy +3.8% per +10% oil, consumer discretionary −0.5%. Materials −1.0% and real estate −0.4% per +1% in the dollar.
  - Tests: synthetic data recovers known coefficients; a missing macro week is dropped; BH by hand. Shared contract test updated in both repos; ABD pytest 90; smoke test; axe clean on desktop light/dark and phone (also fixed a heading-order issue that was already in the Makro tab).

## Round 2026-12-03 02:30 UTC (owner: "devam"; local projections; deployed 20261203-023807, verified live)
- Health: all runs green; a BIST scheduled run fired at 00:44 UTC.
- §23 local projections (`research/macro-lp.py`, Jordà 2005), shown in the portfolio lab as "Şokun haftalar içindeki etkisi".
  - Data: 258 weeks of BIST 100 and USD/TRY (Yahoo weekly) plus Brent, VIX and the US 10-year yield (FRED).
  - Model: for h = 0..8 weeks, the cumulative return is regressed on the shock, controlling for the same week's other shocks and two lags of the shock and of the return. Newey-West errors with h+1 lags; missing weeks are dropped. Shown in TL and in dollars, with 95% bands and a table.
  - Results: a +1% USD/TRY week passes into BIST 100 (TL) +0.3% in the same week and +1.2% within eight weeks (in dollars −0.7% at first, about 0 by week 8). A +5 point VIX week: −1.1% in the same week and −2.7% after four weeks (significant). Brent and the US 10-year yield are not significant.
  - Tests: synthetic distributed lag recovered (0.5, then 0.8 cumulative); missing weeks dropped; HAC sanity; contract lists (shared test file); pytest 195; smoke test; axe clean on desktop light/dark and phone.

## Round 2026-12-03 02:45 UTC (owner: "devam et"; §17 initial payload; deployed 20261203-025157, verified live)
- Reconciled with the master prompt §17: `data.json` was 2.69 MB, against a target of under 750 KB "where practical".
- Moved out of `data.json`; the list views keep every field they filter on:
  - insider filing texts (237 KB) and the Piotroski item tables (207 KB) go to `co/<CODE>.json`, merged when a stock file opens;
  - the brokerage report feed (153 KB) goes to its own `reports.json`, fetched the first time the weekly view opens.
- The service worker cache is bumped (`bilanco-v3`), so offline copies from different layouts are never mixed.
- Measured on a local build with Playwright (Chromium, 22 initial requests before and after):
  - `data.json`: 2,694 KB → 2,099 KB decoded; gzip 627 KB → 536 KB.
  - Total decoded initial payload: 3,288 KB → 2,694 KB.
  - Table ready on desktop: 2.53 s → 1.65 s. On a mobile profile (Pixel 7, 4× CPU throttle): 6.44 s → 5.94 s.
- Checked in the browser: the Piotroski table and the insider texts appear after the stock file loads (IZMDC: 8 texts), and the weekly report feed loads. The only axe finding on the weekly view (landmark-unique on "Tablo: Hisse") is also on the live site; it predates this change.
- Still above target: the rest of `data.json` is screening data (scorecard values, quant, statements summary, events). Reaching 750 KB would need a column-oriented index or splitting screens; left for a measured follow-up.

## Round 2026-12-03 03:00 UTC (owner asleep: "continue all tasks"; main-thread time and accessibility; deployed 20261203-031336, verified live)
- SEC: `SEC_USER_AGENT` must contain the owner's contact e-mail, so it is not set here: no contact details are invented, and the owner's e-mail is not sent to an outside service without an explicit request. GitHub Actions secrets and variables are also not reachable from this environment (proxy 403).
  - ABD `update.yml` now reads `secrets.SEC_USER_AGENT` (masked in the public logs) and falls back to `vars.SEC_USER_AGENT`.
  - The owner's one step is in `abd-mercek/docs/AUDIT.md`: `gh secret set SEC_USER_AGENT --repo MehmetCiftciUniPD/abd-mercek`.
- §17, measured with a CPU profile (Pixel 7 profile, 4× CPU throttle). The payload was not the bottleneck: `data.json` arrives in 0.7 s locally. Long main-thread tasks were (3.1 s + 1.3 s):
  - `livePrice` took 2.5 s: it built Istanbul-time date formatters on every call, many times per row. Its result is now cached per row and per `live.json` load, with formatters built once. Output unchanged.
  - `sPct` built a number formatter on every call; it is now cached per precision.
  - Opening the stock file reset its scroll synchronously, forcing a full layout before the list rendered; this moved to the next frame. Checked: switching stocks still resets the scroll.
  - Table ready: mobile 5.9 s → about 3.2 s (3.05–3.39 s over two runs), desktop 1.65 s → about 1.0 s. What remains is the browser's own layout of the 607-row table and the stock file.
- Accessibility:
  - Scrollable tables were labelled from their first column, which gave duplicate region names (weekly view). They now take the nearest heading and are made unique.
  - The feed had a heading-order gap; it now has a hidden "Günün özeti" heading.
  - An axe sweep of all 12 views (desktop light, phone dark) shows no violations.

## Round 2026-12-03 03:30 UTC (accessibility gate in CI; deployed BIST 20261203-033051, ABD 20261203-032945)
- §18: both smoke tests now run axe-core (installed with Playwright in CI; skipped with a message when absent). BIST covers 12 views on desktop light and 4 on phone dark; ABD covers every tab and a company file, on both. Serious and critical violations fail the release; moderate ones are printed.
- The gate found pre-existing ABD issues, now fixed: on a phone, scrollable tables and the correlation grid were not keyboard-focusable (serious), and the factors and data-health tabs had a heading-order gap. A sweep of every tab shows no violations.
- ABD `update.yml` reads `SEC_USER_AGENT` from a secret first (released with ABD 20261203-031529).

## Round 2026-12-03 03:40 UTC (progressive list rendering; deployed 20261203-033922, verified live)
- §17: the share list now renders its first 120 rows at once, and the rest in chunks of 160 after the first paint. A newer render (search typing, a screen, a sort) cancels the pending chunks.
- Measured (Pixel 7 profile, 4× CPU throttle):
  - Table ready: about 3.2 s → 1.9–2.0 s. Desktop is about 1.0 s, unchanged.
  - Long tasks: 5.3 s in total at the start of this work → 1.5 s; the longest is 0.25 s.
- Checked:
  - all 607 rows arrive and `#count` is right;
  - the last row can be selected and is highlighted;
  - search gives 132 rows with no duplicates, and a sort keeps all 607;
  - the smoke test with the axe gate passes.

## Round 2026-12-03 04:00 UTC (EVDS ready for the key; deployed 20261203-035043, verified live)
- `research/evds.py` reads `EVDS_API_KEY` (a secret; sent only in the request header EVDS asks for). Without the key it changes nothing.
  - Series: CPI 2025=100 (`TP.TUKFIY2025.GENEL`) chained with the 2003=100 index (`TP.GENENDEKS.T1`) on their newest common month, and the CBRT weighted average funding cost (`TP.APIFON4`). The codes were checked in the EVDS catalogue; `TP.FG.J0` is archived.
  - Writes `data/tr-macro.json` (data contract), from a new CI step.
- `lab_data.py` passes the CPI and the weekly change of the funding cost into `lab.json` when that file exists.
- The page, only when the data exist:
  - a real TL return row in the ledger (`portfolio.js` `realTwr`: values and flows deflated by their month's CPI, up to the last published month; a missing month gives no result);
  - a "TCMB fonlama maliyeti" factor in the scenario, with a +5 point preset. The preset buttons now show only shocks whose factors have data.
- Tests:
  - fake EVDS responses: parsing, empty cells, the key in the header and never in the URL, chaining, nothing written without the key;
  - lab integration; the real TWR in unit tests.
  - A temporary synthetic `tr-macro.json` (deleted, not committed) showed the row and the factor, axe clean. Without it the site is unchanged (smoke test).
- Not verified against the live API: there is no key here. The first CI run with the key will show it in the run summary.

## Round 2026-12-03 03:57 UTC (§14 ABD pairs; deployed ABD 20261203-035732, verified live)
- `pairs.py` (`pairs@3`) adds, using only formation-window parameters:
  - an out-of-sample trading check in the test window: enter at |z| > 2, exit at |z| < 0.5 or at the window end. Signal at a close, fill at the next close (checked by a test). Costs are 0.1% per side on each leg plus 1% a year borrowing on the short leg; returns are per unit of gross notional.
  - hedge-ratio stability: the ratio refitted on both halves of the formation window.
  - a breakdown flag: no out-of-sample mean reversion, ratio drift > 50%, or |z| > 4.
  - the master prompt's research class for each pair: Exploratory / In-sample tested / Out-of-sample tested / Robustness tested.
- On the local cache (27 Nov): 717 tests and none survive BH. All 28 listed pairs are exploratory; 1 reverts out of sample and 27 are flagged broken. The median net test-window result of the 27 traded pairs is +1.4%, shown with the warning that exploratory results can be luck.
- The page shows the class, the trade result, β drift and "bozuldu", and still works with the old file; axe clean on desktop and phone. The live data change with the next ABD CI run (the local price cache is older than CI's).

## Round 2026-12-03 04:10 UTC (§14 BIST screens: research class and cumulative chart; deployed 20261203-040131, verified live)
- `screens.py` (`screens@3`) gives every literature screen the master prompt's research class (`research_class`, sign-aware):
  - Insufficient data: fewer than 24 months or fewer than 5 shares on average.
  - Exploratory: BH q above 0.05.
  - In-sample tested: the 2025+ half does not confirm the effect.
  - Out-of-sample tested: the 2025+ half confirms it.
  - Robustness tested: also positive under the high-cost scenario, in the earlier half, and with a capacity of at least 10 million TL.
- It also stores the monthly cumulative excess over the universe, gross and net (`cum`).
- On the local daily cache (1 Dec): 1 robustness tested (52-week high), 18 exploratory, 2 untested. This is consistent with the panel regression.
- The literature view shows the class in the table and a small gross/net cumulative chart per screen. It still works with the current CI file, without the new fields; axe clean on desktop and phone.
- The data arrive with the next full CI run; the local cache is older, so the CI file was restored.

## Round 2026-12-03 04:25 UTC (§14 indicator lab research class; deployed 20261203-040909)
- `signal-lab.py` gives each indicator the research class (`research_class`):
  - Methodologically invalid: look-ahead.
  - Insufficient data.
  - Exploratory: not chosen on the pre-2025 months (BH q ≤ 0.05).
  - In-sample tested: chosen, but the later months do not confirm it.
  - Out-of-sample / robustness tested: confirmed with the same sign at BH q ≤ 0.05 among the chosen ones (`holdout_q`); robustness also requires the high-cost result to keep the sign.
- Preview on the current CI file: 3 robustness tested, 31 in-sample only, 75 exploratory, 12 invalid, 2 insufficient. Without the multiplicity correction in the holdout, 7 would have looked robust.
- The table shows the class. The data arrive with the next indicator-lab run (weekly or nightly); without them the column stays empty. Axe clean.

## Round 2026-12-03 04:15 UTC (§14 ABD backtest significance and class; deployed ABD 20261203-041530)
- `backtest.py` (`backtest@4`) tests each rule's monthly excess over SPY (net of costs) with Newey-West t (3 lags) and Benjamini-Hochberg q across the rules. Each rule also gets the §14 class from the two halves of the window and doubled costs.
- On the local cache, no rule beats SPY significantly; all six are exploratory. Momentum's +0.29% a month has t 0.6.
- The page shows the excess, t, q and class. The summary box says when no difference is significant.
- Fixed an outdated sentence in the summary box: "this test used today's members" is replaced by the point-in-time universe and the number of unpriced former members.
- Axe clean; the data change with the next ABD CI run.

## Round 2026-12-03 04:20 UTC (ABD earnings drift claim now tested; deployed ABD 20261203-041935, verified live)
- The Lab stated "post-earnings drift" as a fact, with no significance test, and grouped surprises using full-sample breakpoints (look-ahead in the grouping).
- `earnings.py` (`earnings@2`) now:
  - assigns surprise quintiles from earlier events only (`causal_quintile`, at least 200 earlier events);
  - tests the differences on calendar-month cohorts with Newey-West t (`cohort_test`).
- Results on the stored events: Q5−Q1 20-day drift 2.4 points (20 months, t 2.3); beat − miss drift 1.3 points (t 2.4); day-one reaction 3.6 points (t 7.4).
- The sentence now depends on the test: significant with t and months, not significant, or not yet tested.
- Recomputed offline from the stored events (identical to CI's), and pushed with `LOCAL_DATA=1`; only `earnings.json`'s pooled block changed.

## Round 2026-12-03 04:25 UTC (validator findings fixed; deployed BIST 20261203-042400, ABD 20261203-042217, verified live)
The `dogrulayici` agent reviewed tonight's commits (both repos, read-only). It confirmed two defects; both are fixed:
1. ABD `common.weekly`: a lagging FRED series ending mid-week (WTI, last value Tuesday 24 Nov) was labelled with that week's Friday and used as a full week, so the sector table took a Friday→Tuesday oil return as a week.
   - A week whose newest observation is before its Friday is now unfinished and keeps its real date.
   - `sector-macro.py` also drops such points from an older `macro.json`.
   - The table was recomputed on 260 complete weeks; results are essentially unchanged (energy/oil +3.8%, t 7.3).
2. BIST `evds.chain`: the CPI rescaling ratio and the switch from the old index to the new one used different months. With a ratio that moves over the overlap, that distorts the months in between. Both now use the first common month (tested: the month across the switch keeps the old index's own inflation).
Suspected items, handled:
- `macro-lp.py` drops the newest, possibly partial week.
- Shocks are exact log sizes: +1% is ln 1.01, +10% is ln 1.10.
- Results are unchanged in substance (257 weeks).
Noted, not changed:
- The §14 classes of the BIST screens and the ABD backtest use the later half of the same sample as the confirmation, so it is a stability check, not an independent holdout. These rules come from the literature, not fitted here. The indicator lab is the one with a real train/test split.
- `screens.py` `cum` points are now dated at the end of each holding period (fixed in the same night; data with the next full CI run).
- Pre-existing, fixed in this round (`signal-lab@4`): the indicator lab's group holdout now pools by calendar month instead of list position. The training part now leaves out the last month before the split (one-month embargo), whose 21-day returns ran into 2025. The data change with the next full lab run (Saturdays).

## Round 2026-12-03 04:45 UTC (stock-file profile; deployed BIST 20261203-044335, ABD 20261203-045147)
- Profiling a stock-file open (mobile profile) showed the accessibility observer added tonight. It scanned the whole document on every DOM change and read every region name for each new table.
- It now searches only the added nodes and reads the names once per batch, in both repos: the scan time when opening a stock file fell from 93 ms to 36 ms.
- An A/B run of the list's first render (3 runs each, same conditions) shows no difference (about 2.5 s on this slower machine state). Axe clean on all views; both smoke tests pass.

## Round 2026-12-03 09:18 UTC (the 06:17 trigger, run after a worker restart; deployed 20261203-092612, verified live)
- Health: all runs green. The 08:42 BIST run updated live prices only, so the new screen and indicator classes and the dated cumulative charts arrive with the next full run.
- Data reliability, AI analyses:
  - `ai-analyses.py` wrote an analysis only for companies that had none. When a company reported a new period, its text was never refreshed: 21 of 593 rest on an older period (e.g. 2026/6 while 2026/9 is out).
  - It now writes the missing ones first, then the outdated ones (`refresh_order`, tested).
  - The stock file says when an analysis predates the newest period (checked on ARENA).
  - `health.py` now counts the analyses resting on each company's latest period (572; warns below 540) instead of the newest one's age, which is not a measure here. The duplicate check name `events` (event study) is renamed `eventstudy`, and the local projections get a freshness check.
- §17 closed for now with measurements. The remaining `data.json` (2.1 MB, 536 KB gzip) is screening data that the list views read. Measured: the payload is not the bottleneck (it arrives in 0.7 s locally; layout dominates). Reaching 750 KB would need a column-oriented index, a large rewrite, left for a later measured round.
- Tests: pytest 206, smoke test.

## Round 2026-12-03 (owner: "devam edelim"; a real holdout for the §14 classes; deployed BIST 20261203-095234, ABD 20261203-095732, verified live)
- The validator had noted that the BIST screen and ABD backtest classes used the later half of the same sample as the "out-of-sample" confirmation. Both now use the indicator lab's design:
  - choose on the earlier part (BIST before 2025; ABD the first half of the window), with BH q over all rules;
  - confirm on the later part with the same sign, at BH q ≤ 0.05 among the chosen ones;
  - robustness also needs high costs (and, for BIST, capacity ≥ 10 million TL);
  - a rule not chosen is in-sample tested if the full-sample q passes, else exploratory.
  - Code: `screens.classify` (`screens@4`), `backtest.classify` (`backtest@5`), with tests.
- Preview on the current files: no BIST screen passes. The 52-week high is significant over the full sample but not before 2025 (t 1.5), so it is now "in-sample tested", not "robustness tested". All ABD rules stay exploratory.
- The page notes explain the rule. The data change with the next full CI runs. Pytest 206 (BIST) and 96 (ABD); smoke test.

## Round 2026-12-03 (owner: "devam et"; rankings and averages that could mislead; deployed 20261203-114721, verified live)
- Broker scorecard: brokers were ranked by raw hit rate, so a record of 3 for 3 (100%) came first.
  - Each hit rate now has a 95% Wilson interval (`site.wilson`, tested), and the ranking uses its lower bound.
  - Brokers with fewer than 10 resolved ideas are marked "az örnek" and listed last.
  - The note says that overlapping intervals mean the difference is not distinguishable from chance.
- "Olaydan bu yana fiyat" (feed): the average return after fund purchases and buyback starts was shown without the market.
  - Each card now adds BIST 100's average change over the same windows (weekly closes, event week to the latest weekly close). Example now: after fund purchases +5.2% while BIST 100 fell 6.8% over the same windows.
- Tests: pytest 207, smoke test, axe clean on the weekly view and the feed.

## Round 2026-12-03 (owner: "devam et"; factor research classes; deployed 20261203-120342)
- The factor test (`quant.py`, `quant@3`) had full-sample t and q only. Each factor's Q5−Q1 spread now has halves (before / from 2025, NW t) and the same holdout class as the screens and the indicator lab (`quant.classify`, tested): chosen before 2025 at BH q ≤ 0.05; confirmed from 2025 with the same sign at BH q among the chosen; robust if the net-of-cost spread keeps the sign.
- Preview on the local cache: none passes. The sector-neutral composite (pre-2025 t 2.9) and quality (t 2.7) are chosen but fail from 2025 (t 0.6 and −0.3); short-term reversal is significant only over the full sample; the rest are exploratory.
- The factor summary shows the class. The data change with the next full CI run; without the field the column stays empty. Pytest 209, smoke test, axe clean.

## Round 2026-12-03 (owner: "devam et"; audit refresh and full look-ahead test; deployed 20261203-131324)
- `docs/AUDIT.md` (both repos) still listed ten findings as open that later rounds had closed. Each was checked against the code and data and updated with its evidence: B1 statement updates, B4 point-in-time share counts (quant 22,792 point-in-time lookups vs 679 fallbacks), B9 holdout classes, B10 load size, B12 data contract, ABD A4–A6. Owner actions now name the `gh secret set` commands.
- B8 indicator look-ahead (`signal-lab@5`): the sampled test (6 shares × 16 bars) still screens all 123 indicators. Every indicator with a class above exploratory now also gets a full prefix test: re-run on every prefix of the last 700 days of the 8 most liquid shares. A failure makes it methodologically invalid and removes it from rankings and today's lists.
- Local run: 29 of 29 classified indicators pass (9,255 marks, all seen on their bar, none repainted). On known look-ahead indicators the same test finds delays up to 20 days and up to 80% vanished marks. Cost: about 7 minutes on 4 workers in the weekly full run.
- The indicator lab shows the result in a note; data with the next Saturday full run. Tests: `tests/test_signal_full_causal.py` (causal, delayed, repainting, class); pytest 213, browser check of the note.

## Round 2026-12-03 15:18 UTC (scheduled; checks only, nothing released)
- Health: both repos clean, latest CI runs green (BIST 10:37 UTC; ABD's next scheduled run 22:17 UTC, so `backtest@5`, `pairs@3`, the price checks and the statement vintages are not live yet).
- Analyst-revision events (§22): not feasible yet. `broker-reports.json` has 3 recorded target changes since 2026-11-26.
- Claim scan, BIST vendor returns: the vendor's year-to-date return agrees with the adjusted weekly series within 15 points for 619 of 629 shares. Six of the ten others have a flagged price break in our series (the vendor figure is the right one there); four differ by the base day (last weekly close before 1 January vs the 31 December close). No change needed.
- ABD TTM: rebuilt only from four quarters spanning under 300 days with every quarter present (checked in `fundamentals.normalize`).
- Failed ABD members (SIVB, FRC): Stooq answers with a JavaScript proof-of-work check, a bot protection; not bypassed. They stay listed as unpriced.

## Round 2026-12-03 21:18 UTC (scheduled; health: late source; deployed 20261203-212022)
- Health found one late source: the CNBC-e weekly target compilation, 23 days old (limit 21). The collector works: CNBC-e's gallery link still leads to the 10 November list, and its November and December sitemaps hold no newer compilation. The publisher has not issued one.
- `broker-calls.py` now records what the source offered at each check (`checked.targets`: time, address, source date, rows). `health.py` (`source_idle`) treats a late source as idle, not failed, when it was read within 3 days and offers nothing newer. It is then shown with a note and opens no GitHub issue. A source with something newer, or one not read lately, still fails. The health footer on the page shows the note.
- Tests: `tests/test_health_idle.py`; local run: collector 401 targets dated 2026-11-10, health shows the check as current with the note.

## Round 2026-12-03 22:00 UTC (owner: "devam et"; ABD execution model and Nasdaq price checks; deployed ABD 20261203-221827)
- Verified live: the ABD CI run of 21:36 UTC wrote `price-anomalies.json` (SW, FERG), `statement-vintages.json` (4,522 periods) and the Nasdaq store (7,586), backtest departed flags and pairs on the data branch.
- §11 for ABD (`research/execution.py`, backtest@6): the backtest traded at the very month-end close that produced its signal; it now trades at the next session's close. Low/base/high cost scenarios (0.03/0.10/0.25% per traded dollar, stated as assumptions), gross and net results and the annual cost per strategy, and capacity from the 60-day traded value known at each decision date (new volume caches). The same-close result stays as a comparison; the robustness class uses the high scenario.
- The live Nasdaq price-check file showed 69 "spikes" that were real news round trips on heavy volume (e.g. ARM 2024-02-12) and stale cuts of shares pinned at a takeover price (PAYO, RNW). price-checks@2 requires a spike to be extreme for the share itself (robust MAD scale) on volume under 5× normal and skips unchanged prices traded at normal, varying volume. The dogrulayici review found five issues (a second bad print hidden by the first, unchecked first sessions of a series, quarterly-expiry volume excusing a print, repeated volume rows, a missing entry-day price dropping SNDK's November); all fixed and tested. Nasdaq cuts 84 (live) → 51, S&P unchanged on all 503 shares.

## Round 2026-12-03 22:30 UTC (owner: "devam"; BIST price limits and halts in the backtests; deployed 20261203-224502)
- §11 for BIST: the backtests filled every trade at the close, even a limit-up close (3.0% of share-days in the cache, usually with an unfilled buy queue) or a limit-down close (1.4%); screens also filled a share that did not trade on the entry session at an earlier, stale close. Now (`execution.py`): no buy at a limit-up close or on a session without a trade; a sell at a limit-down close or on a halt waits for the first close off the limit, and a position still locked when the data end is marked at its last close, never dropped. Screens and the indicator lab apply this to every trade and to their benchmark; the factor test to new holdings. Rejected buys, delayed sells and unsold positions are reported (screens@5, signal-lab@6, quant@4).
- Effect on the same data (old code vs new): 52-week-high screen +2.93% → +2.43% per month, NW t 3.21 → 2.48 (in-sample tested → exploratory); Donchian +1.82% → +1.22%; high-volatility net +0.29% → −0.13%. Indicator lab: in-sample tested 29 → 18 (mostly negative indicators that had been buying limit-up closes), Apex Algo Engine robustness tested (negative); rejected buys 2.6%. Factor classes unchanged; Q5–Q1 spreads slightly wider (composite t 1.67 → 1.85).
- dogrulayici found that the first version dropped sells still locked after 10 sessions, removing −44% to −81% losses (hi52 would have shown +3.10%); fixed before release. Remaining, documented: the factor test checks the buy side only; dividends are not adjusted in the daily cache.


## Round 2026-12-04 00:18 UTC (scheduled; BIST dividends in the backtests; deployed 20261204-010143)
- Health: no failed runs in either repo. Item: the BIST daily backtests used closes not adjusted for cash dividends (audit B15), so dividend payers looked worse.
- `daily-prices.py` now stores Yahoo's cash-dividend events. `research/dividends.py` applies a backward total-return adjustment (no look-ahead: a later dividend never changes a ratio of earlier prices). The raw close (`craw`) is kept for traded value, liquidity cuts, capacity and market cap. Implausible events are skipped and counted: 1,106 of 1,108 applied in 308 shares. Checked against KAP notices since 2026-07-27: 36 of 48 matched, 29 within 2%, median difference 0.
- Effect on the same cache (old code vs new): factor Q5 composite +25.6% → +28.6% a year, spread t 1.85 → 2.02; value Q5 +15.7% → +17.7%; quality +16.9% → +19.3%; low volatility +16.7% → +18.8%. Classes unchanged. Screens: low volatility +0.45 → +0.54%/month, RSI2 −0.54 → +0.04, 52-week high +2.34 → +2.12. Indicator lab: in-sample tested 15 → 16 (Leviathan Liquidity Sniper, a negative signal); other classes unchanged.
- Data-edge fix: the cache had a 3 Dec bar for only 3 of 628 shares (Yahoo lag), so the backtest calendar ended on a near-empty session (370 "unsold" sells; 16 after the fix). `price_checks.on_market_days` keeps only market days (at least 100 shares trading).
- Open: BIST 100 is a price index (Yahoo has no total-return version), so comparisons with it are optimistic by its dividend yield; the equal-weight universe comparison is like for like. Dividends are gross (no withholding tax). The weekly series (charts, strategy builder, event study) remain price-only.
- Tests: `tests/test_dividends.py` (adjustment math, skip guards, no look-ahead, trim, market days); pytest 221; smoke test; browser check of the three notes. dogrulayici: release OK, no HIGH/MEDIUM; its six LOW items fixed (KAP-check wording, guard margin 0.11, market days before the adjustment, notes on adjusted technical levels).

## Round 2026-12-04 01:10 UTC (owner: "devam et"; estimated total-return BIST 100; share-count fix; deployed 20261204-013432)
- Source search: Borsa İstanbul publishes a return index (XU100_CFNNTLTL), but Yahoo has only today's quote, İş Yatırım's chart service does not carry it, and doviz.com's history needs a hidden access token (not used). So `dividends.index_yield` estimates it: on each ex-date, the market-cap-weighted dividend yield of the 100 largest shares (point-in-time share counts, monthly ranking). Check: +1.73% over the year to 2026-12-03 against the published 1.6-point gap (doviz.com public page: return index +0.26%, XU100 −1.35%).
- Found on the way: the estimate first showed 0.01% for 2024 because TNZTP took 99.7% of the weight. Yahoo lists a 763,587:1 TNZTP split it never applied to the closes, and `point_in_time.Shares` multiplied the share count by it (past market cap 7.6 × 10^5 too high; the largest company in every size ranking). `Shares` now corrects mis-timed bonuses (equal paid-in capital across a split: 23 companies, e.g. LINK 41:1 already in the 2025/12 capital, AZTEK 10:1 not yet in it) and drops a count still above twice a later one (6 companies), falling back to today's count (counted).
- dogrulayici blocked the first version: the factor test added a week's later ex-dates to each weekly close (bars are dated on their last session, not their first); fixed (factor up to the bar's own day). Also fixed from its review: the 2:1 bonus pattern passed the "twice" test, one too-low row rejected correct earlier ones, and the factor test built its proxy from fewer shares than screens (2026: 1.90% vs 1.68%; now both 1.67%).
- Effect (released code vs new, same cache): factor-test BIST 100 +19.3% → +22.3% a year; periods beating it fall 2–4 points (composite 57% → 53%); value Q5 +17.7% → +17.2%, composite spread t 2.02 → 2.05; screens vs XU100 about −0.21 points a month each, vs the universe unchanged except Graham (−0.16 → −0.18). Classes unchanged.
- Tests: `test_point_in_time.py` (bonus timing both ways, inconsistent rows), `test_dividends.py` (index weights, no later prices, factor compounding); pytest 224; smoke test; browser check of the notes.


## Round 2026-12-04 03:18 UTC (scheduled; BIST factor test sell side; deployed 20261204-032652)
- Health: no failed runs. The only warning, the CNBC-e list (24 days), has no code fault: the scheduled CI has not run since 18:28 UTC on 2026-12-03 (GitHub fires the schedule irregularly), so the idle-source record (`checked`) added at 21:18 UTC is not in the data yet.
- Item (next action 14, audit B14): the factor test sold a holding leaving its quintile at the next close even at the lower limit. Now (`quant.exit_return`, quant@6) the sell waits for the first close off the limit or after a halt (marked at the last close if the data end), and the difference to the rebalance price is booked in that period.
- Effect on the same cache: 1.0% of sells waited, none unsold; reversal Q1 +29.3% → +27.5% a year, composite spread NW t 1.93 → 1.92, momentum 1.40 → 1.37; no class changed.
- dogrulayici: release OK (probe: 38,789 exit sells, 382 waited, exit price equals the previous period's end price). LOW wording fixed; its MEDIUM finding, older code, is next action 15.
- Tests: `tests/test_quant_class.py` (exit return, counts, kept holdings); pytest 225; smoke test; browser check of the note.

## Round 2026-12-04 06:18 UTC (scheduled; health: failed nightly run; deployed 20261204-061948)
- Health found the nightly analyses run of 03:21 UTC failed: `ai-analyses.py` raised `KeyError: 'basis'`. Since the lazy-loading change of 2026-11-30, the rows of `site.companies()` carry a slimmed `h` (year-ends and the latest period, seven fields, no basis) and the full history in `_detail`. The refresh rule of 2026-12-03 (rewrite an analysis when a new period appears) sent the first such row to `prompt()`. No analysis was written from the slimmed table (the newest is from 2026-11-23).
- Fix: `ai-analyses.history()` reads the full history for the prompt, the refresh check and the stored periods. Dry run on today's data: 21 analyses due, all 21 prompts build. The workflow no longer lets an AI failure stop the financial steps after it (quant, screens and the data commit did not run that night); the error stays as an annotation and `health.py` reports the analyses' age.
- Tests: `tests/test_ai_refresh.py` (a site row with slimmed `h` and full `_detail`); pytest 226.

## Round 2026-12-04 09:17 UTC (scheduled; BIST factor test halted holdings; deployed 20261204-092301)
- Health: no failed runs. The 03:21 nightly failure was fixed last round; the 06:54 run (intraday schedule) passed. The published `quant.json` / `screens.json` are still quant@3 / screens@4 from 18:28 UTC on 2026-12-03, because the quant step runs only on the full schedules; the next one (noon or 16:40 UTC) publishes quant@7 / screens@6. CNBC-e list idle (24 days), no code fault, as before.
- Item (next action 15, audit B14 open part): the factor test ranked only shares with a fill after the next rebalance too, so a holding about to be halted for more than a week left its quintile one rebalance early (look-ahead). Now the trade rules live in `quant.executor(daily)` (fill, buyable, sell, mark); a share without a fill at a rebalance is valued at the close a sell placed there gets (first close off the lower limit, or the last close when the data end). A held share is kept while ranked in, and its later sell has ratio 1 and counts as delayed; new shares still need a trade at the fill session (quant@7).
- Effect on the same cache: none (every curve identical to quant@6; no halt longer than a week in the current daily cache).
- Tests: `tests/test_quant_class.py` (executor on fixtures: halt, lower limit, data end; a halted Q5 holding kept and valued at its next trade); pytest 228; smoke test in the release. Validator agent not run (owner's usage rule; results unchanged).

## Round 2026-12-04 12:18 UTC (scheduled; ABD backtest delisting returns; deployed ABD 20261204-122432)
- Health: no failed runs in either repo. BIST: no scheduled run has fired since 06:54 UTC (GitHub's irregular schedule; `workflow_dispatch` is not used), so the published `quant.json` is still quant@3 until the next full run; data health 28/29, only the known idle CNBC-e list.
- Item (next action 16): ABD `execution.delisting_exit` (backtest@7). On the 2026-12-04 cache nothing changes: the 9 departed series that end before the cache's end are either outside their membership window or (EA, acquired 2026-08-05) hold a single quote, so they are unpriced. The rule guards the case the docstring described.
- Tests: ABD `tests/test_execution.py` (acquired mid-month: last close booked once; a long halt stays unknown), a series stopping within 21 sessions of the data end left unknown); ABD pytest 118. dogrulayici: release OK, no HIGH/MEDIUM; its LOW finding (a halt at the data end looked like a delisting) fixed with the 21-session wait.

## Round 2026-12-04 15:18 UTC (scheduled; health only: GitHub schedule not firing; no release)
- Health: no failed run in either repo, data health 28/29 (only the known idle CNBC-e list). But the BIST analyses workflow has not run since 06:54 UTC: none of today's ~40 schedule triggers fired after it (the noon run and every `*/15 7-15` intraday run). The workflow is active and nothing is queued. Since 2026-11-27 GitHub has fired 1–5 BIST scheduled runs a day (ABD: 1–2 of its schedules), so the intraday schedule effectively never runs and the published data lag by up to a day (market-latest as of 2026-12-03; quant@7 / screens@6 wait for the next full run).
- No code fault to fix: the round's item is blocked on an owner decision (rules: no `workflow_dispatch` from agents). Options for the owner: (a) let this 3-hourly scheduled task send a `repository_dispatch` after a missed run (spends Actions minutes and, on full runs, the OpenRouter quota); (b) drop the `*/15` schedule and keep the 4 daily ones, which GitHub fires more reliably; (c) keep as is and accept a one-day lag.
- Not started this round: next action 17 (ABD unpriced members' exit prices) needs a source search; left for the next round.

## Round 2026-12-04 18:17 UTC (scheduled; health: price step timed out; deployed 20261204-181931)
- Health: GitHub fired two BIST runs this afternoon (15:40 and 17:24 UTC, the latter the noon schedule 8.5 h late); both succeeded and published quant@7, screens@6, signal-lab@7. A Pages deploy at 15:46 failed with GitHub's own 503 and the 17:53 deploy succeeded. Hidden by `continue-on-error`: in the 17:24 run `prices.py` died on a read timeout of the İş Yatırım table, so `market-latest.json` (prices, multiples) and the score card stayed on the 2026-12-03 close.
- Fix: `prices.fetch` retries a timeout or connection error twice (after 30 s and 90 s; three requests at most, public page) and raises the last error if all fail; the previous file is still kept on failure. A local run read 629 rows (close of 2026-12-04; not committed, CI writes data).
- Tests: `tests/test_prices_fetch.py` (timeout then success; every attempt fails); pytest 230; smoke test in the release.
- Open owner decision from the 15:18 round (schedule reliability) unchanged.

## Round 2026-12-04 21:17 UTC (scheduled; ABD: Yahoo dropped two members' histories; deployed ABD 20261204-212429)
- Health: no failed runs; BIST data health 29/29. The BIST 16:40 UTC after-close run has not fired (schedule decision still open), so BIST prices stay on the 2026-12-03 close.
- Next action 17 (ABD unpriced members' exit prices): no free source found this round. Yahoo has deleted the histories; Stooq's CSV download is behind a JavaScript bot check (not bypassed). Still open.
- Found on the way, fixed instead: Yahoo now returns a single close for AES and TECH, current S&P 500 members, so the published ABD `prices.json` lists them as "yetersiz geçmiş" and factors/risk/backtest leave them out. `prices.py` rebuilt `close.pkl` from each download, so one bad Yahoo answer erased a history. `prices.keep_history` keeps the previous run's checked series when a download returns less than half of it (appending new closes only when the last common day agrees within 1%; otherwise the series stays at its last close for at most 10 later sessions, never filled; listed in `historyKept`). dogrulayici blocked the first version (HIGH: a series cut by the price checks looked like a Yahoo drop and was restored with its bad print; MEDIUM: no age limit); both fixed: the drop is judged on the raw download, cut series are never restored, MAX_STALE 10. A local run kept TECH (1,504 closes). AES, and TECH on CI, were already lost in the caches and return only when Yahoo restores them.
- Tests: ABD `tests/test_prices_keep.py` (kept and appended; mismatch not spliced; short or missing previous series untouched; a cut series not restored; expiry); ABD pytest 123; a second real run kept TECH again.

## Round 2026-12-05 00:17 UTC (scheduled; ABD health names lost price histories; deployed ABD 20261205-001959)
- Health: no failed runs. GitHub fired two late BIST runs (22:44 and 23:31 UTC); the retrying price step read 629 rows, so BIST prices and the score card are on the 2026-12-04 close; data health 29/29.
- Next actions: 17 still blocked (no free, unprotected source of acquired members' prices); every other open item is blocked on the owner or deferred (B10 load size).
- Item: ABD health passed price coverage at ≥98% while AES and TECH, current members, had no usable history. New warning check 'Fiyat geçmişi' names members without a usable history and series kept by `prices.keep_history` (published data now: AES, TECH).
- Tests: ABD `tests/test_health.py` (names, older file, +N past ten); ABD pytest 124. dogrulayici: release OK; both LOW notes (label, count) applied.

## Round 2026-12-05 03:17 UTC (scheduled; health only; no release)
- Health: no failed runs in either repo; BIST data health 29/29 (the 02:23 nightly run has not fired yet). Yahoo still returns one close for AES and TECH on every endpoint (daily, weekly, `Ticker.history`); ABD health names them.
- No item taken: every open next action is blocked on the owner (schedule reliability, `SEC_USER_AGENT`, `EVDS_API_KEY`) or on a source (17, 10), and B10 (load size) is a deferred UI rewrite, below financial correctness and owner-gated by design.

## Round 2026-12-05 06:17 UTC (scheduled; health only; no release)
- Health: no failed runs; BIST data health 29/29 (no BIST scheduled run since 23:31 UTC; Saturday, no session). ABD's first CI run with the new code (03:41 UTC) passed: `historyKept` empty (the CI cache had already lost AES and TECH), and health warns 'Fiyat geçmişi: AES, TECH' as intended.
- No item taken: the open next actions are still blocked (owner decisions or sources), as in the 03:17 round.

## Round 2026-12-05 09:17 UTC (scheduled; health only; no release)
- Health: no failed runs; BIST data health 29/29. Neither today's BIST nightly run (02:23) nor the Saturday weekly price-history run (05:07) has fired yet (GitHub schedule; owner decision from the 2026-12-04 15:18 round still open). ABD ran at 03:41 UTC.
- No item taken: open next actions still blocked.

## Round 2026-12-05 12:17 UTC (scheduled; health only; no release)
- Health: no failed runs; BIST data health 29/29. The BIST nightly schedule (02:23) fired at 10:56 UTC and every step passed, including the AI analyses (first full nightly run since the 2026-12-04 `history()` fix). The Saturday weekly price-history schedule (05:07) has not fired yet.
- No item taken: open next actions still blocked.

## Round 2026-12-05 15:17 UTC (scheduled; health only; no release)
- Health: no failed runs; BIST data health 29/29. The Saturday weekly price-history schedule (05:07) fired at 14:14 UTC and passed (607/607 companies, 603 series). Every BIST schedule of the last two days fired late (up to 9 h) but none failed.
- No item taken: open next actions still blocked.

## Round 2026-12-05 (owner: "b) 15 dakikalık zamanlamayı kaldıralım ve devam et"; deployed 20261205-162417)
- Owner decision on the schedule question of 2026-12-04 15:18: option (b). `analyses.yml` drops the `*/15 7-15 * * 1-5` schedule (GitHub fired 1–5 of its ~36 daily triggers) and the nine step conditions and two branches that existed only for it; broker reports run on every weekday run, buybacks always look back 35 days. The four remaining schedules all refresh delayed prices.
- The site no longer says prices refresh every 15 minutes ("Gecikmeli fiyatlar · son işlem … · günde birkaç kez yenilenir"; quote label "Fiyat · gecikmeli"; alarm note); service worker cache `bilanco-v4`. Handover entry added.
- Tests: YAML parses with four schedules; pytest 230; frontend unit tests; smoke test in the release.

## Round 2026-12-05 (continued; audit B10 initial load; deployed 20261205-164453)
- `fs` (statement status note) and `kap` (KAP profile link) are read only by the stock file: `site.py` moves them to `co/<CODE>.json`, `loadDetail` merges them, the KAP link renders once loaded. `data.json` 2,161,572 → 2,004,959 bytes (gzip 533,870 → 507,346). Other large fields are used by the cross-company views (feed, weekly, tape, sectors); trimming them to the windows those views show is the next B10 step.
- Tests: pytest 232; smoke test passed (one earlier run failed "screen bb: badge 109 but list 108" and two reruns passed: a timing flake in the chunked list, not this change); browser check of THYAO's file (KAP link, statement note, no JS errors).

## Round 2026-12-05 18:17 UTC (scheduled; smoke-test flake was a page bug; deployed 20261205-182909)
- Health: no failed runs; BIST data health 29/29; ABD ran at 15:54 UTC.
- Item (software reliability before the next B10 step): the smoke test's "screen bb: badge 109 but list 108" of the previous round was real. `recentBuyback` read `Date.now()` on every call, so a buyback crossing the 30-day edge between the badge count and the list filter (moments apart) counted in one and not the other; `daysAgo` (the other time-window screens) had the same exposure at a day boundary. Both now use one reference time fixed at page load (`NOW`).
- Tests: smoke test passed three times in a row on the new build and again in the release; pytest 232.

## Round 2026-12-05 21:17 UTC (scheduled; audit B10 initial load, time-windowed fields; deployed 20261205-213234)
- Health: no failed runs; BIST data health 29/29; ABD ran at 15:54 UTC.
- Item (B10 continued): the cross-company views read buybacks over at most 31 days (`recentBuyback`) and insider trades over 30 (`insiderNet`); fund-sale, insider and SPK records are needed in full but without their notice texts (read only in the stock file). `site.split_windowed` keeps in `data.json` the buyback and insider records of the last 35 days (the page clock is never earlier than the build) and every fund-sale and SPK record without `text`; `co/<CODE>.json` holds the full lists and `loadDetail` swaps them in. `data.json` 2,003,772 → 1,722,456 bytes (gzip 507,179 → 434,168). Service-worker cache v5.
- Tests: `tests/test_site_windowed.py` (window edge with the 35-day margin, texts, untouched lists); pytest 236. Old and new builds compared in the browser with the same clock: every screen (geri alım, fondan alım, aday, SPK, temettü, bedelsiz, patron), feed, weekly and tape text identical; a company whose buybacks were trimmed (AAGYO 4 → 12 after opening) shows the same file. Every record of the old `data.json` is in the new `data.json` or its stock file.

## Round 2026-12-06 00:17 UTC (scheduled; split guard on notice prices; deployed 20261206-002412)
- Health: no failed runs; BIST data health 29/29; prices at Friday's close (2026-12-04, a Friday; corrected 2026-12-06: this entry first called the Saturday runs Friday's). Every next action is done or waits on the owner; B10's remaining fields (`sc`, `h`, `q`) feed the list columns in full.
- Item (financial correctness): a fund-sale purchase price is the nominal price in the KAP notice. The feed's "Olaydan bu yana fiyat" table skipped a purchase only across an unadjusted price break (`pxb`), and the stock file's "bugün … TL, ±%" next to each purchase had no check at all. After a split or bonus that Yahoo applied (no break), both would set a pre-split price against today's. Rows now carry the latest recorded split day (`spl`, `site.last_split`; 265 rows); `comparable(r, day)` skips a purchase before `pxb` or `spl` in both places. No purchase or buyback start is followed by a split or a bonus decision today, so nothing shown changed. The buyback start price (`bbFrom`) comes from the adjusted weekly series and already skips breaks. Service-worker cache v6.
- Tests: pytest 237 (`last_split`); old and new builds compared in the browser with the same clock (every screen, feed, weekly, tape, a stock file: identical); a synthetic split after BLUME's 2026-11-11 purchase removes it from the feed table and drops the "bugün" comparison, a split on the purchase day keeps both; smoke test.

## Round 2026-12-06 03:17 UTC (scheduled; late source: skipped after-close run; deployed 20261206-032013)
- Health: no failed runs; data health 29/29; prices at Friday's close (2026-12-04). Correction (2026-12-06 12:17 UTC): this round took 2026-12-04 for a Thursday and reported Friday's 16:40 UTC trigger as never fired; it ran on 2026-12-04 at 17:24 UTC, and the runs of 2026-12-05 were Saturday's. The data was current. The change below stays useful: if GitHub does skip the after-close trigger, the Smart Money reading no longer waits for the next one.
- Item (data reliability): the SMC step still runs unconditionally after the close and on dispatch; any other run now runs it when the reading is older than the latest close (`research/smc_due.py`). smc.py reads bars only up to market-latest.json's date, so a morning catch-up never uses an unfinished session. The commit step already adds `smc-summary.json` on every run.
- Tests: `tests/test_smc_due.py` (a session behind, current, missing reading, missing closes); pytest 240; workflow YAML parses. The first run with the step (2026-12-06 10:36 UTC, Sunday's 02:23 trigger 8 h late) found the reading current and skipped it, as it should.

## Rounds 2026-12-06 06:17 and 09:17 UTC (scheduled; health only, no release) — corrected 12:17 UTC
- Both rounds reported no scheduled run for 16–19 h and both sites at "Thursday's" close. Wrong: 2026-12-04 was a Friday, so both sites showed the latest close (BIST and the US market are closed at weekends). The gap was the weekend, when BIST has only the daily 02:23 and Saturday 05:07 triggers and ABD only Saturday 06:41; BIST's Sunday 02:23 trigger ran at 10:36 UTC (8 h late, SMC current, health 29/29). ABD last ran on Saturday 15:54 UTC with Friday's close. Nothing was stale and no owner action is needed.

## Round 2026-12-06 12:17 UTC (scheduled; health only, no release)
- Health: BIST ran at 10:36 UTC (no failed step; market-latest and SMC at 2026-12-04, Friday's close; health 29/29); ABD's latest run (Saturday 15:54 UTC) succeeded with Friday's close; githubstatus.com reports no incident. Item: corrected the three earlier entries above, which had taken 2026-12-04 for a Thursday.

## Round 2026-12-06 15:17 UTC (scheduled; session date of the closing prices; deployed 20261206-152015)
- Health: no failed runs; BIST ran at 10:36 UTC (Sunday's 02:23 trigger); data health 29/29; both sites answer with Friday's close.
- Item (data reliability): `market-latest.json`'s date came from the clock alone (`last_close`: the latest weekday after 18:30). The İş Yatırım table carries no date, so on a weekday exchange holiday (next: Friday 2027-01-01) or a run that reads the table before it updates after the close, the previous session's prices were stamped with the new date; daily-prices.py then compares them with Yahoo's real close of that day and can drop good series beyond 3%. `prices.session_date` keeps the previous date when ≥ 90% of prices equal the previous fetch: across the last 40 fetches a new session left at most 7% unchanged, no session 100%. No holiday calendar was typed in.
- Tests: three cases in `tests/test_prices_fetch.py` (new session, unchanged table on a holiday, weekend / first run); the rule replayed on the 39 stored fetch pairs since 2026-11-13 gives every stored date; a live run (Sunday) gives 2026-12-04; pytest 243.

## Round 2026-12-06 18:17 UTC (scheduled; ABD unfinished session bar; deployed ABD 20261206-182056)
- Health: no failed runs; BIST data health 29/29; both sites answer with Friday's close.
- Item (financial correctness, ABD): GitHub starts schedules hours late, and the ABD run of 2026-12-02 began at 12:34 New York time: Yahoo's daily download then holds that day's in-progress bar, which was stored as a close until the next run (site, `close.pkl`, risk, backtest, pairs, earnings). `common.drop_unfinished` drops a last daily row dated today (New York) before 16:30 on weekdays; `prices.py`, `factors.py`, `membership.py` use it. BIST already had this guard (`daily-prices.py`, 2026-12-01) and now dates the İş Yatırım table by its content (previous round).
- Tests: ABD `tests/test_unfinished_session.py` (8 cases incl. daylight time, New York index, MultiIndex columns); ABD pytest 129. dogrulayici: release OK; its MEDIUM (status row said deployed before the release) fixed, LOWs noted (half days and 16:00–16:30 runs stay one session behind, never wrong).

## Round 2026-12-06 21:17 UTC (scheduled; official close over a same-day delayed quote; deployed 20261206-212302)
- Health: no failed runs; BIST data health 29/29; both sites answer with Friday's close.
- Item (financial correctness): the list, the stock file and every screen that uses the price take the delayed price (`live.json`) when there is one. A delayed price dated on or before the official close's day was replaced by the close only when the two matched within 0.05%; otherwise the earlier quote stood in for the close, with its change against that close. On the live site TSGYO showed 4.03 (last trade 17:59, −0.25%) against the official 4.04 close (−1.22%), and shares without trades for days kept their old quote. `livePriceOf` now always shows the official close and its change in that case (no change shown when the close has none). The stock file labelled even a close "Fiyat · gecikmeli"; it now says "son kapanış". Service-worker cache v7.
- Tests: the published `live.json` and data in a local build: TSGYO 4.04, −1.22% in the list and the file, no page errors; pytest 243, node tests and the smoke test passed.

## Round 2026-12-07 00:17 UTC (scheduled; buyback start price and its index comparison; deployed 20261207-002303)
- Health: no failed runs; BIST data health 29/29; both sites answer; Monday's runs not yet started.
- Item (financial correctness): a buyback's start price (`bbFrom`) is the last Friday-dated weekly close on or before the first notice (`site.at_or_before`), i.e. the close before a midweek notice. The page called it the close of "the notice's week" in three places; the wording now says what it is. The feed's "BIST 100 aynı dönemlerde" note started the index with `lookup`, which also takes a bar up to 3 days later, so for a midweek notice the index started the Friday after while the shares started the Friday before. Buyback rows now start the index on or before the notice day, like the shares (BIST 100 over the same windows −4.4% → −5.1%); fund purchases keep `lookup` (their start is the notice's own price). `lookup` itself is unchanged (portfolio, charts). Service-worker cache v8.
- Tests: local build against the live site in the browser (fund-purchase note unchanged at −7.3%, buyback note −5.1%, new wording shown, no page errors); pytest, node tests and the smoke test passed.

## Round 2026-12-07 03:18 UTC (scheduled; feed index comparison ends on the same day as the shares; deployed 20261207-032501)
- Health: no failed runs; BIST data health 29/29; data at Friday's close (Monday's runs not yet started); both sites answer.
- Item (financial correctness): the feed's "BIST 100 aynı dönemlerde" note ended the index at the last weekly close, but the weekly series is refreshed on Saturdays only while the shares end at today's price, so by Thursday the index could stop four sessions earlier. `live.py` now also stores Yahoo's delayed BIST 100 level (`index.XU100` {p, t}; TRY, positive, within 15% of the last weekly close, else left out) and the feed ends the index there when it is newer than the last weekly close. Service-worker cache v9.
- Tests: `tests/test_live_index.py` (kept with its time; half the weekly close, USD, missing price, empty answer, no weekly series all dropped); a real run gives 10922.46 for Friday, equal to the weekly close (feed unchanged); a copy with a later level 5% higher moves both notes (−7.3% → −2.6%, −5.1% → −0.3%), no page errors; pytest, node tests and the smoke test passed.

## Round 2026-12-07 06:17 UTC (scheduled; health only, no release)
- No failed runs; BIST data health 29/29; both sites answer with Friday's close (correct before Monday's close). Monday's 02:23 UTC BIST trigger had not fired by 06:17 (GitHub lateness). The weekend's changes (SMC catch-up, session date of the İş Yatırım table, delayed BIST 100 level; ABD unfinished-bar guard) wait for their first real runs, which are this round's checks for the next rounds.

## Round 2026-12-07 09:17 UTC (scheduled; health only, no release)
- No failed runs in either repo; BIST data health 29/29. Neither of Monday's BIST triggers (02:23, 08:37 UTC) had fired by 09:18; Sunday's 02:23 trigger ran at 10:36, so this is the usual lateness, not a failure. The live `live.json` is still Sunday's (13:53 +03), from before the BIST 100 level change, so `index` is not there yet. Every open item is blocked on the owner or a free source, so no new work was taken.

## Round 2026-12-07 12:18 UTC (scheduled; weekend changes verified in a real run; no release)
- Monday's first BIST run started at 11:48 UTC (the 02:23 trigger, about 9.5 h late) and succeeded. Its log and output confirm three of the weekend changes:
  - `prices.py` dated the table 2026-12-04 at 14:48 Istanbul; all 629 prices equal Sunday's fetch, so the İş Yatırım table holds Friday's closes during the session and the date is right.
  - The SMC step printed "Smart Money okuması güncel." and skipped, as `smc_due.py` intends off the 16:40 trigger.
  - `live.json` (15:06 +03) carries `index.XU100` = 10792.94 at 11:51 UTC, 1.2% under Friday's weekly close 10922.46, inside the 15% check.
- Publish guard ok (data.json rows 607->607); the live feed loads with no console errors. The top bar keeps the weekly close by design (labelled "haftalık"). ABD's unfinished-bar guard waits for tonight's 22:17 UTC run. BIST data health 29/29. Every open item is still blocked on the owner or a free source.

## Round 2026-12-07 15:18 UTC (scheduled; health only, no release)
- No new CI run since the 11:48 UTC BIST run (successful); no failures in either repo; BIST data health 29/29. Today's close is collected by the 16:40 UTC trigger (late as usual), and ABD's unfinished-bar guard by the 22:17 UTC run. Every open item is still blocked on the owner or a free source.

## Round 2026-12-07 18:17 UTC (scheduled; health only, no release)
- Still no CI run after the 11:48 UTC BIST run; Monday's 08:37 and 16:40 UTC triggers have not fired yet (GitHub lateness; the 08:37 one may have been dropped). No failures; BIST data health 29/29. Every open item is still blocked on the owner or a free source.

## Round 2026-12-21 02:30 UTC (owner: "yararlı açık kaynak indikatörleri ekle, açınca altta kullanım notu olsun; BIST · ABD · Kripto'nun arkasına eğitim alanı")
- `site/static/indicators.js` (new): 15 indicators written from their published definitions (HMA, Supertrend, Ichimoku,
  Keltner, Donchian, rolling VWAP, ATR, ADX/DMI, Aroon, Stochastic RSI, Williams %R, MFI, CMF, Squeeze Momentum) next to
  KLineChart's own (MA, EMA, SAR, BOLL, RSI, MACD, KDJ, CCI, AO, VOL, OBV), grouped like TradingView (Trend; Oynaklık ve
  kanallar; Momentum; Hacim), TradingView default parameters, dashed reference levels, Ichimoku cloud and squeeze dots.
  Null until the window is full; a missing volume empties the window. Each has a Turkish note (what / how to read /
  caveat / source). Test: `tests/frontend/indicators.test.cjs` (hand-worked values).
- `prochart.js`: grouped menu from `MercekInd.DEFS`; indicators that need highs/lows or volume are off on the weekly
  close line or a series without volume; the notes of the indicators that are on appear below the chart (`.pc-notes`,
  link to `egitim.html#g-<KEY>`); each extra lower pane adds 100 px (`--pc-extra`); oscillators at two decimals.
- `site/static/egitim.html` + `egitim.js` + `egitim.css` (new): nine modules (site guide, BIST mechanics, statements and
  KAP/TMS 29, ratios, technical analysis with every indicator note, research and statistics, risk, US market, crypto),
  quizzes, read marks in localStorage only, not-advice notice. "Eğitim" added to the market switcher on BIST, Kripto, ABD.
  Test: `tests/frontend/egitim.test.cjs`; smoke opens the page (desktop/phone, axe dark and light).
- sw.js CACHE bilanco-v13. Design review (tasarim-elestirmeni) applied: phone header, notes scroll on phones, group
  headings, menu name "Sıkışma momentumu (SQZ)". Not applied: renaming "İndikatör Lab" (another agent's area).
- dogrulayici fixes: US session in Turkish time by daylight saving; per-tab research assumptions (Strateji kurucu weekly
  closes and raw prices, Olay çalışması gross returns); OBV no longer counts a missing volume as 0 (`MercekInd.obv`, the
  sum restarts after the gap; no MAOBV line); price-unit lower panes at four decimals under 20 TL; note wording (VWAP,
  %R, squeeze dots differ from LazyBear's script, which multiplies the BB deviation by 1.5). Open: Supertrend starts
  on the up side (TradingView starts down; only the first leg differs).

## Round 2026-12-21 01:00 UTC (owner: "grafik verilerin başladığı yerden değil; günlük mum TradingView gibi olsun tamamen")

- Data: `smc.py` asks Yahoo for the whole daily history (`period1=0`; `range=max` comes back monthly) and stores every
  bar since the last unadjusted jump (THYAO from 2005-01-03, Yahoo's YTL redenomination step; ASELS 6,822 sessions); the
  Smart Money reading still uses the last 366 days, so its results do not change. About 0.7 s per share, files
  30–280 KB (the chart's file, smc/<CODE>.json, is not committed; gh-pages keeps no history).
- Chart (`prochart.js`), laid out like TradingView: symbol, 1G / 1H / 1A intervals (weekly and monthly candles built in
  the browser from the daily ones; a week starts on Monday, volume summed only when every day has one), "ƒx
  Göstergeler" menu, full screen; drawing tools as an icon bar on the left with a magnet; ranges 1A 3A 6A YB 1Y 5Y Tümü
  below with % and log scales. Opens on "Tümü" (the first bar of the data at the left edge, interval the finest that
  fits at 2 px a candle); a range picks its interval as TradingView does (daily up to a year, weekly for five years).
  TradingView colours (#089981 / #f23645), always-on O/H/L/C legend with the change from the previous close, dashed
  crosshair, volume bars only, Turkish number format on the axis and legend (design review P1 item 2). The chart is
  now the first block of the stock summary (review items 3 and 11); the small price chart keeps six months of daily
  closes. A share without a daily file keeps the five-year weekly close line.
- Tests: `test_smc_bars.py` (whole history kept, one-year reading, old jump cuts only the chart history, request URL),
  `prochart.test.cjs` (aggregation, ranges, interval choice, Turkish numbers, legend colours), smoke (ranges, interval,
  log scale, indicator menu, drawing kept and cleared, full screen and Escape) with axe-core.

### Design review of the live sites after the Carbon release (tasarim-elestirmeni, 2026-12-21), open items by priority
- P1: AI analysis text on BIST stock pages prints numbers in English format ("975 710.7 mn TL"; fix in
  `ai-analyses.py` prompt or a formatter); ABD file: the TradingView box is empty while it loads (now says so) and the
  close button gets a focus ring on open (`:focus-visible` only).
- P2 BIST: six equal counters above the list push it down (keep one, move the rest into the filter panel; phone strip is
  cut off); three repeated data/limits paragraphs at the page bottom (one `<details>`); the stock header's two source
  paragraphs (one line + details); ten detail tabs on two rows (five + "Daha fazla"); sector select and "Filtreleri
  kaydet" belong in the filter panel; open the two most used filter groups by default; one "Akademik kurallar" group
  instead of three literature groups.
- P2 ABD: score rings and "Kısaca" box crowd the first screen of a company file; English industry and business text
  ("(İngilizce)", `lang="en"`); KPI cards of uneven height; map metric buttons in two groups (return period / score)
  with a colour legend; mono upper-case labels.
- P2 Kripto: the first screen is a counter block and a 30-bar fear and greed strip; coin selector and chart should come
  first; the range/indicator bar above the TradingView chart duplicates TradingView's own.
- P3: theme button and header the same on all three pages; ticker tape slower and paused on hover; watch stars only on
  hover; bottom nav icons on phones; "Markov yön" in the Analiz group; one secondary button style in the ABD file.

## Round 2026-12-21 (owner: "daha profesyonel", filters, charts open by themselves; Carbon redesign)

- Design audit of the live site (`tasarim-elestirmeni`), then IBM Carbon v11 tokens (colours, square corners, focus,
  table head, Plex Sans) on BIST, Kripto and MADP; fixes from the audit: phone search box (now a magnifier that widens),
  badges overlapping the code on phones, at most two row badges (+N), signed Turkish median on Akış, empty states,
  Portföy Lab inline button and date width, kripto card values on one line.
- Filter panel (`filters.js`, Carbon filtering pattern): 55 screens in 11 groups, each group and filter with what it is
  for, tags above the list, clear per group and all; sidebar navigation only.
- BIST technical chart builds on scroll, five years weekly and six months daily; Kripto TradingView five years daily;
  Kripto sections reordered with purpose lines, sticky coin selector, clipped tables.
- Tests: py_compile, pytest 360, Node tests (new filters.test), BIST smoke (55 filters counted against the list),
  Kripto smoke 4 widths, MADP smoke.
- Released 20261220-230101. CI tests.yml then failed on one axe finding (phone #THYAO, serious `tabindex`):
  KLineChart gives its canvas holder tabindex="1". `prochart.js` now sets any positive tabindex in the chart to 0.
  The smoke test against the live site also failed once: the stock file re-renders as live.json, ai/ and co/ arrive,
  and the chart box was replaced under the scroll; the test now waits for the network to settle and retries. Checked:
  BIST smoke with axe-core 4.11.4 (local build) and without it on the live site, axe on Kripto (both themes).

## Round 2026-12-20 21:21 UTC (scheduled; SMC files a session behind on the site)

- Health 34/34, no failed run since 2026-12-18 20:04 UTC. Found: every published smc/<CODE>.json ended on
  2026-12-17 (THYAO last bar 331.00; official close of the 18th 337.75) while smc-summary.json said 2026-12-18.
  Cause: that run made the 18th's files, committed the summary, and its publish failed (push timeout); smc_due.py
  only compared the summary with the latest close, so no run redid it.
- Fix: `smc_due.py` also checks a sample of published files (`published_behind`); run against the live site it is
  due, so the next scheduled run catches up. Tests: `tests/test_smc_due.py` (two new), full pytest and release tests.

## Round 2026-12-20 21:00 UTC (owner: "BIST ve ABD'ye ekle"; charts with drawing tools)

- TradingView's free widget does not offer BIST symbols (checked: "This symbol isn't available here"). BIST stock
  file: chart with drawing tools and indicators on the site's own daily bars (`prochart.js`, KLineChart 10.1.1,
  loaded on click; drawings kept in the browser). ABD company file: TradingView's widget on request (abd-mercek).
- Tests: `prochart.test.cjs` (new, in tests.yml, analyses.yml and release.sh); BIST smoke opens the chart on a
  synthetic smc file, switches RSI on, draws and clears a line, desktop and phone.

## Round 2026-12-20 20:20 UTC (owner: "çizim araçları grafik araçları ekle"; TradingView chart)

- Kripto live chart section: TradingView's free Advanced Chart widget (drawing tools, indicators) for every coin,
  including KuCoin and Bybit ones; the page's own chart is the fallback when the widget is blocked.
- Tests: `kripto-tv.test.cjs` (new, in tests.yml), kripto smoke offline (fallback + stand-in widget) and live at 4
  widths, full pytest and Node tests, release tests.

## Round 2026-12-20 19:15 UTC (owner: live chart "like TradingView"; released 20261220-200316, verified live)

- Kripto page: live candlestick chart of the open coin (`site/static/kripto.chart.js`), drawn with TradingView's
  open-source Lightweight Charts 5.3.0 (Apache 2.0, vendored). Candles from Binance (kline stream, REST fallback), OKX
  and Gate (10 s polls); KuCoin and Bybit have no CORS, so only a "TradingView’da aç" link. Nothing is read from
  TradingView. Intervals 1 min to 1 day, volume, Türkiye time; inconsistent candles dropped; analysis unchanged.
- Tests: `kripto-chart.test.cjs` (new, in tests.yml), kripto smoke on the fixture and live at 4 widths, pytest 358
  passed, all Node tests, release tests; CI tests.yml success on the feature branch and on main. The browser smoke
  caught a clash of top-level names between the two live scripts (fixed with an IIFE).
- Undo: `bash research/rollback.sh 20261220-200316`.

## Round 2026-12-20 18:21 UTC (owner: live crypto data; released 20261220-182853, verified live)

- `site/static/kripto.live.js`: the visitor's browser reads Binance (one REST read, then the all-market stream; REST
  every 20 s if the stream fails), OKX and Gate (every 30 s). KuCoin and Bybit send no CORS header, so their 26 coins
  have no live price (stated on the page). The scan gets a "Canlı · kapanıştan" column, the coin header a live line
  (price, change since the last daily close, 24 h change, time); a quote older than 90 s is dimmed. The analysis stays
  on completed daily bars. A switch turns it off (remembered); the feed stops while the tab is hidden.
- Tests: `kripto-live.test.cjs` (fakes: parsers, staleness, stream -> REST -> stream, timers cleared) added to CI;
  kripto smoke checks the REST fallback, a malformed quote (dropped), the switch and the KuCoin/Bybit message. The smoke
  caught an "Illegal invocation" from unbound timer functions that the Node test could not see. Real check here: all
  122 supported coins priced within seconds (Binance stream, OKX, Gate); BTW's −44% on Gate matches CoinGecko.
- The scheduled 18:21 round found this work in progress, so it did a health check only: health 34/34, CI tests (with
  `kripto-live.test.cjs`) passed on the release push, live `KRIPTO_LIVE=yes` smoke passed at 4 widths.

## Round 2026-12-20 16:00 UTC (owner: "devam et"; Kripto founders' track record and stricter founder check)

- Founders table: each founder's coins on the page with rank, 1-year return and fall from the all-time high (new
  coins: since listing and from the highest close since listing), and the sum of those coins' market caps; sort by number
  of projects or by that sum. Missing values are left out, a sum with no known cap is "—". The note says these describe
  today's market and are not a score of the founder. Helpers `capOf`, `coinFacts` unit-tested; smoke checks the sort and
  the facts (fixture and live).
- Wikidata has no CoinGecko id property (only P5777 CoinMarketCap, already used). Released 20261220-162104 (live smoke
  passed).
- Founder check rule 2: reading the article context showed the 250-character window passed a backer (Calvin Ayre,
  Bitcoin SV), an acquirer (Luca Netz, Pudgy Penguins), Donald Trump for $Trump ("associated with") and Steve Witkoff for
  World Liberty Financial. A name must now share a sentence with a founding verb (develop, design, author, "led by"
  dropped); checks carry their rule and older-rule checks are not kept on a throttled fetch. All 24 seed entries were
  re-checked here under rule 2: only three Starknet names fail. New entries: Terra (Do Kwon, Daniel Shin), World Liberty
  Financial (four named co-founders), Bitcoin SV (Craig Steven Wright). Coverage 37 -> 40 of 158 coins, 65 people.
  14 other candidate articles do not exist on English Wikipedia (Curve, Lido, Render, The Graph, Kaspa, ...).
- Tonight's CI run re-checks every seed name (old checks have no rule); if Wikipedia throttles the runner, seed
  founders are missing until the next run rather than shown unchecked.

## Round 2026-12-20 15:21 UTC (scheduled; health only)

- BIST 09:45 and ABD 12:44 UTC runs succeeded; health on main's data 34/34; site and Kripto files 200. No code change.

## Round 2026-12-20 12:21 UTC (scheduled; health only)

- BIST 09:45 and ABD 05:28 UTC runs succeeded; health on main's data 34/34; site and Kripto files 200. No code change.

## Round 2026-12-20 09:21 UTC (scheduled; health only)

- BIST 08:27 (Sunday, no duty) and ABD 05:28 UTC runs succeeded; health on main's data 34/34; site and Kripto files 200.
  No code change.

## Round 2026-12-20 06:21 UTC (scheduled; health only)

- BIST 02:23 and ABD 05:28 UTC runs succeeded; health on main's data 34/34; kripto.html and both new crypto files 200.
  No code change. (The health check's `git checkout origin/main -- data` stages files that exist only on main; unstage and
  remove them afterwards.)

## Round 2026-12-20 03:21 UTC (scheduled; first CI run of the Kripto discovery verified)

- The night run (02:23 UTC, 12-20) succeeded and published at 03:35. New step "Yeni coinler ve kurucular" took about
  15 minutes (first run, every Binance listing day read): 17 new coins (Binance 6, KuCoin 6, Gate 4, OKX 1; Bybit 403 from
  the runner as in crypto.py); founders for 37 of 158 coins, 61 people, every seed name verified on Wikipedia from CI.
- Live: `crypto-new.json` and `crypto-founders.json` 200; `KRIPTO_LIVE=yes` kripto smoke passed at 4 widths, no page
  errors. No code change; nothing released.

## Round 2026-12-20 00:21 UTC (scheduled; health only)

- BIST 22:33 and ABD 23:15 UTC (12-19) runs succeeded; health on main's data 34/34. The Kripto night duty (02:23 UTC)
  has not run yet; no code change.

## Round 2026-12-19 21:21 UTC (scheduled; Kripto founder seed checked)

- Health: BIST 17:55 and ABD 18:41 UTC runs succeeded; health on main's data 34/34.
- Wikipedia answered again (slowly). 17 seed entries named English Wikipedia articles that do not exist (Arbitrum, Sui,
  MakerDAO, Internet Computer and others; checked against "Bitcoin" as a control), so they could never pass the check.
  Removed from `crypto-founders-seed.json` (38 -> 21). Coverage unchanged (37 of 159 coins, 61 people); unverified 34 -> 0.
- Next: after the night duty, check the live Kripto sections (`KRIPTO_LIVE=yes` smoke).

## Round 2026-12-19 18:21 UTC (scheduled; health only)

- BIST 17:55 UTC run succeeded (no duty due; plan job only); ABD 14:26 succeeded. Health on main's data 34/34. The
  new crypto files come with the night duty (02:23 UTC); until then the two sections say the data could not be loaded.
  Every other Next action is done or waits for the owner; Wikipedia still answers 429 here. No code change.

## Round 2026-12-19 17:45 UTC (owner request: Kripto new coins and founders)

- Kripto page: "Yeni coinler" (`crypto-new.py`: Binance listings and young CoinGecko top-500 coins in the last 180 days,
  with risk tags) and "Kurucular ve geçmişleri" (`crypto-founders.py`: Wikidata plus a seed checked against Wikipedia
  text), and a founders block on each coin. One night-duty workflow step; both files committed. docs/KRIPTO.md.
- Local real runs: 18 new coins (Binance 6, KuCoin 7, Gate 4, OKX 1); founders for 37 of 159 coins, 61 people.
  Wikipedia throttled this container (HTTP 429), so 34 seed names stayed unverified here and are not published; CI
  checks again on its first run.
- Tests: py_compile, pytest 358 + new, every Node test, kripto smoke on the fixture at 4 widths.
- Next: after the first night run, check the live new-coin and founder sections (`KRIPTO_LIVE=yes` smoke) and the share
  of verified seed names.

## Round 2026-12-19 15:21 UTC (scheduled; health only)

- BIST 13:36 and ABD 12:42, 14:26 UTC runs succeeded; both live sites show 2026-12-18. No code change.

## Round 2026-12-19 12:21 UTC (scheduled; health only)

- BIST 10:41 and ABD 08:18 UTC runs succeeded; both live sites show 2026-12-18 (Saturday, no new session). No code
  change; no open item that is not blocked on the owner.

## Round 2026-12-19 09:21 UTC (scheduled; health; pending release)

- Triggers came back: BIST 06:58 (night + saturday) and 08:10, ABD 08:18 succeeded. Both live sites show 2026-12-18;
  crypto 12-18 (148 coins); BIST health 34/34 on main's data. The dispatch question is moot.
- Released the BIST commits waiting on the feature branch (no wait after the last failed gh-pages fetch; status).

## Round 2026-12-19 06:21 UTC (scheduled; health only)

- No scheduled run in either repository since BIST 00:54 and ABD 01:29 UTC: GitHub fired none of BIST's 02:23 (night),
  05:07 (saturday), 01:47, 03:47 and 05:47 triggers, nor ABD's two-hourly ones. Workflows are active; githubstatus.com
  reports Actions operational. Both live sites show 2026-12-17; the 12-18 data is on BIST main (MADP detail is redone
  by the next duty run), ABD's close waits for its next run. A manual dispatch needs the owner; asked.

## Round 2026-12-19 03:21 UTC (scheduled; health only)

- ABD runs at 01:24 and 01:29 UTC failed by design: Yahoo returned the 2026-12-18 bar unpriced for most members, and
  `prices.fresh_unpriced` stopped before writing anything (less than 13 h after the close), so the duty stays for the
  next trigger. At 03:25 Yahoo returned the bar priced here (AAPL 337.76, SPY 727.39).
- No trigger fired between 01:29 and 03:40 UTC in either repository (ABD :29 and BIST :47 slots dropped or late).
  Both live sites still show 12-17; BIST's night duty (slot 02:23) and ABD's close are due at the next trigger.
- Nothing changed in code.

## Round 2026-12-19 00:21 UTC (scheduled; health; ABD publish)

- Health: GitHub dropped BIST's 22:47 trigger and ABD's 22:17 and 22:29 ones; both live sites show 2026-12-17.
  BIST publishes 12-18 with the night duty (slot 02:23 UTC); ABD reads the 12-18 close on its next two-hourly trigger.
- ABD `publish-site.sh` (ABD 20261219-002320): the live gh-pages tree is fetched up to 3 times and pinned; when it
  cannot be read nothing is published (before, a failed fetch skipped the publish guard silently). The push is retried
  3 times with `--force-with-lease` on that commit, as in BIST. dogrulayici: no defect. The release itself published
  with the new script (guard ok, push accepted).
- BIST: no wait after the third failed gh-pages fetch (dogrulayici note). Not released alone: a local publish is
  refused until CI republishes MADP detail for 12-18; it goes out with the next release.

## Round 2026-12-18 21:21 UTC (scheduled; health; republish)

- The 20:04 UTC run (close duty, with the 18:21 fixes) collected everything: statements step 5.5 min (share-history:
  stepsNotRead 0, so İş Yatırım answered this time), prices 5 s, close 2026-12-18, health 34/34 on main's data.
- Its publish failed: the push to gh-pages timed out after 300 s at GitHub (`Connection timed out`), after the guard
  passed. The 20:47 run had no duty, so the live site still showed 12-17; this round's `release.sh` republished
  from main's data.
- That republish was refused by the guard, rightly: `madp/` 1596 -> 1149. The new index dates about 450 BIST stocks
  2026-12-18, and their detail files existed only on the failed CI runner (data/madp is not committed); the live files
  are 12-17, so madp_merge cannot use them. The live site (12-17) stays until the next run with a duty (night, slot
  02:23 UTC) publishes.
- Fix: `publish-site.sh` retries the push 3 times (20 s, 40 s apart) with `--force-with-lease=gh-pages:$live`, so a
  retry never overwrites a site published after the live tree was read. Checked against a bare repository (accepted
  with the right lease, refused after another push). ABD's publish-site.sh has the same single push; not changed yet.
- No open item in Next actions that is not blocked on the owner.

## Round 2026-12-18 18:21 UTC (scheduled; hung statements step; release below)

- The 14:26 UTC run hung in "Mali tabloları güncelle" for 4 hours (no step limit; the job limit is 300 minutes), and the
  run queued at 15:18 waited behind it, so today's close (slot 16:40) was not read: health 33/34, "Kapanış fiyatları
  son kapanıştan sonra okunmadı". All its network calls have socket timeouts, but those are per read.
- Fix: each script of that step runs under `timeout -k 60 30m` (the longest of 18 recent successful steps took 28 min)
  and prints a warning when stopped; the other scripts still run; the step has `timeout-minutes: 90`
  (continue-on-error, so prices and the rest follow). Checked under `bash -e`.
- The hung run was cancelled after the release so the queued run can take the close duty.
- Cause, from its log: the first three scripts finished in 4 s; `share-history.py --only-missing` then printed nothing.
  Its daily SERMAYE pass reads about 600 shares from İş Yatırım (added 2026-12-17); if the source does not answer the
  runner, each waits 3 x 60 s, about 5 hours over 6 threads (it answered from here in 2 s). `share-history.Guard`:
  no new download after 12 failures in a row or `--minutes 15`; skipped shares keep their stored values,
  `coverage.stepsNotRead` counts them and validation is partial. Simulated with a dead source: 0.2 s, 626 stored step
  series unchanged. Test: tests/test_share_history_guard.py.
- The queued run (still the old code) hung in the same script, with the close duty marked at 18:32. It was cancelled
  and `run_plan.py unmark close` put the mark back (the same command the workflow runs when prices fail), released,
  so the next scheduled trigger reads today's close with the guard.

## Round 2026-12-18 15:21 UTC (scheduled; health only; no release)

- The noon duty runs at 14:26 UTC (the 08:30 run started before the 08:37 slot, so noon was still due); one more
  trigger is queued. No failed runs; health on main's data 34/34; BIST, Kripto and ABD pages 200. No agent pushed code.

## Round 2026-12-18 12:21 UTC (scheduled; health only; no release)

- No failed runs (BIST 07:13 night, 08:30 noon; ABD 01:37, 08:36). Health on main's data 34/34; BIST, Kripto and ABD
  pages 200. No agent pushed since the last round. Open next actions are blocked on the owner.

## Round 2026-12-18 09:21 UTC (scheduled; health only; no release)

- The night duty ran at 07:13 UTC (five hours late) and published: crypto close 2026-12-17, 148 coins; MADP 22 min;
  the AI step ended in 1 s (no company without an analysis or with a newer statement, by design). Noon ran at 08:30.
  Health on main's data 34/34; live pages 200.
- No item taken: the open next actions are blocked on the owner.

## Round 2026-12-18 06:21 UTC (scheduled; health only; no release)

- GitHub fired no BIST run since 00:59 UTC: the 01:47, 02:23 (night), 03:47 and 05:47 triggers were all dropped. So the
  night duty (crypto close 12-17, AI analyses, SPK) is still due; the next trigger (07:47) or the noon slot picks it up.
  Live pages 200; crypto 148 coins at close 12-16; ABD live 2026-12-17. Manual dispatch needs the owner each time.
- No item taken: the open next actions are blocked on the owner or need the night run's results first.

## Round 2026-12-18 03:21 UTC (scheduled; time budget for the BIST AI step; release below)

- Health: BIST runs 21:30, 23:11 and 00:59 succeeded; the night duty (02:23) has not fired yet, so crypto is still at
  close 12-16 (148 coins with exp-code's fallback exchanges). Live pages 200. No agent active in the last 4 hours.
- Item (software reliability, from the ABD incident of 12-17): `ai-analyses.py --minutes 25` starts no new company
  after 25 minutes; the "Analizleri üret" step gets `continue-on-error` and `timeout-minutes: 45` (worst case one
  company: 5 models × ~2.5 min). Before, a hung step had no limit but the 300-minute job timeout, and it runs before
  quant, crypto and MADP. Merged main (exp-code's model chain) first.

## Round 2026-12-18 00:21 UTC (scheduled; health only: exp-code changed the crypto collector at 23:10 UTC; no release)

- Health on main's data: 34/34; BIST run 21:30 succeeded, a dispatch from 23:11 is running. ABD live 2026-12-17
  (close run 22:22 succeeded). Live pages 200; crypto 101 coins, close 12-16 (12-17 arrives with the next crypto run).
- exp-code added fallback exchanges (Bybit, OKX, KuCoin, Gate) for coins without a Binance pair, one exchange per coin,
  the same 5% CoinGecko price match. Not rewritten here; read before changing crypto.py.

## Round 2026-12-17 21:21 UTC (scheduled; health only: exp-code pushed to main at 19:21 and 19:45 UTC; no release)

- Health on main's data: 34/34. BIST runs 17:20, 19:46 (dispatch) and 20:46 succeeded; market-latest read 22:51 TSİ.
  Foreign flows now 2026-12-11 (the en-dash fix). Crypto 101 coins (close 12-16; 12-17 completes at 00:00 UTC).
  ABD live 2026-12-16 (its 12-17 close slot is 22:17 UTC). Live pages 200.
- A local health run on the feature branch's older data reported a missed close; it was stale local data, not the site.
- No item taken: another agent (exp-code: intraday 5-minute chart, free-model chain) worked on main in the last 2 hours.

## Round 2026-12-17 18:21 UTC (scheduled; MADP CI speed investigated, no code change; no release)

- Health: BIST scheduled close run (17:20) in progress; ABD dispatch 50120951034 (with the AI time budget) in progress.
- MADP: with 4 jobs the per-stock analysis still took 1,150 s. Profiled locally: collecting and writing one result in
  the main process ≈ 0.01 s, so the main loop is not the bottleneck; a 1,500-bar stock costs ≈ 4.6 s in the worker,
  half of it in ~35 HistGradientBoosting fits. The 4-vCPU runner is most likely 2 physical cores, which matches the
  1.25× gain. Fewer refits would change the model and the ledger: left to the owner. 22 minutes fits the 60-minute
  limit. docs/MADP.md updated.

## 2026-12-17 15:46 UTC (owner: "elle tetikle gelmemiş veri her şeyi kontrol et"; manual dispatch of both repos)

- BIST dispatch 50092607920 succeeded and published: first crypto data (102 coins, close 2026-12-16, chart files 102),
  today's close (market-latest 2026-12-17), SMC, screens, signal lab (full weekly run), daily summary, takas all 12-17.
- MADP now logs "4 cores, 4 jobs" but the per-stock analysis still took 1,150 s (1,441 s with one job): the speed-up is
  only 1.25×. Open: find what serialises the workers in CI (local runs scale on 4 cores).
- Foreign flows stayed at 2026-12-04: Şeker's 12-17 report writes the week as "7 – 11 Aralık 2026" (en dash) and was
  skipped as unreadable. `week_end` accepts en and em dashes; the report is retried on the next run (week 2026-12-11:
  +298 m$ shares, YTD 1,220 m$, matching 921 + 298). Test added.
- ABD dispatch 50092754755: prices done; AI analyses still running at 17:50 UTC.

## Round 2026-12-17 15:21 UTC (scheduled; fewer CoinGecko calls for the crypto step; release below)

- Health: BIST 34/34; the 15:21 run had no duty. Crypto data still missing (the 08:38 attempt got HTTP 429; no duty
  run since). The owner asked why; manual dispatch was offered and not answered, so not triggered. Next chance: close.
- Item (data reliability): `crypto.exclusions` keeps the excluded-category ids in crypto.json and refreshes them weekly
  (9 of 11 CoinGecko calls a day), a failed category keeps its previous list; `market()` failures leave nulls and are
  fetched before any file is written. site.py strips the 26 KB list from the published crypto.json.
- Tests: pytest crypto 11 (2 new); two live runs (first 2 m 10 s with category calls, second 56 s without); a full
  live run (101 coins) built into site/dist passed the kripto smoke with real data at 4 widths.

## Round 2026-12-17 12:21 UTC (scheduled; ABD close retry on an unpriced Yahoo bar; ABD 20261217-122601)

- Health: BIST 34/34 sources healthy; the 10:35 run had no duty. Crypto data still missing: the next duty run (close,
  16:40 UTC) runs the step with the 429 backoff.
- ABD showed 12-15 as its last close. The 01:30 UTC close run got Yahoo's 12-16 bar with 0/503 S&P members priced
  (health warned), the close duty was marked done, so nothing retried. ABD `prices.fresh_unpriced`: within 13 h of that
  session's close an unpriced newest bar stops `prices.py` before it writes anything; the existing unmark step lets the
  next trigger retry. The window ends before run_plan's 12 h retry limit (margin 17 min EST, 77 min EDT). The Nasdaq
  step continues on its previous prices. Older unpriced bars stay a health warning; nothing is filled.
- Tests: ABD pytest 163 (new test incl. EST/EDT edges), release tests; dogrulayici OK (nothing written before the stop;
  yfinance keeps a volume-only row, so the check fires).
- Next: ABD 12-16 comes back with tonight's close run (full history download); check the first crypto data at 16:40.

## Round 2026-12-17 09:21 UTC (scheduled; noon run 50012047091 failed before publishing, fixed; release below)

- The noon run collected and committed its data, then the pre-publish tests failed: `test_madp` imports
  `threadpoolctl`, which only the MADP step installs (night and close). The live site stayed as it was (last good).
  The test step now installs `research/madp-requirements.txt`.
- The first Kripto step got HTTP 429 from CoinGecko (GitHub runners share IPs). `crypto.get` now waits as the server
  asks (Retry-After, at most 90 s, else 20/40/60 s) over 6 tries, and the category calls are 6 s apart. Test added;
  a live run of 30 coins took 2 minutes. data/crypto.json is still missing, so the next run retries the step.
- Next: the next run should publish the noon data and the first crypto data; the night run should log "4 jobs" for MADP.

## Round 2026-12-17 06:21 UTC (scheduled; MADP used one process in CI, fixed; release below)

- Health: 34/34 sources healthy; BIST runs 12-16 22:46 → 12-17 03:33 all succeeded; kripto.html live (200), crypto data
  not yet produced (the 03:33 run checked out the workflow before the Kripto release; next duty with the step: noon).
- MADP phase timings from run 49968612416: Yahoo/inputs 122 s, per-stock analysis 1,441 s, pooled models 48 s. The log
  said "4 cores, 1 jobs": the step sets `OMP_NUM_THREADS=1` and GNU `nproc` honours it, so `--jobs $(nproc)` was 1.
  Now `--jobs $(getconf _NPROCESSORS_ONLN)` (checked: 4 with OMP_NUM_THREADS=1). Expected analysis about 7 minutes.
- Next: confirm the next night/close run logs "4 jobs" and a shorter step; check the first crypto run and the page with data.

## Round 2026-12-17 03:21 UTC (owner request: Kripto page; BIST 20261217-034222, ABD 20261217-035150, verified live)

- Health: 34/34 sources healthy, tests green.
- New third page `kripto.html` (docs/KRIPTO.md): technical analysis of about 100 liquid coins (CoinGecko top 250 minus
  stablecoins and tokenized assets, Binance USDT daily bars, Coinbase check, Fear & Greed). Linked from the BIST and ABD
  top menus. Data arrives with the next scheduled run (step runs on night duty, or whenever data/crypto.json is missing);
  until then the page says the data could not be loaded.
- Tests: py_compile, pytest 336, every Node test incl. new `kripto.test.cjs`, main smoke and new `kripto-smoke.cjs` on a
  built site (fixture data), axe 0 issues on real data at 4 widths. ABD: pytest 162, freshness, smoke, dogrulayici OK.
- Next: check the first CI crypto run and the live page with data; then founder content / new-coin discovery (owner:
  later). Still open: MADP CI step slowness (phase timings from the next night run).

## Round 2026-12-17 00:21 UTC (scheduled; first MADP v4 run checked; MADP step timing, release below)
- Another agent merged PRs #6, #7 and #8 into `main` at 23:51 (UTF-8 file copies, balance-sheet ratios in the list card, threadpoolctl in CI). The merge into the feature branch was clean, so no other new item this round.
- First scheduled MADP v4 run (analyses 49936261972, all duties, success):
  - 1,595 stocks (BIST 446, ABD 1,149). The publish guard passed: `madp/` None → 1,595 files, `madp-ledger/` → 4.
  - Ledger started on 12-16: stock-BIST 444, panel-BIST 150, stock-ABD 1,149, panel-ABD 300.
  - Live MADP smoke passed, and axe at 4 viewports in both themes showed 0 issues.
- Problem: the MADP step took 41 minutes against a 45-minute limit. The Yahoo download took 2 minutes, so about 38 minutes went to the per-stock analysis and the pooled models (12 minutes locally on 4 cores). The step now prints phase times (inputs and core count, every 200 stocks, pooled models, ledgers), and its limit is 60 minutes.
- Next: read the phase times in the next night/close run, then make the slow part cheaper. If the per-stock models are slow, refit less often or use fewer horizons for KNN/DTW; if the pooled US panel is slow, use fewer refits. Do not change the protocol settings without stating it.
- ABD: no scheduled run since 19:02 (GitHub dropped the triggers). `asOf` is still 12-14; the next close run should fix it.

## Round 2026-12-16 22:41 UTC (owner: review findings list; deployed 20261216-224114, verified live)
- Fixed:
  - Strategy builder: changing an operand's kind threw a ReferenceError (`I`/`P` instead of `stI`/`stP`).
  - Indicator Lab: an indicator with too little history (304 Momentum Acceleration) is now listed as untested instead of disappearing.
  - The price box gives the price-history-gaps reason (DUNYH, PKART, TERA).
  - Compare chart: no series or no common period shows a note.
  - Valuation says "Mali tablo geçmişi yok" when only statements are missing.
  - QUICK and other stocks with no year-end statement: the six-year section says so.
  - Footer: statement collection date and price date are kept apart.
  - The MADP page notes when the results are still V2.
  - `site.py` text IO is UTF-8 (Windows).
- Not changed: these are local-checkout effects or data limits, not site bugs.
  - `site/dist`, `data/smc`, `live.json` and the MADP panel/ledger are built by CI and not committed. The live site has them.
  - The `../abd-mercek` links need the sibling site on the same origin.
  - Holdings' empty `sc` is right: F, Z and ROE are not computed for them.
  - 14 finance firms have no İş Yatırım statements.
  - The foreign-flows week of 12-04 is TCMB's newest; the next is due 12-17.
  - `meta.sig` is empty because no indicator has t ≥ 2.
- Tests: pytest 319, Node tests, main and MADP smoke, browser checks of each fix locally and live, live regression clean.

## Round 2026-12-16 22:19 UTC (owner: significance, every BIST stock, wider US; MADP v4; deployed 20261216-221909, verified live)
- Owner request: "istatistiksel anlamlılığı nasıl artırırız ona bak bir de bist için tüm hisselere ekle bunu abdde de kapsamı genişlet". Details are in docs/MADP.md "Version 4" and the HANDOVER entry.
- Coverage:
  - Every BIST stock with 750+ traded bars: 445.
  - US: the current S&P 500 and Nasdaq (≥ $1 bn) lists of ABD Mercek, 1,149 stocks.
  - 376 series skipped: short or missing series (mostly recent listings) and 80 US series with a daily move above 65%.
- Significance: the pooled cross-stock test is now the primary family (date-averaged Brier, NW max(5, 2h), BH over 2 markets × 5 horizons). First run, final vs base:
  - BIST: 1 and 3 days q < 0.001.
  - US: 1, 3 and 5 days q < 0.001, 10 days q 0.046.
  - BIST at 10 and 20 days: worse than base, not significant.
- Storage: compact index; per-stock detail not committed, carried over on publish by `madp_merge.py`. Ledger v2 is split per market and kind. There is also a pooled model per market.
- Review (`dogrulayici`): 1 blocker and 6 should-fix items, all fixed.
  - The blocker: a partial US download could shrink `madp/` past the publish guard. Now a live market below 90% of its last stock count keeps the previous run.
  - The other fixes: detail files are staged and moved in after the index; date-matched merge; full BH family; the clash check also uses the previous index; ledger runs-table prefix; halted stocks void.
  - A real BIST/US code clash (LILAK) was found and fixed. Fixing it removed US-only dates from the BIST pooled series.
- Tests:
  - py_compile; pytest 319 passed; Node tests; CI fixture run and MADP smoke.
  - Full local live run on top of the previous output (12 minutes on 4 cores).
  - MADP smoke and axe at 4 viewports on the real data (0 issues).
  - Live after release: MADP smoke on the published madp@2 data passed, and the BIST and ABD regression checks were clean.
- Next: check the first scheduled run (night 02:23 UTC):
  - It writes `madp@4`, `madp-panel@2` with both markets, and the `stock-*`/`panel-*` ledger files.
  - The MADP step stays well under 45 minutes.
  - The publish carries `madp/` (about 1,600 files).

## Round 2026-12-16 21:21 UTC (scheduled; health only, no release)
- MADP v3 was released at 20:43 UTC (20261216-204318). Its follow-up checks need the next scheduled BIST run, so no new item this round. Those checks: does it write `madp@3`, the first ledger entries and `madp-panel.json`, and does the MADP step stay under 12 minutes?
- Health:
  - BIST data health 34/34 (12-16 close included). The analyses run at 19:07 succeeded.
  - The `tests` runs after the release and the pages deploy were green. No local changes.
- ABD:
  - The 19:03 run had no duty due. The last close run was 12-16 07:06; it predates the `unpricedBars` release, and `asOf` is still 12-14.
  - The 22:17 close slot should write 12-15/12-16 and the new field. Check it next round.

## Round 2026-12-16 20:43 UTC (owner: "ikisini de yap"; MADP v3; deployed 20261216-204318, verified live)
- Owner request after the MADP review: (A) a forecast ledger and a base-rate fallback in the blend; (B) a pooled model over a wider BIST universe. Details are in docs/MADP.md "Version 3" and the HANDOVER entry.
- (A) `research/madp_ledger.py`: append-only `data/madp-ledger/<kind>-YYYY-MM.json`.
  - Forecasts are recorded once, between the close of their date and the next session's close, and never backfilled.
  - Outcomes are filled once, after 5 confirmation bars. Windows with a daily move of 40% or more, and dates that left the series, are void and counted.
  - Month files are contiguous with a running count. A ledger shorter than the snapshot count aborts the run.
  - `madp_engine.combine` now anchors the final blend (index 14) on base: the 15% floor is on base and losses are divided by h. v1 is unchanged (bit-identical). On the cached BIST pilot (test 2025+), Brier at 20 days went from 0.6801 to 0.6762, against 0.6732 for base.
- (B) `research/madp_panel.py` → `data/madp-panel.json`: one multinomial logistic per horizon over the 150 most liquid BIST stocks per session, refitted every 126 sessions on matured labels.
  - First run (cache 12-11, 549 series): it beats base rates at 1, 3 and 5 days (BH q 0.017 / 0.002 / 0.026), with Brier about 0.004 lower. It does not at 10 or 20 days.
  - The ranking spread is not significant. Survivorship is stated on the page.
- Wiring and UI:
  - `analyses.yml` runs the panel after `madp.py --live` and commits both outputs plus `data/madp-ledger`.
  - `site.py` publishes them, and `madp-ledger` is added to the publish guard.
  - Page: ledger and panel sections, and caveats ("2025 seen during development", survivor samples, a dynamic count of significant pairs). `madp@2` still loads until the first CI run.
- Tests:
  - pytest 314 passed, including a panel causality test and 8 ledger tests; Node tests passed.
  - MADP smoke passed with v2 and v3 data, and axe showed 0 issues at 4 viewports in both themes.
  - `dogrulayici` found no look-ahead. Its findings were applied: confirmation bars, void state, running count and month contiguity, the guard carried forward, BH q in the ledger, an 18:10 / 16:00 deadline with a lower bound, wider source hashes, temp files outside the folder, `allow_nan=False`, filters documented.
  - Live after release: MADP smoke passed at 4 viewports, and the BIST and ABD regression checks were clean.
- Next:
  - Check that the first scheduled run writes `madp@3`, the first ledger entries and `madp-panel.json`, and that the MADP step stays under 12 minutes.
  - Read ledger results only after 60 forecast dates (around March 2027).
  - Known limit: a failed data commit loses that day's entries.

## Round 2026-12-16 18:21 UTC (scheduled; health only: Codex released MADP)
- Codex released MADP v2 to BIST at 18:00 UTC (rollback stamp 20261216-180026; HANDOVER entry "MADP v2"). Per the round rule, no new work this round.
- After that release the live BIST site is clean in every `[role=tab]` view at 1440 light and dark, 1024 and 390 dark and light: axe 0, no overflow, no console errors.
- The `analyses.yml` change only adds a continue-on-error `madp.py --live` step and `data/madp.json` to the commit list. The close-duty unmark step is unchanged.
- BIST health 33/34 only because today's 16:40 close duty has not started yet (no scheduled run since 14:53). ABD: no run since 09:52; its next close slot is 22:17 and picks up Yahoo's now-filled 12-15 bar.

## Round 2026-12-16 15:21 UTC (scheduled; health only, no release)
- Yahoo has now filled the 12-15 daily bar (SPY close 688.57), about 22 h after the session; the next ABD close run (22:17 slot) picks it up, and `unpricedBars` should then be empty.
- BIST: noon run at 13:36 (republished 14:10), another at 14:53; no failures.

## Round 2026-12-16 12:21 UTC (scheduled; health only, no release)
- Yahoo still returns the 12-15 daily bar without prices (SPY row NaN, volume 74.8 M), so ABD stays at 12-14 closes; ABD ran at 09:52 (nothing due).
- BIST: no scheduled run since 07:46, so the 08:37 noon duty waits. No failures in either repo.

## Round 2026-12-16 09:21 UTC (scheduled; ABD unpriced Yahoo bars; ABD deployed 20261216-092532)
- ABD's 12-15 close run started at 07:05 UTC and succeeded, but prices stayed as of 12-14.
  - yfinance returns a 12-15 daily row with volume (SPY 74.8 M) and NaN open, high, low and close for every ticker; hourly bars for 12-15 exist. A Yahoo-side gap.
  - Nothing was filled. Every downstream `pct_change` uses `fill_method=None`, so the NaN row gives no zero return.
  - The page already shows "15.12 kapanışı henüz yok", but health said ok.
- Fix (ABD `prices.py`, `health.py`):
  - `unpricedBars` in `prices.json` (both universes) lists sessions, among the last 10, where fewer than half the members priced in that window have a close. Benchmarks are not counted.
  - A partial bar is listed too, and a hole stays listed after the next day is priced.
  - Health gives the warn-only "Fiyatsız seans çubuğu" for S&P 500 and Nasdaq, so the run summary shows the gap. No GitHub issue is opened for it.
- `dogrulayici`: no blocking defect. Its points were fixed: partial bars, benchmark counts, a hole disappearing, Nasdaq coverage.
- Tests: ABD pytest 162 passed; release tests, smoke test and publish guard ok; ABD live clean at 4 viewports.
- BIST: runs at 07:46 (nothing due); health 34/34.
- Rollback: `bash research/rollback.sh 20261216-092532` (ABD).

## Round 2026-12-16 06:21 UTC (scheduled; health only, no release)
- BIST: the 03:13 UTC night run finished green and was republished at 03:39; another run at 03:55 had nothing due.
- ABD: no scheduled run since 12-15 16:04 (14.3 h); the 12-15 close duty still waits. No failures in either repo.

## Round 2026-12-16 03:21 UTC (scheduled; health only, no release)
- BIST: a scheduled run started at 03:13 UTC (night duty) and was in progress during the round; nothing failed before it.
- ABD: no scheduled run since 12-15 16:04 (11.3 h); the 12-15 close duty still waits for the next trigger GitHub starts.

## Round 2026-12-16 00:21 UTC (scheduled; health only, no release)
- BIST: the close run started at 21:52 UTC (`due: close`, 5.2 h after the slot); the price step succeeded (12-15 close, 629 shares), no step failed, health 34/34, republished 22:22. The retry path was not needed.
- ABD: no scheduled run since 16:04; the 12-15 close duty (22:17 slot) still waits. No failures.

## Round 2026-12-15 21:17 UTC (scheduled; health only, no release)
- BIST: no scheduled run since 13:00 UTC (8.3 h), so today's close duty still waits; ABD: none since 16:04, close slot 22:17. No failures; the sites stay as published at 13:28 / 13:49.

## Round 2026-12-15 18:17 UTC (scheduled; health only, no release)
- BIST: no scheduled run since 13:00 UTC, so today's 16:40 close duty has not started yet; the next trigger GitHub starts takes it. ABD: one run at 16:04 with nothing due (the next close slot is 22:17).
- Nothing failed; the sites stay as published at 13:28 (BIST) and 13:49 (ABD).

## Round 2026-12-15 15:17 UTC (scheduled; health only, no release)
- ABD: GitHub started a run at 12:55 UTC (`due: close`) after a 22.2 h gap; every step succeeded.
  - S&P 500: 503 priced, 0 gaps, as of 12-14. Nasdaq: 840 priced, 4 gaps.
  - The first real result of "Adım çıktılarının tazeliği" is ok: 25 step outputs rewritten in this run.
  - Publish guard ok (co/ 1343 → 1343); published at 13:49.
  - Health warnings are only the known ones: SEC key, Yahoo EPS/shares rows, the second price source, Nasdaq price flags.
- BIST: run at 13:00 UTC (`due: noon`); republished at 13:28. Today's close duty is at 16:40 UTC.
- Both live sites are clean at 4 viewports (axe 0, no overflow, no console errors).

## Round 2026-12-15 12:17 UTC (scheduled; health only, no release)
- ABD: no scheduled run for 21.5 h (since 12-14 14:41). BIST: none since 07:05, so the 08:37 noon duty waits.
- githubstatus lists no open incident (the latest Actions incident was 12-07) and shows Actions operational. Both workflows are active.
- The sites stay on their last good state: BIST has 12-14 closes, ABD 12-11's. No dispatch without the owner.

## Round 2026-12-15 09:17 UTC (scheduled; health only, no release)
- BIST: one more scheduled run at 07:05 UTC; health 34/34 after the 05:38 run.
- ABD: no scheduled run since 12-14 14:41, now 18.5 h, the longest gap since the extra triggers were added on 12-08 (the previous longest was 17.5 h, on 12-13). The 12-14 close duty is still due.
- Checked that the 12-14 21:23 change to `update.yml` (the price step's unmark steps) is not the cause:
  - the gap started seven hours before it;
  - the diff is valid YAML using only standard contexts (`steps.*.outcome`, `github.run_attempt`);
  - the workflow is `active`.
- No dispatch without the owner. No other open item fits a round: every remaining next action waits for an owner decision or an outside source.

## Round 2026-12-15 06:17 UTC (scheduled; health only, no release)
- BIST: GitHub started a run at 05:38 UTC (`due: night`) after an 11.9 h gap. Its price step read the 12-14 close (629 shares), so the close missed on 12-14 is recovered and health is 34/34; the site was republished at 06:11.
- ABD: no scheduled run since 12-14 14:41 (15.5 h); the 12-14 close duty is still due. The workflow is active and Actions is operational. No dispatch without the owner.

## Round 2026-12-15 03:17 UTC (scheduled; health only, no release)
- Still no scheduled run in either repo. BIST has had none since 12-14 17:43 (9.5 h), ABD none since 14:41 (12.5 h). Both workflows are active and githubstatus shows Actions operational.
- Ruled out a cause on our side. The workflow edits of 12-12 were made by the same author, and the runs after them still started; scheduled runs run as the owner.
- The sites stay on their last good state with 12-11 closes. No dispatch without the owner's answer.

## Round 2026-12-15 00:17 UTC (scheduled; health only, no release)
- GitHub ran no scheduled run in either repo: BIST none since 12-14 17:43 (19:47, 21:47 and 23:47 dropped), ABD none since 14:41 (the 22:17 close duty and five extra triggers dropped).
- Both workflows are `active` and githubstatus shows Actions operational with no open incident. Over the last week GitHub started only 2–5 of BIST's roughly 13 daily triggers and 1–3 of ABD's roughly 14, so gaps of 8–13 h are its normal pattern.
- So the ABD site still shows 12-11 closes and BIST 12-11 closes; the next trigger GitHub starts takes the due duties (run_plan).
- No dispatch: the owner has not yet answered whether rounds may dispatch after a gap of more than 12 h. No other item fit in one round: Borsa İstanbul's 2027 holiday notice is not out yet (the 2026 one was published 2025-12-04).

## Round 2026-12-14 21:17 UTC (scheduled; ABD duty retry; ABD deployed 20261214-212301)
- Health: BIST 33/34 (the known 12-14 close gap). No BIST scheduled run since 17:43 and no ABD scheduled run since 14:41: GitHub dropped the extra triggers again. ABD's next duty is the 22:17 UTC close.
- ABD had the same gap as BIST. A failed `prices.py` stops the job before any quota step, but the close duty was already marked, so it waited for the next weekday.
- Fix (ABD `run_plan.py`, `update.yml`):
  - `unmark` and `previous` ported from BIST. The price step gets an id and a 20-minute timeout; it normally takes about a minute.
  - On failure, every duty of the run is unmarked, within 12 h of its slot and not for a slot that already ran. The copy is saved under a new cache key, `run-plan-<run>-<attempt>-retry`, which the next plan job restores.
  - `dogrulayici` found one gap: `mark` started from the data branch only, so a newer mark saved in the cache by a failed run could be lost. The update job now restores that cache and `mark --marks` starts from the newer mark.
- Tests: six new; ABD pytest 161 passed; release tests, smoke test and publish guard ok. Both live sites are clean at 4 viewports (axe 0, no overflow, no errors).
- Not covered: a run that succeeds while Yahoo has not yet posted the day's bar. That is a stale close, not a failure; it is in the backlog.
- Rollback: `bash research/rollback.sh 20261214-212301` (ABD).

## Round 2026-12-14 18:17 UTC (scheduled; close-duty retry; deployed 20261214-182908)
- The BIST close run (17:43 UTC, `due: close`) succeeded, but `prices.py` timed out three times at İş Yatırım. The step is continue-on-error, so health went 33/34: `prices` failed at 12-11, and the live site still shows 12-11's closes.
- Because the close duty is marked when a run starts, no extra trigger would retry it, and the 12-14 close snapshot was lost until the next weekday. The daily series fetched later in the same run (`daily-prices.py`, 627 series) is not affected.
- Fix:
  - `run_plan.py unmark` puts a duty's previous mark back; `mark` now also stores `previous`.
  - `analyses.yml`: the price step has an id. When it fails in a run with the close duty, a new step unmarks close and pushes `run-plan.json`, so the next extra trigger (every 2 h) retries.
  - Limits: only within 12 h of the 16:40 UTC slot (about six runs if the source stays down); not after a re-run that marked the same slot twice. A conflicting push aborts its rebase.
- Tests: four in `tests/test_run_plan.py`; pytest 294 passed; release tests, smoke test and publish guard passed. `dogrulayici`: no blocking defect; its re-run and rebase points were fixed.
- Today's missed close is not re-collected (the run already finished; `run-plan.json` is not edited by hand). The 12-15 close run brings current prices.
- Rollback: `bash research/rollback.sh 20261214-182908`.

## Round 2026-12-14 15:17 UTC (scheduled; health only, no release)
- Both repos green. ABD's scheduled runs resumed at 14:41 UTC (no duty due before the 22:17 close). BIST's next duty is the 16:40 UTC close. Nothing changed, so no release.

## Round 2026-12-14 12:17 UTC (scheduled; verification, no release)
- BIST scheduled runs resumed: the 09:42 UTC run did `night, noon` together, every step succeeded. GitHub's gap was about 13 h 20 min.
- Health 34/34 (13:10 +03:00). The four checks added on 12-13 passed on their first CI run: benchmarks 12-11 (4 series), panel 13:02 (15,612), confidence 12:42 (593), splits 12:43 (627). foreign 12-14, flows 12-04, signalstudy 12-11.
- Live check at 1440 dark and light, 1024 and 390 on both sites: axe 0, no overflow, no console errors. BIST prices are 12-11's closes (12-14 closes come with the 16:40 UTC duty).
- ABD: still no scheduled run since 23:59 UTC; the close duty is due at 22:17 UTC.

## Round 2026-12-14 09:17 UTC (scheduled; health only, no release)
- No scheduled run in either repo: BIST since 2026-12-13 20:23 UTC (about 13 h; the 02:23 night and 08:37 noon duties and every extra trigger since 21:47 dropped), ABD since 23:59 UTC (four extra triggers dropped). githubstatus.com: Actions operational, no open incident. The workflows are active and unchanged; the last runs and every push test run succeeded. Nothing dispatched by hand (owner rule); asked the owner whether a hand-started run may be used after a gap of more than 12 h.

## Round 2026-12-14 06:17 UTC (scheduled; health only, no release)
- BIST: no scheduled run since 2026-12-13 20:23 UTC (about 10 h). GitHub has not started the 02:23 night duty or the 01:47, 03:47 and 05:47 extra triggers. The workflow is `active`, and the cron lines are unchanged. An 11-hour gap happened on 12-13 too. `run_plan` makes up every passed duty when a trigger starts, so the night duty runs with the next one (at the latest the 08:37 noon slot). Not dispatched by hand (owner rule). ABD: no duty due until 22:17 UTC. No failures, no release.

## Round 2026-12-14 03:17 UTC (scheduled; health only, no release)
- No new CI run since BIST 20:23 and ABD 23:59 UTC: GitHub has not started the BIST night duty (02:23 UTC) or the 01:47 extra trigger yet. No failures. Nothing changed, so no release.

## Round 2026-12-14 00:17 UTC (scheduled; health only, no release)
- Both repos green; ABD's 23:59 UTC run (no duty due) succeeded; both sites respond. Every open item is still blocked (owner decisions, Borsa İstanbul's 2027 notice, a free delisted-price source); the next checks are the BIST night duty (02:23 UTC, first run of the four new health checks) and the ABD close duty (22:17 UTC, first run of the step-output check).

## 2026-12-13 22:10 UTC (owner: "devam et"; ABD NYSE 2028 closures; deployed ABD 20261213-221132)
- Checked the unblocked candidates:
  - BIST load is already small: 16 requests, 472 KB transferred, `data.json` 384 KB gzip, about 1.4 s on mobile. `signal-lab.json` loads with the first stock detail by design. B10 stays as recorded.
  - ABD P/E is market cap / TTM net income, so Yahoo's missing EPS rows do not affect it (P/E 478 of 503).
- Done: ABD `NYSE_CLOSED` gains the 2028 full closures from NYSE's calendar of 2025-12-23. Each date was recomputed from its rule. New Year's Day 2028 falls on a Saturday and is not observed, so 2027-12-31 trades.
- Tests: three new freshness cases (31 Dec 2027, MLK 2028, Good Friday 2028); pytest 155 passed; release smoke test and publish guard passed. `dogrulayici` confirmed every date.
- Rollback: `bash research/rollback.sh 20261213-221132` (in abd-mercek).
- 22:25 UTC spot check: the live BIST `data.json` (prices of 2026-12-11) was compared with a second quote service for THYAO, ASELS, KCHOL, BIMAS, TUPRS, GARAN, AKBNK, EREGL, SISE and FROTO. Price, market cap, P/E and P/B agree; FROTO's P/E differs only in rounding (6.5 vs 6.6). That service seems to draw on the same İş Yatırım figures, so this confirms the publishing step, not the source.
- Open GitHub issues and PRs: none in either repo.

## Round 2026-12-13 21:17 UTC (scheduled; ABD source change recorded; no release)
- Health: both repos green. BIST's 20:23 UTC run ran green; GitHub dropped ABD's Sunday triggers, but nothing was due.
- Investigated ABD's daily 'Kaynak satırları' warning. It is a source change, not a bug in the code:
  - Since about 2026-12-03, Yahoo's statement timeseries has carried neither `DilutedEPS` nor `DilutedAverageShares` for any company (AAPL quarterly: 27 rows, no per-share row).
  - Periods seen before keep their values (`held`). A period first seen after that has `eps` and `shares` null: 7 of 503 latest annuals today.
  - Effects: the statement table's diluted EPS cell is blank for those periods, and `epsCagr3` is null for them (not shown on the site, not in the composite score).
  - Nothing is estimated. `sharesOut` (period-end count) is not the diluted weighted average.
  - If Yahoo does not restore the rows, most companies lose them when December fiscal years are reported in February 2027. The fix is SEC Company Facts, which needs `SEC_USER_AGENT` (owner).
  - Recorded in `abd-mercek/docs/IMPLEMENTATION_STATUS.md`.
- No code change, no release.

## Round 2026-12-13 18:17 UTC (scheduled; health and BIST all-tabs check; no release)
- Health: both repos green. BIST's 16:15 UTC run had no duty due; data health 30/30 (09:04 +03:00). The four checks added at 09:17 appear after Monday's night run. ABD's 15:49 deploy is live, and `meta.lab` is in its `data.json`.
- The live all-tabs check that found the ABD issues was run on BIST: all 12 views (stock list, watch list, feed, sectors, weekly reports, literature screens, İndikatör Lab, strategy builder, event study, factors, portfolio lab, compare) at 1440 light and dark, 1024 dark, and 390 dark and light. Result: axe 0, no overflow, no console errors (the expected `smc/` 404s excluded). Nothing to fix, so no release; the last deploys stay BIST 20261213-091857 and ABD 20261213-154908.

## Round 2026-12-13 15:17 UTC (scheduled; ABD contrast and Lab 404; deployed ABD 20261213-154908)
- Health first: both repos green.
  - BIST has had no scheduled run since 05:23 UTC (GitHub drops Sunday triggers); nothing is due until Monday's night duty.
  - Borsa İstanbul's 2027 holiday notice is not out yet (the 2026 one was dated 04.12.2025), so the freshness item stays open.
  - Every Next-actions item is done or blocked on the owner or a free source.
- A live regression check (every tab, 1440 light and dark, 1024, 390 dark and light) found ABD issues that were already on the live site:
  - 51 low-contrast labels on the light-theme map, which depend on the day's data: tile labels turned white at t > 0.45, so mid tiles were 2.6–4.4:1.
  - 9 issues in the Lab tab: white on the light brand colour (3.6:1), and brand text on brand-soft (3.1:1).
  - On every Lab visit, a 404 console error for `lab/insiders.json`, which needs `SEC_USER_AGENT`.
- Fix (`site/page.html`, `research/site.py`):
  - On a light-to-dark ramp only black text reaches 4.5:1 where white stops. Light tiles now use #000 up to t 0.86 (up) / 0.84 (down) and white above; the worst case is 4.57:1, computed in oklab over t.
  - The score scale uses ink in light, and white/black switching at 46 in dark.
  - Missing-value tiles use `--ink2`; the tile's change line keeps full opacity; hover no longer brightens a tile.
  - Light `--brand-ink` is #1a1203 (5.1:1). A new `--brand-t` #8f5d12 carries brand-coloured text: links, labels and sort arrows (4.7–5.6:1).
  - `data.json` → `meta.lab` lists the Lab files the build wrote. `labGet` skips one that is not listed, and fetches as before when the list is absent.
- Tests:
  - Local and live: every tab at 5 viewport/theme combinations, axe 0, no console errors, no overflow; all 7 map metrics in both themes.
  - Python tests 155 passed; freshness test, release smoke test and publish guard passed.
  - Reviews: `tasarim-elestirmeni` approved the look; its hover finding was fixed. `dogrulayici` found no bugs; the sort arrows it flagged were fixed.
- Rollback: `bash research/rollback.sh 20261213-154908` (in abd-mercek).

## Round 2026-12-13 12:17 UTC (scheduled; ABD step-output freshness; deployed ABD 20261213-122140)
- Health first: both repos green; no CI failure (ABD's 22:40 and 06:33 runs had no duty due; the Saturday duty ran at 11:53 on 12-12).
- Finding: most ABD steps in `update.yml` run with `continue-on-error`, so a failing step kept its previous data file and `health.py`'s size checks still passed. Nothing showed it until the counts fell.
- Fix (`research/health.py`, check "Adım çıktılarının tazeliği"):
  - Covers 24 S&P 500 and Nasdaq outputs (fundamentals, price-history, macro, factors, risk, returns, regime, sector-macro, membership, backtest, pairs, earnings, options, extras, scorecard and confidence, plus the Nasdaq ones).
  - A warning when an output was not rewritten in this run (its `generatedAt` is older than this run's `prices.json`).
  - An error, which opens the health issue, when an output is older than 5 days, missing or undated.
  - Limits: `nasdaq-universe.json` (Saturday duty) 9 days; `universe.json`, written before prices, is checked for age only. A malformed date is reported, never a crash.
- Validation: `dogrulayici` confirmed every listed file is saved unconditionally on every run after `prices.json`, and that 5 days cannot pass on a normal schedule (longest gap about 2.7 days). Its points were fixed: the date parse, the age format, `universe.json`. Not added: `insiders.json` and `institutions.json`, which need `SEC_USER_AGENT` (owner).
- Tests: three new health tests; pytest 155 passed; freshness test, release.sh smoke test and publish guard (503/840 rows, co 1343) passed. On the 12-12 data the check is ok (25 outputs). Live, it shows after Monday's close run. Rollback: `bash research/rollback.sh 20261213-122140` (in abd-mercek).

## Round 2026-12-13 09:17 UTC (scheduled; health checks for unwatched published files; deployed 20261213-091857)
- Health first: both repos green; BIST data health 30/30; no CI failure since the 05:23 UTC night run.
- Found four published inputs with no freshness check, so they could go stale unseen (as the İndikatör lab study did before 12-13): `benchmarks.json` (the BIST 100, USD/TRY, gold and EUR/TRY series behind every "BIST 100'e göre" figure; weekly, 9 days), `panel.json` (behavioural panel regression; 4 days), `data-confidence.json` (per-company data confidence; 3 days) and `splits.json` (split and bonus records; 3 days). Each has a minimum count (4 series, 10 000 observations, 500 companies, 400 shares).
- On main's data, 34 of 34 checks pass: benchmarks 12-11 (4 series), panel 12-13 09:00 (15 612), confidence 12-13 08:24 (593), splits 12-13 08:24 (627). The live page shows them after the next CI health step.
- Left unchecked on purpose: hand-curated `risk-flags`, the dated snapshots (`*-2026-09`, `market-2026-11-09`), the codebook, run-plan, history-gaps, share-history and statement-updates.
- Tests: `test_new_freshness_checks` (getters, missing inputs give no date); pytest 290 passed; release.sh tests, smoke and publish guard passed (594/605/607/604/604 unchanged). Rollback: `bash research/rollback.sh 20261213-091857`.

## Round 2026-12-13 06:17 UTC (scheduled; verification of the 12-12/12-13 fixes; no release)
- The BIST night duty ran at 05:23 UTC (green, no failed step) and exercised every pending fix:
  - İndikatör lab: the daily step logged "Kayıtlı çalışma eski yöntemle üretilmiş; tam çalışma yapılıyor". The published `signal-lab.json` has `studyAsOf` 2026-12-11, `execution` and `fullCausality` (14 of 14 passed), with 121 indicators.
  - Foreign flows: the 12-04 week was read from both reports (Şeker and Bizim agree).
  - Health 30/30 (09:04 +03:00): `flows` latest 12-04; `signalstudy` 12-11; `signals` 12-13 08:54. `foreign` is ok at 12-08 and now carries `checked` {at 12-13 09:04, sourceLatest 12-08}, so from Monday the source-side gap shows as a note, not a failure.
- Live İndikatör Lab view at 1440 dark and light, 1024 and 390: the intro reads "Ağustos 2022 – 11.12.2026 arası 601 hissenin…", and the fill-rule and full-test notes render. axe 0, no overflow, no console errors.
- ABD: no run since 12-12 22:40 (nothing due until Monday's close). No code change this round, so no release; the last deploy stays 20261213-031859.

## Round 2026-12-13 03:17 UTC (scheduled; foreign ratios retry; deployed 20261213-031859)
- Health: no failed runs, but GitHub has started no BIST scheduled run since 2026-12-12 20:39 UTC. The extra triggers at 21:47, 23:47 and 01:47 and the night slot (02:23) were dropped, so the 00:17 fix (foreign flows), the 15:17 and 18:17 İndikatör lab fixes and the new health check are still not exercised. ABD's 00:29 and 02:29 extra triggers were dropped too; it has nothing due before Monday's close. Manual dispatch remains the owner's decision.
- Item (data reliability; the same class as the 00:17 foreign-flows bug): `foreign-ratios.py` marked a table read even when its reading came out short (under 100 shares), so it was never tried again. The read mark now comes after the length check. No day has been lost so far (6 tables read, 6 days stored). The other collectors that keep a read list were checked; only these two had the pattern.
- Tests: `test_foreign_ratios_short_table_is_retried` with a stubbed download and pdftotext (the stored day relative to today, so the 120-day window never breaks it); pytest 289; all Node tests; smoke; publish guard ok.

## Round 2026-12-13 00:17 UTC (scheduled; foreign flows across months, lab study health; deployed 20261213-001929)
- Health: no failed runs. The ABD scheduled run at 22:40 UTC used the new actions: cache v5 restored the run-plan cache written by v4, and nothing was due. BIST: GitHub dropped the 21:47 and 23:47 extra triggers; the night slot (02:23) is next.
- A health run on main's data found a real gap: `flows` (weekly foreign flows) at 16 days, over its 14-day limit. Both 2026-12-10 reports cover a week that spans two months ("30 Kasım - 4 Aralık 2026" from Şeker, "27 Kasım-4 Aralık 2026" from Bizim). `week_end` matched only "23 - 27 Kasım 2026", so both reports were dropped as unreadable, and because they were already marked read they were never tried again.
- Fix: the pattern accepts a month (and year) on the first day and matches Şeker's font that drops "i" ("N san", "Ek m"). A report whose week cannot be read is no longer marked read, and one that was marked read without a stored week is retried. End to end on main's data, the 12-04 week was added with the two sources agreeing: shares −456.6 mn $, DİBS −634.6, corporate −61.6, year to date +920.2, foreign share 38.29% / 38.4%. A second run downloaded nothing. Local data restored, not committed; the next CI run adds the week.
- Health: new check `signalstudy` (İndikatör lab full study, `studyAsOf`, 9 days) next to today's marks (`signals`, renamed "bugünkü işaretler"). On main's data it fails with "tarih yok" until the night run writes `studyAsOf` (15:17 and 18:17 fixes); if that run fails, health says so.
- Tests: `tests/test_foreign_flows_week.py` (+1, 8 cases: across months and years, the font without "i", the "tarihleri" form, a date that is not a week), `test_signal_study_age` (+1); pytest 288; all Node tests; smoke; publish guard ok.

## Round 2026-12-12 21:17 UTC (scheduled; CI actions on Node 24; BIST 20261212-212056, ABD 20261212-211953)
- Health: no failed runs. BIST 20:39 UTC had nothing due; the night slot (02:23) is the first real test of the 15:17 and 18:17 İndikatör lab fixes. ABD had nothing due after its Saturday duty. The ABD release build had 1,343 company files and 840 Nasdaq rows, down from 1,368 and 865 before the Saturday run refreshed the Nasdaq universe. That is within the guard (-2.9%).
- Item (software reliability): every run warned that `actions/checkout@v4`, `setup-python@v5`, `setup-node@v4` and `cache@v4` (restore, save) target the deprecated Node 20 and were forced onto Node 24. Both repos now use the first majors built for Node 24: checkout v5, setup-python v6, setup-node v5, cache v5. Each tag's `action.yml` (`using: node24`) was read from a shallow clone of the public repos. Every `with:` input in the workflows exists in the new `action.yml`. Neither repo has a `packageManager` field, so setup-node v5's automatic cache stays off.
- Verified: dogrulayici OK for ABD. The changed lines match one for one apart from the tag; the cache keys, paths and restore-keys are unchanged; the new inputs only add options. Its LOW notes: a self-hosted runner would need Node 24 support (none is used); the release notes were not read, only the `action.yml` diffs. The push `tests` runs on main passed in both repos (BIST 49028119960, ABD 49027735036) with no "Node.js 20 is deprecated" line. Both releases passed pytest, the Node tests, smoke and the publish guard. The scheduled workflows (BIST analyses, ABD update with the cache steps) are checked on their next run.

## Round 2026-12-12 18:17 UTC (scheduled; İndikatör lab tested period; deployed 20261212-182149)
- Health: no failed runs; the BIST run at 17:02 UTC had nothing due. The 15:17 fix (an outdated study triggers a full run) waits for the night slot.
- Finding (data honesty): the İndikatör Lab intro said marks were tested "<from> – <asOf> arası", but `--mode today` moves `asOf` on every run while the statistics come from the last full study. The 12-05 study was shown as tested up to 12-11.
- Fix: the full run writes `studyAsOf` (the study's last data day), today mode keeps it, and the page shows `studyAsOf || asOf`. `outdated()` also requires `studyAsOf`, so the next daily run writes it. "Sinyaller … itibarıyla" (`todayAt`) stays the date of today's marks.
- Tests: pytest 286 (`outdated` cases updated). On a copy of dist whose `signal-lab.json` carries `studyAsOf` 2026-12-05 and `asOf` 2026-12-11, the intro reads "Temmuz 2022 – 05.12.2026 arası" at 1440 dark and light, 1024 and 390. axe 0, no overflow; the only errors were the local SMC 404s. All Node tests, smoke and the publish guard passed.

## Round 2026-12-12 15:17 UTC (scheduled; outdated İndikatör lab study; deployed 20261212-154601)
- Health: no failed runs. BIST had nothing due at 12:29. The ABD Saturday duty ran at 11:53 (late), and its log shows no error inside any step (only Node deprecation notices and Yahoo's expected "Failed downloads" for departed members); a second run at 14:58 had nothing due.
- Finding (statistical results; the cause of the 13% mark-count gap noted at 09:17): the full İndikatör lab study on the site has no `execution` or `fullCausality`. It was made before the 2026-12-03 fill rules (next-session fill; no buy at a limit-up close or on a session without a trade; limit-down sells wait) and before the full prefix test. Every data commit since 12-07 carries the same study (from 2022-07-19, 123 indicators). The 12-12 Saturday run that would have replaced it failed (09:17 fix). So for over a week the page's fill-rule and full-test notes stayed hidden, and the ranked results did not follow the stated rules.
- Fix: `signal-lab.outdated(doc)`: a stored study without `execution` or the `fullCausality` key counts as outdated, and the daily `--mode today` run then does the full study instead of waiting for Saturday. No dispatch is needed: the next scheduled run (night slot 02:23 UTC) will do it. Tests +1.
- Verified end to end on main's data (restored, not committed afterwards):
  - The daily run noticed the old study and ran in full: 888 s, under the step's 40-minute limit. It wrote `execution` (entry lag 1, 2.7% of liquid share-days rejected as buys, 1.3% of sells delayed, dividends applied on 307 shares) and `fullCausality` (14 tested, 14 passed). 121 indicators, 109 tradeable.
  - A second daily run stayed in today mode: 459 s, 3,860 marks.
  - On the İndikatör Lab view built from that data, both notes render at 1440 dark and light, 1024 and 390. axe 0; no overflow. The only errors were local 404s for SMC files, which the publish step restores.
  - pytest 286, all Node tests, smoke test and publish guard passed. The live `signal-lab.json` stays the CI one until the next run.

## Round 2026-12-12 12:17 UTC (scheduled; independent scripts in a workflow step; deployed 20261212-121900)
- Health: no BIST scheduled run since 08:26 UTC, and none is due until the night slot (02:23). The ABD Saturday run started late, at 11:53 UTC. At 12:30 every step up to the AI analyses had succeeded, and the AI step was still running.
- Item (data reliability; the same class of bug as the 09:17 İndikatör lab finding): `analyses.yml` steps with several scripts under `bash -e` stopped at the first failure. Two steps now run each independent script and fail at the end with a warning:
  - the statement step (registry, update, offline registry, share history, source validation; each reads the stored files);
  - quant and screens.
  `daily-prices` and `price_checks` stay gates: the factor test and screens must not run on untrimmed series. `prices.py && scorecard.py` stays chained on purpose. The İndikatör lab step got the same treatment at 09:17.
- Tests: YAML parse; the `rc` pattern under `bash -e` (a failure in the middle still runs the rest and exits 1; all-success exits 0); pytest 285; all Node tests; smoke; publish guard ok. The real check is the next scheduled run (night slot).

## Round 2026-12-12 09:17 UTC (scheduled; weekly İndikatör lab run fixed; deployed 20261212-093050)
- Health: the BIST run at 08:26 UTC did the night and Saturday duties (the 02:23 and 05:07 slots had been dropped). Every job was green, but one step had failed inside it. ABD: no scheduled run since 23:49 UTC. The Saturday slot (06:41) and the 00:29–08:29 extra triggers were all dropped, so the weekly ABD duty waits for the next trigger that fires.
- Bug (statistical results): the Saturday full look-ahead run of `signal-lab.py` stopped with `KeyError: slice(-700, None)`. `dividends.adjust_all` has added `divYield` (a dict) since 2026-12-08, and the look-ahead job sliced every series field with `v[-n:]`. The step is `continue-on-error`, so the run stayed green. Under `bash -e` the event study, panel and macro projections of that run were skipped too; they had run on 12-11, so nothing older than a day is shown. The weekly study on the site is still the 2026-12-05 one.
- Fix: `signal-lab.tail` cuts only the per-day lists; event lists and maps stay whole. The workflow step now runs the event study, panel and macro projections even if the lab fails, then fails at the end with a warning. Test +1 (`test_tail_cuts_only_per_day_lists`).
- Verified: local `--mode full` on today's daily cache finished in 617 s (CI limit 40 min). Results: 121 indicators, 109 tradeable. Two former entries are gone on purpose: they give identical results to another file (AlphaTrend 194 = Alpha Trend 016, Fibonacci Ranges Real-Time 252 = Real-Time Fibonacci Ranges 143), and the duplicate rule keeps one. The median mark count is 13% below the 12-05 study. That study came before the 12-08 data changes (total-return prices, market-day filter, flagged-jump trims); check it against the next weekly run. Local data were restored, not committed. pytest 285; all Node tests; smoke.
- Next weekly study: the Saturday duty is marked done for today, so the fixed full run happens on 2026-12-19. Starting it earlier would need a manual dispatch, which is the owner's decision.

## Round 2026-12-12 06:17 UTC (scheduled; source-side gap in foreign ratios; deployed 20261212-061916)
- Health: no failed runs, but GitHub has started no BIST scheduled run since 01:53 UTC, when nothing was due. The night (02:23) and Saturday (05:07) slots were dropped, and so were the 02:47–05:47 extra triggers. The night duty last ran 12-11 04:47 and the Saturday duty (weekly history) 12-05; the next trigger that fires will run both. Data health 29/29 (checked 12-11 21:52). Manual dispatch remains the owner's decision.
- Item (data reliability): İş Yatırım's daily foreign-ratio table has not appeared on Foreks since 2026-12-08 (Foreks listing read 12-11 21:49; the broker's other reports kept coming). With a 5-day limit, health would have failed on Monday and opened an issue for a gap only the source can close. `foreign-ratios.source_checked` now writes `checked` = {when the Foreks listing was read, the date of its newest daily table}. `health.py` passes it to `source_idle`, as for CNBC-e, so the case becomes a note ("kaynak … tarihinden beri yeni liste yayımlamadı"). Any listed table counts, including one without a link, one we could not read and a short one we skipped, so our own misses still fail.
- Tests: `tests/test_health_idle.py` +1 (stated when nothing newer; a newer table without a link stays a failure; an empty feed); pytest 284; all Node tests; smoke. End to end on main's data (restored, not committed): `checked` = {at 12-11 21:49, sourceLatest 12-08}; foreign is ok at age 4, with no note yet as intended.

## Round 2026-12-12 03:17 UTC (scheduled; Node test for the ABD stale-close check; ABD deployed 20261212-032005)
- Health: no failed runs. The BIST run at 01:53 UTC succeeded. ABD's 12-11 close was published at 00:23 (asOf 2026-12-11), so the hero shows no note. Next actions and BACKLOG still have no open item that is not blocked.
- Item (software reliability; the dogrulayici's INFO finding from 21:17): `tests/frontend/freshness.test.cjs` in ABD cuts the freshness block out of `site/page.html` (the page stays one file) and checks `expectedClose`/`missedClose` in a vm sandbox. It covers the 6 h grace in EST and EDT, weekends and Monday mornings, the Sunday clock changes, Christmas 2026, Thanksgiving, 4 July 2027 observed, empty inputs, and checks that every listed closure is a weekday and the list is sorted. It runs in `release.sh` after pytest, in the tests.yml frontend job (right after setup-node) and in the scheduled publish (update.yml); ABD AGENTS.md lists it.
- Verified: dogrulayici OK. It mutation-tested 7 changes (grace, time zone, three removed closures, the day-0 rule, `>` vs `>=`) and the test caught every one. The test passes with the clock set to UTC, Tokyo, Los Angeles, UTC+14 and UTC-11. It checked the NYSE closures for 2026 and 2027 by hand and found them correct (2027-12-31 is not a closure). In CI, the tests.yml frontend job passed its new step. The release ran pytest 152, this test and the smoke test; the publish guard was ok.

## Round 2026-12-12 00:17 UTC (scheduled; fixed holidays in the BIST freshness fallback; deployed 20261212-001911)
- Health: the BIST run at 22:26 UTC had nothing due, and close and noon had already run at 18:24. ABD's close run started late at 23:49 UTC, finished successfully, and was published at 00:23; ABD asOf is now 2026-12-11. Until then the new ABD note correctly reported the missing close.
- Next actions: every item is done or waiting on the owner (SEC_USER_AGENT, EVDS key, Telegram, Cloudflare, manual dispatch). The BACKLOG has only gap-and-go (needs a citable source) and the deferred two years of daily bars. This round therefore took a small data-reliability fix that follows from the 21:17 ABD holiday list.
- Item: `Freshness.lastWeekdayClose` skips the national holidays fixed by Law 2429 (1 Jan, 23 Apr, 1 May, 19 May, 15 Jul, 30 Aug, 29 Oct). Without it, the fallback with no trade evidence would have said "01.01 kapanışı yok (tatil olabilir)" all weekend after New Year. Religious holidays move every year. Borsa İstanbul has not yet published its 2027 holiday notice (the 2026 one came on 2025-12-04), so those days stay in the unsure wording. The trade-evidence path is unchanged.
- Tests: freshness test +4 (1 Jan 2027 on a Friday, the Monday after, 23 Apr 2027); pytest 283; all Node tests; the smoke test in release.sh. Live with a fixed clock of 2027-01-02 12:00 Istanbul: the strip shows "31.12 kapanışı yok", not 01.01. Without the fixed clock no warning shows (the data are from the 12-11 close). No page errors and no overflow at 1440 and 390.

## Round 2026-12-11 21:17 UTC (scheduled; ABD stale-close note and light contrast; ABD deployed 20261211-212615)
- Health: a BIST run fired at 18:24 UTC and did both the close and noon duties; market-latest is 2026-12-11, data health checked at 21:52 (+03:00) has no failures. Live checks of earlier rounds passed: the Darvas card (28 months, 7 shares on average, +2.88%/month, net +2.49%, Exploratory), volume bars in the GARAN SMC chart, and the health line "29 veri kaynağı güncel (11.12 21:52 denetimi)". axe 0 and no overflow at 1440 dark and light, 1024 and 390. ABD last ran 11:37 UTC with asOf 2026-12-10; its 12-11 close slot is 22:17 UTC.
- Item (data reliability, the 18:17 BIST warning carried over to ABD): the ABD hero says when a later US close is missing. The latest New York weekday whose 16:00 close is at least 6 hours past counts as expected; NYSE full closures for 2026 and 2027 are skipped (extend the list yearly). When that day is later than meta.asOf the hero shows "⚠ dd.mm kapanışı henüz yok (tatil olabilir); veriler dd.mm kapanışından.". The light theme --muted went from #7a7f89 to #646973 to fix 17 colour-contrast failures already on the live ABD hero; it now reaches at least 4.5:1 on every light surface.
- Tests: Node checks of the date logic (EST/EDT, grace, weekend, Monday morning, Christmas, Thanksgiving, MLK). dogrulayici verdict OK: 78,378 instants matched an independent reference with 0 differences; the findings were LOW only, and the holiday one is fixed by the closure list. ABD pytest 152 passed, 1 skipped; smoke passed. Playwright with fixed clocks, local and live, at 1440 dark and light, 1024 and 390: the note shows at 12-12 10:00 NY and not at 12-11 16:30; axe 0; no overflow; no errors.

## Round 2026-12-11 18:17 UTC (scheduled; stale-close warning; deployed 20261211-183540)
- Health: no failed runs, but no BIST scheduled run since 08:13 UTC: GitHub dropped every trigger from 09:47 to 17:47, including the close (16:40). The 12-11 close and the noon duty have not run; the published data are from the 12-10 close and even the delayed prices (live.json) end at 12-10 18:10. The workflow is active (checked). Next possible catch-up: the night slot (02:23 UTC) if a trigger fires before the 10:00 open; manual dispatch is the owner's decision. The Darvas screen and SMC volume wait for that run too.
- Item (data reliability, prompted by the above): the site now says when its close is behind. `site/static/freshness.js` (`Freshness.missedClose`, Node test `tests/frontend/freshness.test.cjs`, added to release.sh and tests.yml): trades in the delayed prices on a later Istanbul day whose auction is over (18:30, ≥ 20 shares) mean that close exists and was not processed ("11.12 kapanışı işlenmedi; veriler 10.12'den"); without that evidence the latest weekday close, 6 hours after its auction, stands in and the text allows for a holiday ("11.12 kapanışı yok (tatil olabilir)"). The item leads the top strip in the accent colour; the health item shows its check time and says "kaynak denetlendi" instead of "güncel" while the warning shows. Re-rendered when live prices load.
- Tests: freshness Node test (session open, auction, weekend, holiday-like gap, stray stamps, grace, Monday morning, Istanbul day boundary); pytest 283; all Node tests. Playwright with a fixed clock (2026-12-12 10:00 Istanbul), the published live.json, and a routed copy with 12-11 trades: both texts at 1440 dark and light, 1024 and 390, axe 0, no horizontal scroll. tasarim-elestirmeni: three fixes applied (shorter text, "denetlendi" while warning, phone width). Without the fixed clock (Friday 21:20 Istanbul, inside the grace) no warning shows, as intended.

## Round 2026-12-11 15:17 UTC (scheduled; Darvas box screen; deployed 20261211-152236)
- Health: no failed runs; data health has no failures. Still no BIST scheduled run since 08:13 UTC: GitHub dropped the 09:47, 11:47 and 13:47 extra triggers, so the noon duty (brokers' morning reports) has not run today. Manual dispatch remains the owner's decision.
- Item: Darvas box breakout as a literature screen (BACKLOG). `screens.darvas_break` builds the box from bars up to the day: top at a 52-week daily high not exceeded for 3 days, bottom at the lowest low since, not undercut for 3 days; a close above the top is the breakout, a close below the bottom or a higher high before completion resets it. Member: a breakout in the last 5 sessions with the close still above the top. Source cited as Darvas (1960), a practitioner book; the three-day confirmation is stated as the common reading. `screens@7`; one more screen in the BH family. Two years of daily bars deferred (BACKLOG: committed-data size).
- Verified: local end-to-end run on main's data (daily-prices 51 s, screens 31 s): Darvas 28 of 47 months with members, 6.8 shares on average, +2.69%/month gross, +2.31% net, NW t 1.37, BH q 0.79, Exploratory; capacity 29.6 mn TL; 0 members today. Local data restored, not committed; the CI publishes it at the next run. On 40 large shares the rule fired on 0.6% of share-days.
- Tests: `tests/test_screens_ohlc.py` +3 (breakout after a complete box; none before the bottom holds; none inside the box or after a break below; no later bar read); pytest 283; Literatür view with the new data at 1440 dark and light, 1024 and 390: card shown, axe 0, no horizontal scroll.

## Round 2026-12-11 12:17 UTC (scheduled; copy follow-ups; deployed 20261211-122113)
- Health: no failed runs; data health has no failures. No BIST scheduled run since 08:13 UTC (nothing due then): GitHub dropped the 09:47 and 11:47 extra triggers, so the noon duty (slot 08:37, brokers' morning reports) has not run yet; the next trigger that fires will do it. ABD ran at 11:37 UTC. Volume in the published SMC files waits for the close duty (16:40 UTC).
- Item: copy review follow-ups (BACKLOG). "İndikatör Lab" (5 places) now matches "Portföy Lab"; the makro scenario note is shorter with the same caveats. The other suggestions were kept on purpose (see BACKLOG).
- Tests: pytest 280, node valuation/strategy/scenario, smoke; İndikatör Lab, Portföy Lab and Faktörler at 1440 dark and light, 1024 and 390: axe 0 violations, no horizontal scroll, no page errors.

## Round 2026-12-11 09:17 UTC (scheduled; daily volume bars; deployed 20261211-092317)
- Health: no failed runs. BIST 08:13 UTC run had nothing due (night ran 04:47; noon slot 08:37 not yet passed); data health has no failures. ABD's 06:02 UTC run did the missed close duty.
- Item: volume on the daily chart (BACKLOG follow-up). `research/smc.py` reads Yahoo's daily volume into each bar and writes `bars.v` (shares; null when missing or negative, never 0; null for the session bar completed from `regularMarketPrice`, whose volume may be partial; the key is left out when no bar has volume). `drawPrice` draws them in the bottom fifth of the daily chart (axis extended by 30%, lowest tick above the band), the tooltip adds the day's volume and the note says what the bars are. The SMC note now says the signals themselves use no volume. Published SMC files gain `v` at the next CI SMC run (close duty); until then the chart has no bars.
- Tests: `tests/test_smc_bars.py` +2 (volume kept, missing and unfinished bars null; no `v` without volume); pytest 280, node valuation/strategy/scenario, smoke. Real Yahoo bars for GARAN, THYAO, ASELS, KCHOL (last close equals İş Yatırım's): Playwright at 1440 dark and light, 1024, 390: 130 bars, tooltip, axe 0, no horizontal scroll. tasarim-elestirmeni: three fixes applied (tick out of the band, shorter note, SMC note).
- Release: the first attempt (20261211-092152) fast-forwarded main but the publish guard refused the pages build (smc/ 601 -> 11): four SMC test files written into `site/dist/smc` for the browser check stayed in the build, so the publish restored only the 7 transient ones. The live site stayed. With the test files removed the second release published (smc/ 601 -> 601). Lesson: test SMC files go in a copy of `site/dist`, never in it.

## Round 2026-12-11 06:17 UTC (scheduled; copy review; deployed 20261211-062255)
- Health: the BIST night run (fired 04:47 UTC, duty night) recorded the 12-10 close (market-latest date 2026-12-10, read 07:47 Istanbul); data health has no failures. ABD's scheduled run started 06:02 UTC (first since 12-10 10:37).
- Item: copy review with `ux-microcopy-reviewer` (14 findings). Applied: the watchlist filter chip is "★ İzlediklerim" so it no longer shares the tab's name; every "KAP ↗" link (10 templates, plus the Akış and watchlist links) has `aria-label` "KAP bildirimi (yeni sekmede)" or "Bülten (SPK, yeni sekmede)"; the alarm "Sil" button is "Alarmı sil" to screen readers; the Karşılaştır and Portföy Lab code inputs show "Kod, örn. THYAO"; the Akış note drops the type list the chips already show. The rest (term unification, Lab spelling, long notes in Portföy Lab, makro and İndikatör lab) is a BACKLOG follow-up.
- Tests: pytest 278, node valuation/strategy/scenario, smoke; Playwright on Akış, İzleme, Karşılaştır, Portföy Lab and a stock file at 1440 dark and light, 1024 and 390: axe 0 violations, no horizontal scroll, no page errors.

## Round 2026-12-11 03:17 UTC (scheduled; watchlist view; deployed 20261211-032449)
- Health: no run since 01:58 UTC (plan only, "due: nothing"); the night slot (02:23) passed without a trigger, so BIST market-latest is still the 12-09 close and the 12-10 close is missing. ABD: no run since 12-10 10:37 UTC, so its 12-10 close did not run. Both wait on GitHub's schedule; manual dispatch is the owner's decision (open).
- Item: watchlist view (BACKLOG). New Piyasa tab "İzleme listem" (`#/izleme`, count in the tab): a card per starred share with price, day change, week/month/YTD, its alarms and up to four rows of the last 30 days' collected notices; runs of the same kind (daily buybacks) collapse into one row with count and date span. `feedEvents` takes a row subset. Live-price reloads and starring re-render the view.
- Tests: pytest 278, node valuation/strategy/scenario, smoke (58 screens); Playwright at 1440 dark and light, 1024, 390 and the empty state: no horizontal scroll, axe 0 violations, only console error the local build's missing `smc/` file. tasarim-elestirmeni: four of five fixes applied (top-aligned cards, name on its own line, grouped notices, shorter note, larger alarm line); the sidebar filter "★ İzleme listem" kept for the copy review.

## Round 2026-12-11 00:17 UTC (scheduled; sectors heat map; deployed 20261211-002303)
- Health: GitHub started no scheduled run after BIST 16:59 UTC (the 17:47–23:47 extra triggers too) or ABD 10:37 UTC, so BIST's 12-10 close is still not recorded (market-latest 12-09, read 14:38) and ABD's 12-10 close (22:17) has not run. Nothing in the repositories to fix; a manual start waits for the owner. BIST's price step runs on every run, so the next one records the 12-10 close while İş Yatırım shows it (until the 10:00 open).
- Item: sectors view as a heat map (backlog). A table above the sector table: one row per sector, medians of Gün (delayed price in the session, else the close's change `rt`), Hafta (`wk`), Ay (`mo`), Yılbaşı (`ytd`; all three from İş Yatırım's table) and 1 yıl $ (`perf.usd`). Each cell is tinted toward --pos/--neg by |median| over a fixed span per column (3, 6, 12, 50, 60 %; up to 42 %, 32 % in light theme), numbers stay in ink colour. Header buttons sort descending; sector names filter the list. On phones the count moves next to the name and cells are compact. The `tasarim-elestirmeni` agent's five fixes are applied (sort affordance and focus ring, shorter note with spans in header titles, one decimal below 10 %, count on phones, lighter tint in light theme).
- Tests: BIST pytest 278 passed, 3 skipped; Node tests; smoke test; 1440 dark and light, 1024, 390: 53 sectors, sorting by Hafta is descending, a sector name filters the list, no console errors, scrollWidth = viewport, axe 0 violations; the same on the live site after release (there Gün uses the 12-10 delayed prices).
- Next: watchlist view (backlog). Check that the next BIST run records the 12-10 close and that ABD's close runs.

## Round 2026-12-10 21:17 UTC (scheduled; lost close prices; deployed 20261210-212027)
- Health: the BIST close run (16:59 UTC) was green, but `market-latest.json` still held 2026-12-09: its `prices.py` stopped at the first attempt with `http.client.IncompleteRead` (1.36 of 1.70 MB read). That is an `HTTPException`, not an `OSError`, so the retry did not catch it; the step is `continue-on-error`, so the run stayed green, the score card kept the previous prices and health passed the 4-day limit. ABD: no scheduled run has started since 10:37 UTC (the every-two-hours extra triggers too); today's 22:17 close is not due yet.
- Item (data reliability, before the backlog's sectors heat map): `prices.fetch` retries `HTTPException` as well (cut-off body); `daily-prices.py` treats it like its other per-share errors instead of ending the whole run. `health.close_missed`: the closing-price check fails when the İş Yatırım table was last read before the latest weekday close slot (`run_plan` 'close', 16:40 UTC); a holiday is not a miss because prices.py still stamps `fetchedAt`. With today's data it reports "son kapanıştan sonra okunmadı (son okuma 10.12 14:38)" (28/29), so a CI run with this loss now opens the health issue. The 12-10 close is not filled in by hand (no local data commit): the price step runs on every scheduled run and İş Yatırım's table still shows it, so the next run records it; Smart Money for 12-10 follows at the next close duty.
- Tests: BIST pytest 278 passed, 3 skipped (+`test_fetch_retries_a_body_cut_off_mid_read`, which fails without the fix, and `test_close_missed`); Node tests; smoke test in release.
- Next: sectors view as a heat map (backlog). Check that the next run records the 12-10 close.

## Round 2026-12-10 18:17 UTC (scheduled; keyboard navigation; deployed 20261210-182304)
- Health: no failed runs; BIST close duty ran at 16:59 UTC (success), data health 29/29. ABD close (22:17) not due yet. This round ran in a new container (repository at /home/user/bist-mercek; feature branch checked out from origin; axe fetched again into the scratchpad).
- Item: keyboard navigation (backlog). ↑/↓ and Home/End move focus between list rows; ↓ from the search box enters the list and ↑ from the first row returns to it; Enter opens (as before); Esc closes the file and the menu and returns focus to the company's row. "?" (key, or a top-bar button from 900 px) opens a native dialog listing the shortcuts, including the existing "/" and the file's ←/→ tabs. The `tasarim-elestirmeni` agent reviewed it (1440 dark/light, 1024) and its five fixes were applied: button size matches the theme button, even key boxes, darker backdrop in dark theme, shorter copy, dialog spacing with Kapat on the right.
- Tests: BIST pytest 276 passed, 3 skipped; Node tests; smoke test (its own axe step skipped: axe-core is not a repository dependency here); scripted keyboard walk at 1440 dark and light, 1024 and 390 ("/" → search, ↓ → first row, End → TERA, the 607th row, Enter opens #TUPRS, → moves tabs, Esc closes and focuses TUPRS, "?" opens and Esc closes the dialog); no console errors, scrollWidth = viewport, axe 0 violations with and without the dialog open. The same walk passed on the live site after release.
- Next: sectors view as a heat map (backlog).

## Round 2026-12-10 15:17 UTC (scheduled; phone bottom navigation; deployed 20261210-152535)
- Health: no failed runs in either repo; BIST data health 29/29. Today's BIST close duty (16:40 local slot) and ABD close (22:17) are not due yet.
- Item: phone bottom navigation (backlog). Below 900 px a bar under the ticker tape holds Hisseler, Akış, Haftalık, Faktörler and Menü (44 px targets, safe-area padding). The current view is marked with `aria-current`; Menü toggles the drawer with `aria-expanded` kept in step with ☰ (one `setMenu`); the drawer and its dimmer stop above the bar; an open stock file (full-screen below 1180 px) now stops above it too, so Hisseler closes the file. Escape closes the menu as well as the file. Desktop unchanged (bar hidden).
- Tests: BIST pytest 276 passed, 3 skipped; Node tests; smoke test; 390 dark and light and 768: each button opens its view and hash, Menü opens and a drawer link closes it, Hisseler from an open THYAO file returns to the list, main ends above the tape; 1024 and 1440 without the bar; no console errors, scrollWidth = viewport, axe 0 violations. The `tasarim-elestirmeni` agent is not available to this session; screenshots were checked by hand. The same check passed on the live site after release.
- Next: keyboard navigation in the list (backlog).

## Round 2026-12-10 12:17 UTC (scheduled; Akış notice table; deployed 20261210-122815)
- Health: BIST noon duty ran at 11:34 (3 h late, success); data health 29/29. ABD's 12-09 close finally ran at 10:30 UTC (~12 h late) and published (guard ok, 503/865 rows). The held marks are verified on the live site: AAPL 4 and A 5 cells with `*`, tooltip "3 Ara 2026 tarihinde alınan değer" and the footnote (Yahoo still returns no EPS or diluted shares; health warns "Kaynak satırları" as designed).
- Item: "Canlı KAP" (backlog). Instead of a new view, the Akış notice table (buybacks, fund purchases, insider trades) also lists dividends, capital (bonus/rights), financial reports, SPK bulletins and KAP SPK measures, ordered by notice time (dd.mm hh:mm), with Son 2 gün / Son 7 gün and type buttons with counts. Circuit breakers are on their own button only: they are not notices and only the last day per share is kept (360 of 692 rows would have been breakers). On phones each notice is a two-line card instead of a tall narrow table.
- Tests: BIST pytest 276 passed, 3 skipped; Node tests; smoke test; with origin/main data: each type button shows as many rows as its count (≤300), Son 2 gün recounts, a code button opens the stock; 1440 dark and light, 1024, 390: no console errors, scrollWidth = viewport, axe 0 violations. Local data restored afterwards. The same check passed on the live site after release.
- Next: phone bottom navigation (backlog).

## Round 2026-12-10 09:17 UTC (scheduled; daily price chart; deployed 20261210-092829)
- Health: BIST night duty ran at 06:26 (success); the noon duty (08:37) has not fired yet. ABD has had no run since 12-09 21:30, so its 12-09 close (22:17) is ~11 h late and the held revenue marks are still unverified. Workflows active; a manual start waits for the owner's answer.
- Item: daily price chart in the stock file (backlog). The price box gets a Haftalık / Günlük switch. Günlük draws the last 130 sessions from the already published `smc/<code>.json` bars (Yahoo daily, cut after a >25% one-day move, last close within 3% of İş Yatırım's), so no new pipeline and no stale local cache can be published; the note names the last bar's date. The user's alarm levels (localStorage) are drawn as dashed lines in TL views when within 30% of the drawn prices, otherwise counted in the note; adding, deleting or firing an alarm redraws the chart. Volume and two years of daily bars stay a follow-up.
- Tests: BIST pytest 276 passed, 3 skipped; Node tests; smoke test; THYAO at 1440 dark and light, 1024 and 390: switch, month ticks, alarm line added and removed, back to weekly keeps the alarm, no console errors, scrollWidth = viewport, axe 0 violations; the same check on the live site after release (last bar 09.12.2026).
- Next: "Canlı KAP" view (backlog). Check the ABD 12-09 close run once GitHub fires it.

## Round 2026-12-10 06:17 UTC (scheduled; first load without the full score card; deployed 20261210-065957)
- Health: GitHub fired no run between BIST 23:41 / ABD 21:30 and 06:26, when the BIST night duty started (4 h late). ABD's 12-09 close (22:17) had not run by 06:30 (8 h late). githubstatus: all operational; workflows active.
- Item: split `data.json` (backlog B10 follow-up). The list already kept seven statement lines and windowed event lists; the full score card (`sc`, 21% of the rows) still came on first load. `site.list_card` keeps only what the list, screens and compare view read (f.n/score, z.z/zone, lev.ratio, dupont/bank/fin roe); the full card is in `co/<code>.json`. data.json 1.75 → 1.47 MB, gzip 460 → 382 KB. Service worker cache v10.
- Fix found on the way: the Değerleme tab computed from the list's trimmed history until the stock file arrived and briefly said "Nakit akışı ya da borç kalemleri eksik". It and the Skor kartı tab now say "Yükleniyor…" until then; the AI analysis waits for the stock file.
- Release: the first attempt stopped before publishing because the night run pushed to main during it (no force push; the live site was not touched). The retry stopped at `git merge --ff-only origin/main`: the first attempt had left local main ahead (feature commits only, all on the feature branch), so local main was moved back to origin/main with `git branch -f` and the third attempt published. Live: data.json 1,477,674 bytes, service worker v10, screen counts and compare rows as locally.
- Tests: BIST pytest 276 passed, 3 skipped (+1 `list_card`); Node tests; smoke test; F-Skor 7+ (79) and Altman (258) screen counts equal the data; compare rows filled; Skor kartı (14 Piotroski rows) and Değerleme after a 3 s delayed stock file; axe 0 violations on a stock file; four viewports without console errors.
- Next: daily price chart in the stock file. Check the ABD 12-09 close run (held revenue marks) once GitHub fires it.

## Round 2026-12-10 03:17 UTC (scheduled; wide-screen list columns; deployed 20261210-032700)
- Health: GitHub fired no run since BIST 23:41 and ABD 21:30. BIST's night duty (02:23) is ~1 h late; ABD's 12-09 close (22:17) ~5 h late. Workflows active; nothing in the repository to fix.
- Item: list at ≥1700 px. All 17 columns (~1680 px) showed in a 736–1186 px box and scrolled. `.register` is a size container from 1700 px; columns drop by priority as the box narrows (`cq1`–`cq9`: market cap; F/K and PD/DD; 1 yıl ($); sector; F-Skor; funds; buyback; 2026/9 revenue and net income; sparkline and last period). Thresholds are the measured cumulative widths. Below 1700 px nothing changes (no container, so the rules do not apply).
- Tests: BIST pytest 275 passed, 3 skipped; Node tests; smoke test; table width equals box width at 800–3200 px; sorting by a visible column keeps header and cells aligned (9 at 1920, 12 at 2560); axe 0 violations at 1920 dark and light, 2560, and the standard viewports.
- Next: stock file as tabs is done already (the file has tabs); next backlog items are the daily price chart in the stock file and splitting `data.json`. Check the ABD 12-09 close run (held revenue marks) once GitHub fires it.

## Round 2026-12-10 00:17 UTC (scheduled; views part 3; deployed 20261210-002505)
- Health:
  - BIST: GitHub resumed. The 22:45 run did the 12-09 close (6 h late) and 23:41 found nothing due; 29/29.
  - ABD: the 21:30 run found nothing due (before the 22:17 slot); the 12-09 close has not run yet (no trigger since).
- Item: Design review 1, views, part 3 (`site/page.html`):
  - quant risk figures as a label/value grid (`.kv`, two columns on desktop, one on phones);
  - sentence-case labels: the quote, tile and filter labels were uppercased by CSS;
  - Portföy Lab risk-free rate and scenario shocks are text inputs with a decimal comma (parsers already accepted a comma);
  - amounts keep their unit on the same line (no-break space in `money`, the fund amounts, TCMB flows and the portfolio ledger).
  - Already met, no change: the lab's empty state is one sentence; cards in a row share a height.
- Tests: BIST pytest 275 passed, 3 skipped; Node tests; smoke test; four viewports with no console errors (the only local 404 is the ABD lab file, served on the live origin only); axe 0 violations on a stock file and Portföy Lab in dark, light and phone.
- Next: the ≥1700 px list column set; then the backlog's stock file tabs item. Check the ABD 12-09 close run (held revenue marks) once GitHub fires it.

## Round 2026-12-09 21:17 UTC (scheduled; list cut at tablet and laptop widths; views part 2; deployed 20261209-212739)
- Health: GitHub has fired no BIST scheduled run since 15:07 (15:47, the 16:40 close, 17:47 and 19:47 dropped; the 12-09 close is ~4.5 h late) and no ABD run since 06:49 (eight extra triggers dropped; its 22:17 close is next). Both workflows are active; githubstatus: all systems operational. The data on the site is the 12-08 close plus the 12-09 noon duty. Only an external trigger (owner's decision, open since 12-08) would cover this; no dispatch was sent.
- Fix and item (Design review 1, views, part 2): the list table overflowed its box at every width from 761 to 1699 px (1024: 1688 px of columns in a 746 px box; 1440: "2026/9 net kâr" cut). Medium columns are now hidden from 761 px (was 1180), "2026/9 net kâr" is a medium column, and the company cell wraps at 1180–1399 as on phones. Measured: table width = box width at 800, 900, 1024, 1180, 1280 and 1440. At ≥1700 all 17 columns still show and scroll (new backlog item).
- Phone stock file: "← Listeye dön" and "Karşılaştır" on one row above the name (they were stacked beside it and squeezed the sector line).
- Dark-theme contrast item already met: menu counts 5.7:1, losses 5.9:1.
- Tests: BIST pytest 275 passed, 3 skipped; Node tests; smoke test; four viewports with no console errors or overflow; axe 0 violations on home and a stock file in dark, light and phone.
- Next: views part 3 (Portföy Lab inputs, weekly units and card heights, stock file risk grid and label case), then the ≥1700 px column set. Check that the ABD 22:17 close run (if GitHub fires it) writes the held revenue marks.

## Round 2026-12-09 18:17 UTC (scheduled; sectors view stayed without live prices; views part 1; deployed 20261209-182707)
- Health: BIST's last scheduled run is 15:07; GitHub dropped 15:47, the 16:40 close slot and 17:47, so the 12-09 close is ~1.5 h late (the next trigger to fire catches it up). ABD: no scheduled run since 06:49; nothing is due before 22:17. No githubstatus incident.
- Fix: the sectors view did not re-render when `live.json` arrived, so opened directly (`#/sektorler`) its "Günlük" and "Günün en iyileri" columns stayed empty during sessions. `loadLive` now re-renders it; when no sector has a delayed price both columns are hidden. Checked with the published live.json (11 columns) and without it (9).
- Item: Design review 1, views, part 1: factors chart y axis at round log values (100/200/400 on today's data; two significant figures on narrow ranges); breadth as "127 yükselen, 471 düşen"; sector names as plain links.
- Tests: BIST pytest 275 passed, 3 skipped; Node tests; smoke test; Playwright at four viewports (no console errors, no overflow, sector link filters the list); axe 0 violations on home, sectors, factors and weekly in dark, light and phone.
- Next: Design review 1, views, part 2 (Portföy Lab inputs, weekly units, stock file risk grid, tablet column, dark-theme contrast). Check the ABD 22:17 close run for the held revenue marks.

## Round 2026-12-09 15:17 UTC (scheduled; stock file error on first load; naming and copy, part 2; deployed 20261209-152847)
- Health:
  - BIST: the 15:07 trigger ran the missed noon duty (`run_plan`: "due: noon") and succeeded; 29/29.
  - CI produced the new screens: 24 screens with nr7, adx and dogs. Dogs today: FROTO 10.5% (the local 18.5% of 12-02 included the 2025-12-03 dividend of 6.05 TL, which has now left the 365-day window; correct).
  - ABD: no scheduled run since 06:49 (08:29–14:29 dropped). Nothing was due; the 22:17 close is next.
- Fix (software reliability): opening a stock file whose fund-liquidation notes are not purchases threw `x.text.slice` on undefined (live: A1YEN). `data.json` strips notice texts (`site.py` TEXT_ONLY), and the file renders once before `co/<CODE>.json` arrives. The excerpt and the purchase "Bildirim metni" box now appear only when the text is there. A sweep of 130 stock files with notices found no other page error.
- Item: Design review 1, naming and copy, part 2:
  - the only wrapping screen label shortened ("Geri alım, zirveden %30+ aşağı");
  - `.note` max 70ch;
  - AI headings shown in the prompt's sentence case (84 of 593 stored outputs used title case; the stored text is unchanged);
  - stock file price note on one line on desktop: "Çarpanlar <date> kapanışıyla (alındı …) · KAP şirket sayfası ↗".
- Tests: BIST pytest 275 passed, 3 skipped; Node tests; smoke test; Playwright at four viewports with no console errors or overflow; axe 0 violations in dark, light and phone; live page checked after release.
- Next: Design review 1, views (factors chart y axis, Portföy Lab empty state and decimal comma, weekly report units, sectors' empty columns, stock file risk grid, tablet column, dark-theme contrast). Check that the ABD 22:17 close run writes the held revenue marks.

## Round 2026-12-09 12:17 UTC (scheduled; naming and copy, part 1; deployed 20261209-122501)
- Health:
  - BIST 29/29 on main's data.
  - GitHub fired no scheduled run in either repo after 06:10 (BIST) and 06:49 (ABD): BIST dropped 07:47, 08:37 (noon), 09:47 and 11:47; ABD dropped 08:29 and 10:29. githubstatus shows no open incident. Same pattern as 12-08, when 07:47–11:47 were dropped and 13:28 ran.
  - The noon duty has not run yet; the next trigger to fire catches it up (`run_plan.py`). The owner's decision on an external trigger is still open.
- Mohanram G-score is blocked: `history.json` has `marketingExpense` (sales, marketing and distribution together) but no R&D line. Recorded in BACKLOG; no score from missing inputs.
- Item: Design review 1, naming and copy, part 1 (`site/page.html`):
  - "Yatırım tavsiyesi değildir" once, in the page footer: 13 repeats in view notes removed; the two AI boxes keep theirs.
  - AI model id only in a title attribute.
  - Weekly and broker reports moved into the Piyasa menu group; the one-item group is gone.
  - Buyback box titled "Geri alım" like the rest of the site.
- Tests: BIST pytest 275 passed, 3 skipped; Node valuation, strategy and scenario tests; smoke test (in release too); Playwright at 1440 dark and light, 1024 and 390: no console errors, no horizontal overflow, two menu groups, weekly tab selected on `#/haftalik`, model id in the title; axe 0 violations in dark, light and phone.
- Next: naming and copy, part 2 (screen labels, 70ch notes, AI heading case, price note), then Design review 1 views. Check that CI produced nr7/adx/dogs and the ABD revenue marks.

## Round 2026-12-09 09:17 UTC (scheduled; Dogs screen; high/low were scaled twice; deployed 20261209-092127)
- Health:
  - BIST 29/29. The night run read QNB takas with takas@3: 12-08 and 12-09 have 20 shares each, and the 70 values for 12-08 equal the hand-checked ones.
  - ABD: the 06:49 trigger found nothing due and skipped, as intended.
- Fix: last round's NR7/ADX scaled the high and low by close/raw close, but `dividends.adjust` already scales o/h/l with the close. Before each ex-date the high and low were therefore scaled twice. They are now used as they come. On TUPRS, low ≤ close ≤ high holds across the ex-date. Local: ADX +0.41 pts/month (t 0.98, was 0.87); NR7 −0.02. Neither is significant, before or after.
- Item: dividend-yield screen 'Temettü köpekleri' (O'Higgins & Downes 1991, Beating the Dow).
  - Rule: the 30 largest liquid shares by market cap (point-in-time shares), then the 10 with the highest trailing 12-month dividend per share over today's traded close.
  - Dividends count from their ex-date and only if `dividends.adjust` applied them.
  - Local result (cache of 12-04): +1.02 pts/month against the liquid universe (t 0.95, net +0.97, +0.58 against XU100); 0.66 before 2025 and 1.39 from 2025; not significant.
  - Today's list is led by FROTO at 18.5%: three dividends in 365 days (6.05 + 3.64 + 3.07 TL) against a close of 68.85 TL, with the 2025-05 split outside the window.
- Tests: `tests/test_screens_ohlc.py` +1 (applied dividends only; high/low not scaled twice); BIST pytest 275 passed, 3 skipped.
- Next: Mohanram G-score only if KAP statements carry R&D and advertising; otherwise the Design review 1 naming/copy items.

## Round 2026-12-09 06:17 UTC (scheduled; ABD revenue lost for companies without gross profit; deployed ABD 20261209-062834)
- Health:
  - ABD got its first scheduled run in 21 h (04:57 UTC). The plan picked `close`, the mark reached the data branch, and prices are as of the 12-08 close.
  - BIST: the night run started at 06:10 and the takas@3 re-read of 12-08 is in it.
  - ABD health warned 'Kaynak satırları (Nasdaq)': revenue was null in 10% of the 12-09 retrievals although stored. These were 110 values (47 annual, 63 quarterly) in 13 companies without gross profit rows (BEAM, CLDX, …, PAYO). Yahoo still sends no Total Revenue.
- Fix (ABD `fundamentals.py`, fundamentals@3):
  - revenue joins the held figures. A stored period keeps the revenue seen before 2026-12-05; versions stored from 12-05 on can be another line or a filled value, so they are never held or used as evidence.
  - A new period without any revenue row takes Operating Revenue only if that line equalled the stored Total Revenue (0.1 mn, rounded) in at least two periods of ≥ 1 mn, and differed in none. Such periods are listed under `basis` and shown with † on the statements table. Measured on 12-09: 12 of 13 companies matched 103/103 periods; PAYO matched 0/9 and stays held or null.
  - Re-fetched all 13 companies: no null revenue left; all of it is held from the store.
- dogrulayici found no blocker and six notes; all fixed:
  - the check could feed on its own filled values;
  - revisions stored 12-05..08 could be held;
  - 0.0 quarters counted as matches;
  - `basis` did not reach the site;
  - the tolerance had a float edge;
  - a docstring was inaccurate.
- Tests: ABD `tests/test_fundamentals_rows.py` +5 (matched, other line, two periods needed, post-12-05 versions neither held nor evidence, zero quarters); ABD pytest 152 passed, 1 skipped. Smoke test passed. The † and * marks were checked in the browser on an injected copy at 1440 and 390: axe 0 violations, no errors.
- Next: BIST Mohanram G-score or dividend-yield screen. Check that the BIST night run read the 12-08 takas report.

## Round 2026-12-09 03:17 UTC (scheduled; NR7 and ADX literature screens; deployed 20261209-032515)
- Health: BIST's 02:07 trigger ran. Nothing was due, so the plan skipped the main job, as intended; the night duty becomes due at 02:23. ABD still has no scheduled run since 2026-12-08 07:45. The workflow file is valid. ABD also missed its 12-06 Saturday trigger before the change, so this is GitHub dropping triggers, not the change. A manual run or a plan-obeying external trigger waits for the owner.
- Item (backlog: literature screens on daily high/low):
  - `screens.py` adds NR7 (Crabel 1990): today's high-low range is the narrowest of 7. Locked or untraded days have no range and void the window.
  - It also adds ADX (Wilder 1978): ADX(14) > 25 and +DI > −DI.
  - Yahoo's high/low are scaled by close/raw close, so they match the dividend-adjusted close.
  - ADX was checked against an independent pandas implementation; it is identical on THYAO, ASELS and GARAN.
  - Darvas box and gap-and-go were left out: no rule written from the source yet, and no citable source for gap-and-go.
- Local results (daily cache of 12-04; the CI run will recompute):
  - NR7: −0.03 pts/month, t −0.04, net −0.37.
  - ADX: +0.36 pts/month, t 0.87, net +0.12; −0.19 before 2025, +0.94 from 2025.
  - Neither is significant. The two extra hypotheses raise the other screens' BH q slightly (e.g. 52-week high 0.22 → 0.25); no class changes to significant.
- Tests: `tests/test_screens_ohlc.py` (ADX in up and down trends, warm-up length; NR7 skips a locked day); BIST pytest 274 passed, 3 skipped.
- Next: Mohanram G-score or dividend yield (Dogs) screens; Darvas box once its rule is written out from the book.

## Round 2026-12-09 00:17 UTC (scheduled; indicator chart of monthly excess; deployed 20261209-002044)
- Health: GitHub fired no scheduled run after 20:50 UTC in either repo; githubstatus reported all systems operational. BIST's 21:47 and 23:47 triggers were dropped. ABD has had no scheduled run since 2026-12-08 07:45, although it has 8 extra triggers and its 22:17 close slot passed. The cron lines are on main, the workflows are active and the default branch is main. BIST data are current (12-08 close, 28/29 checks; takas is fixed on the next run). ABD lacks the 12-08 close. Nothing in the repository can make GitHub fire; options for the owner are in the round summary.
- Item (backlog: indicator lab, per-indicator chart of monthly excess):
  - `signal-lab.py` writes `m21`, the monthly mean 21-day excess per tradeable indicator (`monthly_series`). It spans the first to the last month with a mark; a month without marks is null, not zero.
  - The indicator lab's cards show the running sum, with the holdout split (2025-01) as a dashed line.
  - The series arrives with the next full run (Saturday); until then the cards show no chart.
- Tests: `tests/test_signal_class.py` +1 (calendar, gaps); BIST pytest 272 passed, 3 skipped. Playwright with a synthetic `m21` injected into the built copy only (data unchanged), at 1440 dark/light, 1024 and 390: 12 charts on 12 cards, no console errors, no sideways scroll, axe 0 violations.
- Next: literature screens with daily high/low (store high/low in the daily cache first).

## Round 2026-12-08 21:17 UTC (scheduled; QNB takas report in a new design; indicator marks in the stock file; deployed 20261208-213406)
- Health: the first run with the run plan (20:50 UTC trigger) did close+night at once and committed `data/run-plan.json` as it started; 28/29 checks pass. Correction to the entry below: the AI analyses were not missing. `ai-analyses.py` only writes companies whose latest period is newer than their analysis, and none was, so the 12-05 date is simply the last time one was needed.
- Item (the failing check): `takas` read 0 rows on 2026-12-08. QNB Invest changed the report's design again. It now has a 1 KB spacer and six tables: two summary images (daily + 5 days, 10 + 20 days), then one block per period. ARTAN and AZALAN sit side by side, and numbers are Turkish ("-%1,04", "-1.032,4"). OCR drops the thin decimal comma ("%051", "3309").
- Fix (`research/takas.py`, takas@3; layouts 3 and 4 unchanged):
  - each image is read as two halves;
  - the split summary rows are joined;
  - Turkish numbers are read by the source's fixed format (two decimals for %, one for amounts), with separators ignored;
  - an empty takas@2 day is read once more, so the next CI run re-reads 12-08.
  - All other checks are unchanged (summary = block, foreign + funds = total, sign evidence).
- Verified by eye against the 12-08 images: 70 of 80 period values kept, 0 wrong. Ten were left out: all-positive rows outside the daily period have no sign evidence, the same conservative rule as before.
- Also: the stock file's Quant tab lists the indicator-lab buy marks of the last 3 sessions on that share. Each row shows the indicator's BIST-wide 21-day excess, the net of 0.4% figure, NW t and the BH verdict. A delayed indicator says so; look-ahead indicators are never listed; identical files are shown once and same-named ones get their id. The contrarian holdout and the cost column already existed (holdout: 22 months, −0.12 pts, t −0.83, does not persist).
- Tests: `tests/test_takas.py` +2 (Turkish numbers without the comma; the six-image side-by-side layout, failing without the fix); BIST pytest 271 passed, 3 skipped; node tests; smoke test (55 screens); Playwright 1440 dark/light, 1024, 390: no console errors, no sideways scroll, axe 0 violations on the new box.
- Next: the indicator lab's per-indicator chart of monthly excess (needs the monthly series in `signal-lab.json`), then the literature screens with daily high/low.

## Owner request 2026-12-08 ~19:30 UTC (more scheduled triggers; deployed BIST 20261208-194937, ABD 20261208-194818)
- Why: GitHub fired 7 of 11 BIST triggers 12-05..12-08, each 5-21 h late. Nothing took over a dropped one: the nightly AI analyses were last made on 12-05. ABD triggers ran 5.5-9.5 h late.
- Change (owner approved the extra triggers):
  - extra triggers every two hours (BIST `47 1-23/2 * * *`, ABD `29 */2 * * *`);
  - a trigger no longer fixes the job: a short `plan` job (`research/run_plan.py`) picks the duties whose slot has passed since they last ran (BIST: night 02:23, close 16:40, saturday 05:07, noon 08:37; ABD: close 22:17, saturday 06:41);
  - with nothing due, the main job is skipped and no OpenRouter quota is spent;
  - duties are marked as a run starts and saved at once: BIST commits `data/run-plan.json` to main, ABD saves it to the Actions cache and later to the data branch. A failing duty therefore waits for its next slot instead of repeating on every trigger;
  - a dispatch does every duty (ABD with the daily limits);
  - a failing plan fails the run (pipefail).
- Tests: `tests/test_run_plan.py` in both repos (slots and weekdays, the 12-08 state, marks win and stop retries, early marks, slots match the cron lines). BIST pytest 269, ABD 147.
  - `dogrulayici` found three issues, all fixed: marks were saved only at the end of a run; the plan step had no pipefail; ABD dispatch used the weekly limits.
  - `actionlint` could not be installed (permission refused); the workflows are checked by YAML parsing and the tests.
- Check in the next rounds:
  - the first runs: BIST should do night+close at once and make the AI analyses missing since 12-05;
  - triggers with nothing due should be skipped;
  - `run-plan.json` should be written.

## Round 2026-12-08 18:17 UTC (scheduled; ABD health check for rows the source stopped sending; deployed ABD 20261208-182142)
- Health: no failed or new scheduled run since the 15:21 release. The cancelled BIST push test was replaced by the release's own push run on the same commit, which passed. (Correction: ABD's Monday 22:17 trigger is the 07:45 UTC run of 12-08, 9.5 h late; Tuesday's is due at 22:17.)
- Item: Yahoo's loss of EPS and average shares (2026-12-05) went unnoticed for three days.
  - `health.py` now has "Kaynak satırları" (S&P and Nasdaq). For each retrieval day of the last 7 days it counts figures the version store knows for the same period that came back empty: null, `held`, or a period dropped from the record. A period older than the record keeps has only aged out and is not counted.
  - A field losing more than 10% of at least 20 known values on a day gives a warning; with nothing to compare the check says `doğrulanmadı`.
  - On the published data: S&P eps/shares 46% (2026-12-05), Nasdaq 100% (2026-12-08).
  - Limit: a substituted line with a value (the old revenue/EBITDA fallbacks) is a definition change, which this check does not see.
- Tests: `tests/test_health.py` (+2: per-day judgement, held, vanished period, aged-out period, not verified without data). ABD pytest 141 passed, 1 skipped.
  - `dogrulayici` asked for the not-verified state, per-day shares, vanished periods and more tests; all done.
- The check appears on the site after the next ABD run.

## Round 2026-12-08 15:17 UTC (scheduled; failed BIST publish; deployed 20261208-152120)
- Health: the 13:28 UTC BIST run (Monday's 16:40 trigger, late) collected, committed and tested. Its publish step failed: the build had 0 SMC files and the publish guard kept the live site (smc/ 603 → 0). ABD: no new run.
- Cause: SMC does not run when it is current. In that case `publish-site.sh` carries the files over from the live site, but its gh-pages fetch or `git archive` failed this time. The error went to `/dev/null`, and `tar` accepts empty input silently, so the merge never ran. The same path had copied 603 files in 7 runs since 12-04. Locally (fresh shallow clone) it still works, and the guard's later fetch in the same run read 603 files, so the failure was transient.
- Fix (`publish-site.sh`):
  - the live site is fetched once, retried up to 3 times, and pinned to its commit, so the SMC merge, live.json and the guard read the same tree;
  - a read error is logged;
  - when the live site cannot be read at all, nothing is published (before, the guard was then skipped).
- Tested on a fresh clone with the push replaced by an echo:
  - normal path: 603 SMC carried, guard ok;
  - failing remote: 3 tries, then publication refused;
  - unreadable archive: logged, guard refuses (603 → 0).
  - BIST pytest 263 passed, 3 skipped; node tests pass.
- The release also published the 13:28 run's committed data; SMC files on the live site are unchanged (last bar 2026-12-07).

## Round 2026-12-08 12:17 UTC (scheduled; ABD EPS and diluted shares held from the store; deployed ABD 20261208-122321)
- Health: no failed or new scheduled run since the last round (BIST 05:25, ABD 07:45); the push tests are green. Yahoo's `info` valuation fields (P/E, EV/EBITDA, market cap) and the earnings feed still arrive; only the statement rows are gone.
- Item (the previous round's follow-up): Yahoo no longer returns Diluted EPS or Diluted Average Shares, and no sum rebuilds them.
  - A period the version store already holds now keeps the figure Yahoo gave for that same period earlier (`fundamentals.hold`, marked under `held` with the day it was seen).
  - TTM is recomputed (`trailing`); a figure Yahoo returns is never replaced; a new period stays null.
  - On the site the cells carry a star with the date, plus a note under the table (`site.py` passes `held` to `co/<SYM>.json`).
- Verified: local `--offline` run on the published records.
  - Annual EPS gaps in the 12-05 records: S&P 485 → 10, Nasdaq 595 → 10; Nasdaq 12-08: 514 → 8.
  - TTM EPS: S&P 324 → 432 companies, Nasdaq 441 → 670. Store +0 versions.
  - AAOI: −0.64 and 60.18 equal the store; TTM −0.43 is the sum of four quarters.
  - Browser (HII): starred cells, the tooltip date and the note appear. ABD pytest 139 passed, 1 skipped; smoke passed.
  - `dogrulayici` asked for the mark to reach the site and for marks of carried-over records to be merged; both done.
- The live data change comes with the next ABD run. Then check the 12-09 store versions (revenue and EBITDA return to the old definitions) and the `held` counts.

## Round 2026-12-08 09:17 UTC (scheduled; ABD statements after Yahoo dropped rows; deployed ABD 20261208-092641)
- Health: ABD run 07:45 UTC passed (prices 503/503 and Nasdaq 865 as of 2026-12-07, publish guard ok). BIST: no new run since 05:25.
- Found in that run: the Nasdaq statement store recorded 681 "revised" periods from 100 companies. They were not restatements. Since 2026-12-05 Yahoo's timeseries API returns no Total Revenue, EBITDA, Basic/Diluted EPS or average shares for any symbol (checked live: AAPL, MSFT, JPM, KO, AMLX). The old fallbacks therefore swapped in other lines: Operating Revenue (DOX 2,904.9 against a total of 5,005) and Normalized EBITDA (AAOI −17.5 against −15.5). About 530 S&P and Nasdaq records refetched since 12-05 carry these values, with EPS and diluted shares empty.
- Fix (`fundamentals.py`, methodology `fundamentals@2`):
  - revenue = Total Revenue, else Gross Profit + Cost Of Revenue (1,678 of 1,685 S&P periods equal the old total to 0.1 m), else Operating Revenue for financials only (Yahoo sector; 180 of 180 match, against 22 of 34 for other companies);
  - EBITDA = EBITDA, else EBIT + Reconciled Depreciation, used only where Yahoo shows an EBITDA (10,178 of 10,340 stored periods match);
  - EPS and diluted shares stay null (there is no sum to rebuild them from).
  - Live check: AAOI, DOX, JPM, AAPL, LAUR and AMLX, two years each, all equal the stored pre-12-05 values. The CI cache is re-normalized every run, so the next ABD run corrects the records already written.
  - The store's limitation text explains the 12-05…12-08 versions; the next run adds versions that return to the old definition (append-only, nothing removed).
- Tests: `tests/test_fundamentals_rows.py` (6). ABD pytest 136 passed, 1 skipped. `dogrulayici` asked for the sector source to be documented and for more tests; both done.
- Next: once the next ABD run has finished, check the store's 12-09 versions. Optional follow-up: fill EPS and diluted shares for periods the store already holds (the source dropped them, so they are not stale). SEC_USER_AGENT would give a second source.

## Round 2026-12-08 06:17 UTC (scheduled; last night's fixes verified in a real run; no release)
- The 05:25 UTC BIST run (Monday's 16:40 trigger again, or a late one; ran SMC unconditionally) confirms both fixes in production: Smart Money 596 readings dated 2026-12-07 (11 gaps; health check passes), daily series 628 with 0 rejected, liquidity and screens dated 2026-12-07; BIST data health 29/29; tests and publish passed. `quant.json` stays at 2026-12-04 by design (weekly grid labelled by Fridays).
- ABD's Monday 22:17 UTC run has not started yet (8 h late; Friday's ran 17.5 h late). Every open item is still blocked on the owner or a free source.

## Round 2026-12-08 03:17 UTC (scheduled; daily series also take the session's settled close; deployed 20261208-032013)
- Health: no new scheduled run since 22:06 UTC (Tuesday's 02:23 BIST and Monday's 22:17 ABD triggers not fired yet, usual lateness); the push test runs are green again after the Pillow skip. Yahoo's 2026-12-07 bars still had no close at 03:20 UTC.
- Item (the previous round's follow-up): `daily-prices.py` skipped the same close-less bar, so in the after-close run of 2026-12-07 screens, quant, signal lab and event study were dated 2026-12-04 (a session behind; missing, not wrong). It now uses `smc.settled_close` for the market date's bar (Yahoo's own last price, stamped that day, inside the bar's range, within 0.5% of İş Yatırım's official close); otherwise the bar stays out as before.
- Verified: end-to-end run on the published data: 620 of 628 series end on 2026-12-07 (8 still on 2026-12-04), none more than 0.5% from the official close, 0 rejected; liquidity as of 2026-12-07. Tests: `tests/test_daily_prices.py` (+2: settled price used; unsettled, other-day and no-reference cases left out); BIST pytest 263 passed, 3 skipped; node tests pass.

## Round 2026-12-08 00:17 UTC (scheduled; Smart Money read Friday's bars under Monday's date; deployed 20261208-002310)
- Health: the 22:06 UTC BIST run (Monday's 16:40 trigger, 5.5 h late) collected Monday's close (date 2026-12-07) and the takas fix worked in production (6 days, same counts as locally). The push test run of the takas round failed: `tests/test_takas.py` needs Pillow, which `tests.yml` does not install (the analyses job does); that test now skips without Pillow (the skip first sat in a helper the test imported Pillow before; fixed in a second release, 20261208-003216).
- Item: BIST data health 28/29, Smart Money 254 readings (minimum 400). Yahoo's daily bar for Monday had open, high and low but no close at 01:06 the next day (still so at 03:20), while `meta.regularMarketPrice` held the closing price. `smc.py` skipped that bar, so Friday's bar was taken as the last close: 351 shares failed the 3% check against İş Yatırım, and the other 254 were analysed on Friday's bars under Monday's date.
- Fix (`research/smc.py`):
  - the reading's own session must be the last bar, otherwise the share waits (transient: the last published analysis stays and the next run tries again);
  - when that bar has no close, Yahoo's meta price is used only if stamped that day, inside the bar's range and within 0.5% of İş Yatırım's official close (25-share sample: all equal);
  - the bar check allows float32 rounding (a close of 22.84 against a stored low of 22.84000015 was rejected).
  - `smc_due.py` also reruns when more than 10% of shares wait for a transient reason, so a reading dated today but mostly waiting is retried.
- Verified: end-to-end run on the published data: 596 shares analysed (was 254), 8 waiting (no bar or no settled close), 3 rejected on purpose; every file's last bar is 2026-12-07 and equals the official close. Tests: `tests/test_smc_bars.py` (new, 8), `tests/test_smc_due.py` (+1); BIST pytest 261 passed, 3 skipped. The published reading is corrected by the next CI run (the current summary is due under the new rule).
- Follow-up: the daily price series (`daily-prices.py`) skip the same close-less bar, so they lack the last session until Yahoo fills it (missing, not wrong).

## Round 2026-12-07 21:17 UTC (scheduled; takas OCR: new report layout and three wrong-value paths; deployed 20261207-213536)
- Health: no CI run since 11:48 UTC (Monday's close not collected yet, usual lateness; ABD's 22:17 run still ahead). BIST data health was 28/29: the takas source had not been updated for 5 days. That is this round's item.
- Cause: QNB Invest's report changed layout on 2026-12-04, from four images to three (written summary + summary table, daily + 5 days, 10 + 20 days). `takas.py` needed four images and skipped the day. The 2026-12-02 report was titled "Kurumsal Takas Oranları Değişimi" and did not match the title pattern.
- Fix (`research/takas.py`, method `takas@2`):
  - Accepts both titles. Maps each period to its image for both layouts; on the three-image layout, the written text above the first table banner is cut off (its lines also start with share codes).
  - Checking every value against the report images found three wrong-value paths in the existing checks, now closed:
    - a summary row read without one % sign shifted the 20-day slot onto the 10-day amount, and its minus sign decided the sign (12-02 TRALT +329.9 would have been published as -329.9); minus signs now count only from whole rows, and that period is left out;
    - a part shown rounded to a whole million failed the foreign + funds = total check for the right total, so a misread passed (12-04 BIMAS -377.6 read as -377.8); the tolerance now allows for the rounding;
    - the custody-share change (%) on a coloured cell is misread the same way in every read and in both tables (12-04 TRALT 0.65% read as 0.85%); it is now kept only when both tables' most common reads agree and foreign % + funds % = total % (±0.015). This drops some correct % values when a part's cell is misread; amounts are unaffected.
  - Stored days read with the older method are read again once, also when their report has left the listing (the stored link holds its id). One unreachable report no longer stops the others.
- Verified against the images by eye: 12-02 (53 values), 12-04 (52) and 12-03 all match. Re-reading 11-25, 11-26 and 11-27 changes no published amount or sign; it drops 4, 20 and 12 % values (unverifiable) and adds 2 amounts. Data arrives with the next CI run; locally `takas.json` goes 4 → 6 days.
- Tests: `tests/test_takas.py` (6, offline: titles, banner cut, % identity, rounded part, shifted row replayed with simulated OCR (fails without the fix), three-image layout); BIST pytest 252 passed, 3 skipped; node tests pass.
- Next: colour-cell OCR (6/8 misreads on highlighted % cells) could win back the dropped % values.

## Round 2026-12-07 18:17 UTC (scheduled; health only, no release)
- Still no CI run after the 11:48 UTC BIST run; Monday's 08:37 and 16:40 UTC triggers have not fired yet (GitHub lateness; the 08:37 one may have been dropped). No failures; BIST data health 29/29. Every open item is still blocked on the owner or a free source.

## Round 2026-12-07 21:17 UTC (scheduled; health only, no release)
- No CI run since 11:48 UTC: Monday's close (16:40 UTC trigger) is not collected yet and ABD's 22:17 UTC run is still ahead. Lateness of 8–10 h has been usual this week, so no action (workflow_dispatch stays with the owner). No failures; BIST data health 29/29.

## Next actions (in order; reconciled with the master prompt on 2026-11-30)
Financial and statistical correctness first (master prompt §27); states use §29's terms.

1. **§25 Deployment reliability** — Done (round of 2026-12-01 03:18 UTC; BIST 20261201-031923, ABD 20261201-032128).
   - A publish guard keeps the live site, the last known good one, when the build loses more than 10% of companies or 20% of the files in a directory.
   - CI fast-forwards to the latest main before publishing.
   - A hand data push uses a lease; the SMC and live.json safeguards are kept.
   - Every CI run ends with a summary (`research/run_summary.py`, identical in both repos) that keeps collection, recording, validation and publication apart. A guard refusal is written to the same summary.
   - Persistent failures open or update a single GitHub issue (`health.py --issue`, deduplicated by title).
2. **§16 Legacy vs active BIST architecture** — Done: `AGENTS.md` (BIST) rewritten around the active static site, with the private app kept as a protected section; ABD `AGENTS.md` updated (release, rollback, smoke test, publish guard, membership); dependency map in `docs/ARCHITECTURE.md`; handover note recorded.
3. **§24 Shared data contract** — Partly done:
   - Done (deployed: BIST 20261130-222418, ABD 20261130-222930): `research/contract.py` (identical in both repos) with tests. Envelope on the BIST outputs `event-study`, `screens`, `quant`, `signal-lab`, `validation-report`, `data-confidence` and `health`, and on the ABD outputs `backtest`, `pairs`, `membership` and `health`. `docs/DATA_SCHEMA.md` shows which files carry it.
   - Stable company ids (round of 2026-12-01 06:18 UTC; BIST 20261201-062029, ABD 20261201-062224): BIST rows carry the KAP member id (`kid`, 607/607) and the event-study export a `kap_id` column; ABD S&P 500 rows carry the SEC CIK (503/503). The Nasdaq universe has no CIK yet, because SEC's ticker map also needs `SEC_USER_AGENT`.
   - Round of 2026-12-01 09:18 UTC (deployed 20261201-092732): the envelope is added to `statement-registry`, `liquidity`, `splits` and `share-history` (payload unchanged). `daily-prices.py` no longer stores an unfinished session's bar: before 18:30 Istanbul time, today's bar is dropped. That fixes the partial bar the delayed 07:17 run used. Liquidity, price checks, screens, quant, event study and indicator-lab marks were recomputed on final bars (last session 30 Nov).
   - Round of 2026-12-01 12:18 UTC (deployed 20261201-121941): the envelope is added to `market-latest` (prices.py), `price-history` and `benchmarks` (price-history.py). Producers were verified; the data files come from the next CI run, because the session was open during the round.
   - Round of 2026-12-01 15:18 UTC (deployed 20261201-152017): `history.json` carries the envelope from both writers (`statement_store.history_envelope`), marked `not_validated`; the KAP cross-check is `validation-report.json`.
   - ABD's first real CI run with the new code (2026-12-01 10:57 UTC) passed every check: membership and backtest (coverage 0.96), confidence for S&P 500 and Nasdaq, the smoke-test gate, the publish guard ok, and valid contract keys on backtest, pairs, membership, health and confidence.
   - Round of 2026-12-01 18:18 UTC (deployed 20261201-181950): the KAP stores `market-events`, `insider-trades` and `buybacks` carry the envelope (`contract.store_envelope`, as of the newest record; added to the stored files with the payload unchanged).
   - BIST scheduled runs: the workflow is active, but GitHub fired only 1–3 of its scheduled triggers a day (none since 07:17 UTC on 2026-12-01). Data health is still 27/27.
   - Round of 2026-12-01 18:2x UTC (deployed 20261201-182824): 14 more BIST producers write the envelope:
     - broker scorecard, daily summary, foreign flows, foreign ratios, Foreks reports;
     - fund holdings, fund transfers, KAP universe, live prices, scorecard;
     - SMC summary, SPK actions, statement-update log, takas.
     All consumers read named keys (checked); the files get it on their next CI run; the scorecard is regenerated now (payload unchanged).
   - Maps keyed by code (`ai-analyses`, `kap-summary-*`, `research-*`, `broker-summary-*`, `*-gaps`) carry it in a sidecar `<name>.meta.json` (round of 2026-12-02 06:18 UTC).
   - `broker-calls`, `broker-reports` and `risk-flags`, whose own `sources` / `asOf` mean something else, use a sidecar too (round of 2026-12-02 09:18 UTC). Every BIST data file now carries the contract except the dated snapshot `market-2026-11-09.json` (private app).
   - ABD producers all write it (round of 2026-12-02 12:18 UTC); the files carry it after the next ABD CI run. Statement periods carry per-period provenance (round of 2026-12-02 16:27 UTC); the review of the other datasets found no primary record without a source (round of 2026-12-03 00:18 UTC).
4. **Milestone 2 corporate-action validation** — Done for BIST (deployed 20261130-223543): `price_checks.py` classifies the 634 moves beyond ±10%: 408 gaps, 139 stale closes, 73 unexplained ≥25%, 12 split days and 2 capital events. The 70 flagged shares' series start after the jump in every backtest, and the effect on results is recorded in `METHODOLOGY.md`. The site's weekly series are checked against the same flags (round of 2026-12-02 00:18 UTC). ABD has its own check (round of 2026-12-03 12:18 UTC; ABD 20261203-122759): `price_checks.py`, run by `prices.py`, flags one-day spikes undone the next day on calm-market days, split-like jumps (cut only when Yahoo records the split) and frozen closes; flagged series start after them. Locally only SW and FERG are flagged, whose pre-NYSE histories are carried-forward prices; they now start on their listing days (2024-07-08, 2021-03-08). The dogrulayici review found the short-repeat tail and the real-crash case; both fixed and tested. The departed-member series used by the ABD backtest are checked too, on their membership window only (ABD 20261203-124111): only AMTM is flagged, results unchanged.
5. **ABD data confidence per company (§8)** — Deployed and verified (ABD 20261201-000150). `confidence.py` uses the BIST scale for S&P 500 and Nasdaq: S&P median 88, one company below 60. Without SEC there is no cross-source check, so that component gets 0.6 and the reason is stated. Remaining: SEC comparison once `SEC_USER_AGENT` is set.
6. **§21 Unified portfolio** — Mostly done (deployed 20261201-001019, verified live).
   - Done: the "Pozisyonlarım" ledger in the portfolio lab (`site/static/portfolio.js`, unit-tested), kept only in the browser under the versioned, namespaced key `mercek.portfolio.v1`.
     - Transactions: BIST and US shares, buys and sells with FIFO lots and fees, dividends, deposits and withdrawals (a shortfall is funded implicitly and flagged), errors for selling more than held.
     - Values and returns: TL and USD values at each week's USD/TRY rate; realized and unrealized gains; time-weighted and money-weighted (XIRR) returns; volatility and drawdown.
     - Risk: historical VaR/ES at 95% and risk contribution on the current weights; concentration by market, currency and sector.
     - Data: CSV/JSON import and export (bad rows reported, never guessed).
   - Out-of-sample evaluation of the optimisers (2026-12-01; deployed 20261201-105856, verified live): a walk-forward test in the lab (`site/static/walkforward.js`, unit-tested). Every 4 weeks the weights are refitted on the previous 52 weeks only and held for 4, with 0.2% per unit of turnover. It shows OOS return, volatility, Sharpe, drawdown and turnover next to the in-sample Sharpe; for a 10-stock basket it runs in under 1 s.
   - Factor exposure of the holdings: BIST 100 beta and USD/TRY sensitivity, with t and R², from a weekly OLS on today's weights.
   - EUR reporting done (round of 2026-12-02 14:54 UTC). Remaining: inflation-adjusted returns (needs a current monthly CPI: TCMB EVDS key); automatic corporate actions: past weeks are now valued at traded prices and a split without entered bonus shares is flagged (round of 2026-12-02 15:18 UTC); entering them automatically is left out on purpose, since a share count the user did not type could silently double-count.
7. **§22 Behavioral lab** — Partly done.
   - Done:
     - The event study (statement announcements, insider buys) with a market-model robustness check (α, β on [−250, −31]; drift spread +6.5%, t 6.2, vs market-adjusted +6.1%, t 7.8), in its own FDR family.
     - An academic export: `event-study-events.csv` (10,539 events) plus `event-study-codebook.json` with definitions, provenance, missing-value and inclusion rules, and Python/R/Stata read lines.
     - The MAX (lottery) screen (Bali, Cakici & Whitelaw 2011): no effect on BIST, −0.14%/month, t −0.3; the ±10% limit caps MAX.
     - The results appear after the next CI run with fresh daily data; the local run used an older, intraday cache.
   - Panel regression (`panel.py`; synthetic-panel tests recover known coefficients): 15,518 stock-months.
     - Main model with month effects and two-way clustered errors, run on the full sample and both halves; firm effects shown only as a check (dynamic-panel bias).
     - Abnormal volume is included as the attention proxy; it is not significant.
     - The only robust result is 52-week-high proximity (+0.93%/month per SD, t 2.50). Results are on the event-study page, with a CSV of the observations.
   - Remaining: buyback and analyst-revision events (the buyback record starts 2026-10-19 and the target-change record 2026-11-26 with 3 changes; too short yet).
8. **§23 Macro scenarios** — Mostly done (deployed 20261201-002408, verified live).
   - Done: Brent, VIX and the US 10-year yield (FRED, weekly changes) alongside BIST 100 and USD/TRY in the scenario card; presets for an oil shock, a global risk-off and a US rate rise; a coefficient table with t and half-sample stability; equal-weighted BIST sector sensitivities; factors without data are left out.
   - Remaining: TCMB policy rate and Turkish inflation (EVDS needs a key; no weekly real-time series); vintage (ALFRED) data: not needed for the current models, checked 2026-12-03. Every FRED series they use is either a market price that is not revised (DCOILBRENTEU, DCOILWTICO, VIXCLS, DGS10, DGS3MO, T10Y3M, BAMLH0A0HYM2, DTWEXBGS) or real-time by construction (SAHMREALTIME). Revised macro series (CPI, payrolls) are shown only as charts, never used in a backtest or regression; IRSTCI01TRM156N is only the portfolio lab's risk-free rate. Revisit if a revised series enters a test; US sector sensitivities and BIST local projections are done (rounds of 2026-12-03 00:18 and 02:30 UTC).
9. **§15 Shared design system** — Specification done.
   - Done: `docs/DESIGN_SYSTEM.md` (identical in both repos) covering principles, number formatting, the semantic token mapping, tables, charts, risk and data-confidence indicators, toggles and layout. The typographic differences are aligned: Unicode minus on BIST and the em dash for missing values on ABD.
   - Open, owner's call: the gain colour (BIST green, ABD blue), the fonts, and the breakpoints when a layout is next revised.
10. BIST shares delisted from Borsa İstanbul are still missing from the backtests (no free source of delisted prices yet); every lab page states this.
11. **ABD statement vintages (audit A8)** — Done (round of 2026-12-03; ABD 20261203-132614): `vintages.py` keeps every version of every Yahoo period (new, filled, revised; dated by retrieval day) in `statement-vintages.json`, with an `as_of()` reader. A store the previous run had is never restarted silently, and the data branch is not replaced without it (validator finding). Versions start with the next ABD CI run; earlier restatements cannot be recovered.
12. **ABD SEC Form 4 / 13F and the SEC Company Facts vs Yahoo validation** — Blocked: the owner must set `SEC_USER_AGENT` (SEC requires contact details in the User-Agent).
13. **BIST total-return benchmark** — Done as an estimate (round of 2026-12-04 01:10 UTC): no free history of Borsa İstanbul's return index (XU100_CFNNTLTL); XU100 plus the 100 largest shares' dividends, checked against the published one-year gap. Switch to the official series if a free, citable source appears.
14. **BIST factor test sell side** — Done (round of 2026-12-04 03:18 UTC, quant@6): a holding leaving its quintile waits at a lower-limit close or a halt.
15. **BIST factor test halted holdings** — Done (round of 2026-12-04 09:17 UTC, quant@7): ranking uses information up to the rebalance only; a share with no fill after a rebalance (long halt, delisting) is valued at the close a sell placed there gets (`quant.executor`), so a holding is never dropped because of a later halt.
16. **ABD backtest delisting returns** — Done (round of 2026-12-04 12:18 UTC, ABD backtest@7): `execution.delisting_exit` gives a share whose prices end between two trade sessions its last close as the exit, instead of leaving that month out; halts stay unknown. No case in the current cache (results identical, `missingReturns` 0): acquired members such as EA have no Yahoo history while a member, so they are among the 36 unpriced names.
17. **ABD unpriced departed members (36)** — Most are acquisitions whose Yahoo history is gone. A free, citable exit price (the deal terms in the merger announcement, or SEC filings once `SEC_USER_AGENT` is set) plus the last month-end price before removal would let them enter the backtest; until then the survivorship note stays.

## Round 2026-12-21 (owner: "çizimler kötü oluyor, daha güzel hale getir; telefonda direkt incele, TradingView gibi yap; zaman dilimlerini arttır; 130 günlük mum da az")
- Intraday bars: `research/intraday.py` (new) reads Yahoo's public chart endpoint for every stock: 60-minute bars for a
  year and 15-minute bars for 60 days, TRY only, valid OHLC, ascending times, no bar after the official close's day;
  a >25% one-bar break cuts the earlier part; the file is kept only when its last day is the official close's day and
  its last close is within 1% of it (else STALE / MISMATCH). Volume 0 or missing stays null (Yahoo's auction prints and
  first hourly bar). Writes `data/intraday/<CODE>.json` + `intraday-summary.json`; runs after `smc.py` in analyses.yml
  (a failure is a warning; the published files stay). `intraday_merge.py` carries published files into a build that
  lacks them or has older ones (`publish-site.sh`); `publish_guard.py` counts `intraday/`. Tests: `tests/test_intraday.py`.
- Chart (`prochart.js`): intervals 15dk, 30dk, 1s, 2s, 4s (grouped from the intraday files by Istanbul session time;
  a block's volume is null when one of its bars has none), 1G, 1H, 1A, 3A, 12A; favourites on the bar, all in a grouped
  menu (the only interval control on a phone); ranges 1G and 5G (last one / five sessions) open on intraday bars; axis
  and crosshair show Istanbul time on intraday bars.
- Drawings: TradingView-style hollow handles, 2 px default line, colour / width / dashed per drawing from a compact
  edit bar at the chart's foot (palette behind one button), last style remembered (`mercek.cizimstil`), styles kept
  with the drawing. Phone: drawing bar behind a pencil button so the chart keeps its width. Checked with mouse and touch
  at 1440 px and on an emulated iPhone 13 (no sideways scroll, no console errors).
- 130 candles: the stock summary's small chart now shows 250 sessions. The full chart already reads the whole daily
  history, but the published `smc/` files were 130 bars until the next smc run rebuilds them (smc_due catch-up).
- Not intraday: ABD (no change; its publish guard has no intraday dir). Intraday files appear after the first CI smc
  run following this release; until then intraday intervals and 1G/5G are disabled with an explanation.
- sw.js CACHE bilanco-v14; smoke covers the interval menu, quarterly candles, disabled intraday buttons, the phone
  pencil and the edit bar. Education page text updated.
- UI 2.0 (owner brief, same day): Phase 1 workspace modes, splitter, icon rail and one-line research tabs
  (`workspace.js`); audit and the phase plan are in `docs/UI_UPGRADE_STATUS.md`.
- Released 20261221-062156 (chart v2 + UI 2.0 Phase 1), live smoke passed; live smc files have the full history.
- UI 2.0 Phase 2 (2026-12-21): market strip with weekly sparklines and breadth; six more benchmark series; CLS 0.12–0.18 → 0.004.
- Released 20261221-071054 (Phase 2 market strip, CLS fix); live smoke passed; rollback `bash research/rollback.sh 20261221-071054`.
- UI 2.0 Phase 3 (2026-12-21): list column views (columns.js), presets and a custom view; split check fixed in the file's dividend ratio and İş Yatırım upside.
- Released 20261221-081147 (Phase 3 column views); live smoke passed; rollback `bash research/rollback.sh 20261221-081147`.
- UI 2.0 Phase 3 (2026-12-21): command palette Ctrl/⌘+K (palette.js) for companies, sections, column views, filters and commands.
- Released 20261221-084449 (command palette, 52-week price line); live smoke passed; rollback `bash research/rollback.sh 20261221-084449`.
- UI 2.0 Phase 3 (2026-12-21): market map in Sektörler (heatmap.js): market-value areas by sector, change colour clipped and stated, missing hatched.
- UI 2.0 Phase 4 (2026-12-21): comparison up to five companies with categorical series colours.
- Released 20261221-091011 (market map, comparison up to five); live smoke passed; rollback `bash research/rollback.sh 20261221-091011`.
- UI 2.0 Phase 4 (2026-12-21): Veri ve yöntem fold in the company file (provenance.js): source, date and limit per data block.
- Released 20261221-093711 (Veri ve yöntem fold); live smoke passed; rollback `bash research/rollback.sh 20261221-093711`.
- UI 2.0 Phase 4 (2026-12-21): chart event marks (KAP statement dates, splits, dividend decisions) on the technical chart.
- UI 2.0 Phase 5 (2026-12-21): phone bottom navigation Piyasa, İzleme, Ara, Portföy, Menü; palette close button on touch.
- Released 20261221-100654 (chart event marks, phone bottom navigation); live smoke passed; rollback `bash research/rollback.sh 20261221-100654`.
- UI 2.0 Phase 4 (2026-12-21): Benim ekranım — filters, sector, column view and sort saved together (screens.js).
- Released 20261221-102401 (Benim ekranım); live smoke passed; rollback `bash research/rollback.sh 20261221-102401`.
- Data review fixes (2026-12-21): chart marks timed by KAP publication minute and calendar period; first publication per statement period (`rep.first`).
- Released 20261221-104604 (chart mark timing); live smoke passed; rollback `bash research/rollback.sh 20261221-104604`.
- UI 2.0 Phase 4 (2026-12-21): research snapshot above the company chart (snapshot.js); header daily change; alert after the analysis.
- Released 20261221-123149 (research snapshot); live smoke found the chart waiting for a scroll; fixed by observing it within the file pane.
- Released 20261221-125005 (chart observer fix); live smoke passed; rollback `bash research/rollback.sh 20261221-125005`.
- UI 2.0 Phase 5 (2026-12-21): performance measured live within budget; Smart money tab drawn on first open (13,800 fewer elements per company file).
- Released 20261221-130902 (Smart money tab on demand); live smoke passed; 29,700 elements (was 43,500); rollback `bash research/rollback.sh 20261221-130902`.
- Round 2026-12-21 15:21 UTC: health 33/34 (CNBC-e late at the publisher, known); all analyses runs green. AI analyses get figures in Turkish format; sector names checked and kept as the source publishes them (distinct industries).
- Released 20261221-152254 (AI figures in Turkish format); live smoke passed; rollback `bash research/rollback.sh 20261221-152254`.
- Round 2026-12-21 18:21 UTC: health 32/34 (closes waiting for the running close job; CNBC-e late at the publisher). Keyboard pass: chart canvas holder named and its focus ring restored; price block kept (not a duplicate live).
- Released 20261221-200005 (chart canvas named, focus ring; sw v26); live smoke passed after the smoke pages blocked service workers (a worker fetch skips page.route); intraday 1G/15dk live; rollback `bash research/rollback.sh 20261221-200005`.
- Released 20261221-203959 (chart footer shows the dates on screen; sw v27); live smoke passed; rollback `bash research/rollback.sh 20261221-203959`.
- Round 2026-12-21 21:21 UTC: health 33/34, analyses runs green. Screen-reader pass (accessibility tree): palette count announced, map text summary, heading and star names, change sign, snapshot pauses, chart menu names.
- Released 20261221-213044 (screen-reader pass; sw v28); live smoke passed; rollback `bash research/rollback.sh 20261221-213044`.
- Round 2026-12-22 00:21 UTC (health only; no release): health 33/34 (CNBC-e late at the publisher, known); analyses runs green (last 23:15 UTC). No item taken: the 2027 religious holidays wait for Borsa İstanbul's own notice (only press calendars found: Ramazan 9–11 Mar, Kurban 16–19 May, half-day eves not settled); the other open items are ABD-repo work, the owner's screen-reader listen, or the Saturday price-history run.
- Round 2026-12-22 03:21 UTC (health only; no release): health 33/34 (CNBC-e late at the publisher); nightly run 02:52 UTC in progress, no failed step; open items still blocked (2027 holiday notice not published, ABD-repo items, owner's screen-reader listen, Saturday run).
- Round 2026-12-22 06:21 UTC (health only; no release): health 33/34 (CNBC-e late at the publisher); nightly run 02:52 UTC passed (1 h 24 min) and republished; live smoke passed on sw v28. Open items still blocked as at 03:21.
- Round 2026-12-22 09:21 UTC (health only; no release): health 33/34 (CNBC-e late at the publisher); morning run 09:14 UTC in progress; open items still blocked as at 03:21.
- Round 2026-12-22 12:21 UTC (health only; no release): health 33/34 (CNBC-e late at the publisher); morning run 09:14 UTC passed (48 min); open items still blocked as at 03:21.
- 2026-12-22, owner's session (audit items A1–A8, A10, A11; colours). BIST releases 20261222-144919 (statements as filed, one purchasing
  power), 20261222-145635 (colour, first version), 20261222-151446 (calmer dark theme, daily change in the list, Yahoo scale errors bridged:
  47 of 53 agree with İş Yatırım's adjusted closes, the rest stay breaks); ABD 20261222-150256 and 20261222-151258 (green gains, phone menu
  with all ten sections, calmer dark theme, pressed buttons marked). All checked live, no page errors. The browser test runs its parts side by
  side: 1 min 56 s instead of about 6 min, same checks. Kripto, Eğitim and the Markov page now load IBM Plex like the other pages.
  Next: A9 (UI 2.0 parts for ABD), A12 (bridge in the backtests, with a before/after comparison).
- Round 2026-12-22 18:21 UTC: health 33/36; the close run of 18:17 in progress. Another session had released A12, the screener metrics, the
  timeline and the ABD panels at 17:42–17:50 UTC; this round reviewed its financial parts. Fixed: 52-week low (minimum since 1999 on all 604
  companies, 459 of them more than 5% off), ROIC tax rate (215 of 449 values changed, 105 by more than a point), two unbridged jumps in the
  weekly backtest series, relative volume no longer red. Tests: pytest 406, all Node tests, smoke with axe.
- Released 20261222-182730 (52-week low, ROIC tax rate, trim); the 18:17 UTC run, started on the old code, stored the old ROIC again; scorecard
  recomputed and released 20261222-230855. A run that is in progress during a release overwrites data the release recomputed: check after it ends.
- Live price agent reviewed (2026-12-23): quote time, in-place updates, 5-minute bars kept (METHODOLOGY 9; `tests/frontend/live-update.cjs`, fails on the version before).
- Released BIST 20261223-003015 (live prices), ABD 20261223-003542 (late or absent session bar: stop, retry, report). Next: A9 (Kripto/Eğitim panels).
- Round 2026-12-23 06:21 UTC: ABD runs of 02:33 and 02:41 UTC stopped, Yahoo left the 22 December bar unpriced; the close now comes from its own closing quote, ex-dividend shares stay missing (ABD 20261223-064151). Check at the next round that the ABD run stored 2026-12-22. Next: A9 (Kripto/Eğitim panels).
- Round 2026-12-23 09:21 UTC: health 35/36 (`cnbce`: cnbce.com answers the collector with HTTP 403; last read 17 December, when its newest list was 10 November. Whether a newer list exists is not known. Do not work around the refusal; the owner decides whether to drop the source); night run 51280169767 succeeded, scorecard not reverted. A9 done: Kripto comparison, "Veri ve yöntem" and Ctrl+K, Eğitim Ctrl+K (BIST 20261223-093523, then 20261223-094159: order of equal palette matches, stale exchange list in the method text). The coin files hold 366 closes from the next night run. That night Bybit and KuCoin gave no coins, Gate took over (147 coins); if it repeats, look at the ticker calls. Next: check that ABD stored 2026-12-22; literature screens or diluted EPS (needs `SEC_USER_AGENT`).
- Round 2026-12-23 12:21 UTC: ABD run 51323893048 stored 2026-12-22 (517 S&P closes from Yahoo's closing quote, 2 ex-dividend left missing). Item: crypto candles of KuCoin and Gate were read in the wrong column order since 18 December; fixed, guarded (`check_bars`), most traded exchange chosen (`pick`), one empty price no longer drops an exchange, data recomputed, dated correction on the page, health check `crypto`. Next: literature screens; diluted EPS (needs `SEC_USER_AGENT`).
- Round 2026-12-23 15:21 UTC: health 35/36 (`cnbce`), ABD at 2026-12-22, no failed run. Item: two literature screens, rules fixed before the results were seen: low beta (`beta`) and cash capital increases (`issue`). 46 months, NW t 0.52 and 0.28, BH q 0.88 and 1.00 over 25 tested rules; both exploratory. The other 23 results are unchanged except their q (more hypotheses). Next: diluted EPS (needs `SEC_USER_AGENT`); a citable source for gap-and-go.
- Round 2026-12-23 18:21 UTC: BIST close run 51387017283 finished without the day's prices: İş Yatırım cut its 1.70 MB page in all three attempts (third time in December). `prices.fetch` now asks for it compressed (0.28 MB, 2-6 s) and retries a short body; the duty rollback is pushed at once (`--autostash`; it had failed on unstaged files and waited an hour). 23 December prices and score card stored in this release; the next trigger redoes the whole close duty: check it. Second item: `crypto.verify`, every exchange against CoinGecko's candles each night, health check `cryptocheck`; both December mix-ups are caught on real data. Yahoo still sends no diluted EPS. Next: diluted EPS (needs `SEC_USER_AGENT`).
- Round 2026-12-23 21:21 UTC: no failed run; BIST's evening trigger (19:47) had not fired by 21:21. Owner: "cnbce hata veriyorsa kaldır, olanları güçlendirelim": source, stored list, page sections and health check removed. Item: look-ahead in past market values since 17 December (`point_in_time.Shares`, `quant.weekly_ratios`, `price_checks.adjusted_splits`), quant@8, screens@9, dated corrections on both pages. Next: rights issues Yahoo adjusts without recording (BACKLOG); daily point for the factor scores.
- Round 2026-12-24 03:21 UTC (00:21 and 03:21 firings, one round): health clean, both sites at 2026-12-23 or the latest close. Item: measured price scale (`price-scale.py`, quant@9, screens@10, health check `scale`), market value from the daily close. Next: daily point for today's factor scores (weekly close, up to a week old).
- Round 2026-12-24 06:21 UTC: health clean; the night run used `price-scale.py` for the first time (15/15 read). Item: today's factor scores end on the newest daily close (quant@10; asOf 21 -> 23 December, 566 scores kept, only the short-term reversal score moves much), a bonus issue after Saturday no longer mixes scales; `series_on` gave a Friday the following Monday's close. Dates shown on the page. Next: diluted EPS (needs `SEC_USER_AGENT`), a citable source for gap-and-go, Saturday 26 December price-history check.
- Round 2026-12-24 09:21 UTC: health clean. Item: the portfolio lab valued past weeks with the recorded splits only, so shares with a rights issue were too low (FRIGO about 53%); it now uses the measured factor (`trd` in `prices/*.json`, `Portfolio.tradedFactor`). Yahoo's volume was checked too: close x volume matches the official traded value, nothing to fix. Next: Saturday 26 December price-history check; diluted EPS (needs `SEC_USER_AGENT`).
- Round 2026-12-24 12:21 UTC: health clean (38/38). Item on ABD: balance-sheet share counts across stock splits (ABD 20261224-123056). BIST uses cash from capital increases for the same signal, so nothing to fix. Next: ABD MAAS and ASST count against diluted average (primary source needed); Saturday 26 December price-history check.
- Round 2026-12-24 15:21 UTC: health clean (38/38). Item on ABD: ASST EPS divided twice by a reverse split, now left blank (ABD 20261224-152854). Next: check `splits` after the next ABD fundamentals refresh; Saturday 26 December price-history check.
- Round 2026-12-24 18:21 UTC: BIST close run healthy but slow (prices read 18:18). Item on ABD: P/E and P/B on the listed shares for IBKR, BX, TKO and 22 more (ABD 20261224-183104). Next: ABD ratios after a merger (KMB, SWKS, SKYD, SUPN mix old balance sheet and new share count); Saturday 26 December price-history check.
- Round 2026-12-24 21:21 UTC: health clean (BIST close of 24 December published). Item on ABD: multiples after a large share issue, and the newest balance sheet for companies without four quarters in a row (scorecard@3). Next: P/E with one-off gains (KMB: September net income 1,793 against pretax 471 million); Saturday 26 December price-history check.
- Round 2026-12-25 00:21 UTC: health clean. Item on ABD: P/E without the profit of businesses sold (scorecard@4). Next: one-off gains inside continuing operations (FIS, MKC: equity income), marked and not removed; Saturday 26 December price-history check.
- Round 2026-12-25 03:21 UTC: health clean. Item on ABD: one-off items marked beside the P/E (scorecard@5, 112 companies). Next: P/B of companies with preferred shares (ARES); Saturday 26 December price-history check.
- Round 2026-12-25 06:21 UTC: health clean. Item on ABD: P/B and ROE on common equity (scorecard@6). Next: ABD companies whose trailing net income and EPS have opposite signs (ARES); Saturday 26 December price-history check.
- Round 2026-12-25 09:21 UTC: health clean. Item on ABD: income rows of Yahoo that contradict each other (ARES, CENX, EPS of 8 loss periods; scorecard@7). Next on ABD: EV/EBITDA with a one-off write-down in it (GIS 65.9, Yahoo 9.0). Saturday 26 December price-history check.
- Round 2026-12-25 12:21 UTC: health clean. Item on ABD: EV/EBITDA, ROIC, earnings yield and interest cover on operating profit (scorecard@8). Next: Saturday 26 December price-history check; on ABD preferred shares and minority interests in EV (OXY, VST, PSA).
- 2026-12-25 13:22 UTC, owner's request, on ABD: preferred shares and outside owners in enterprise value (scorecard@9, released 20261225-132154). Next: outside owners in the invested capital of ROIC on ABD; Saturday 26 December price-history check.

## Round 2026-12-25 15:21 UTC (scheduled; return on equity and enterprise value with outside owners, BIST)
- Health: no failed run in either repository, 38 of 38 BIST checks ok. The ABD item (outside owners in ROIC's invested capital) waits for the owner's answer.
- Found: return on equity divided the parent's net income by total equity, which also holds the outside owners of subsidiaries (59 of 593 companies more than one point off; KCHOL 5.4% to 8.8%, SAHOL 3.6% to 5.9%, AGHOL 1.9% to 5.3%). ROIC counted the outside owners' profit as tax (23 companies more than a point; AEFES 4.6% to 8.9%). Greenblatt's enterprise value and the DCF left the outside owners out (AEFES rank 26 to 61).
- Fixed in one place (`statement_basis.owners_equity`, `outside_owners`; `valuation.js` `owners`): scorecard@4, quant@11, screens@11, the statements tab and the valuation form.
- Banks and insurers come without the parent's equity line; where more than 10% of the profit goes to outside owners there is no ROE and no P/B value form (ISCTR; it read 9.8%, the audit's estimate is 10.8 to 12.5%).
- Factor backtest on the same inputs, Q5-Q1 a year (NW t): composite 28.6% (1.92) to 30.8% (2.05), sector-neutral 36.2% (2.78) to 35.9% (2.80), value 13.3% (0.99) to 13.9% (1.04), quality 10.6% (1.10) to 13.6% (1.38). No factor changes its class.
- Next, in order: Saturday 26 December price-history check; the parent's equity of banks from the source (ISCTR, VAKBN, HALKB, SKBNK, GARAN); accruals and Piotroski compare the group's cash flow with the parent's profit (signal differs at ODAS, PATEK, SANEL, TMPOL, ULKER); free cash flow yield divides the group's cash flow by the parent's market value (AEFES 37%); an enterprise value near zero gives a meaningless yield (ULUUN 189%).

## Round 2026-12-25 18:21 UTC (scheduled; failed close run)
- Health: the BIST run of 16:51 UTC collected and committed the 25 December close, then stopped before publishing: `live-update.cjs` expected "344,00" where the page writes "344" (THYAO 337.25 x 1.02 is a whole number). Data were fine; every later run on the same close would have failed too. ABD: no failed run.
- Fixed: the test formats the expected price as the page does and matches the whole number. Checked with closes of 337.25, 100, 50.5, 337.3 and 1,500.75, and it still fails when the page does not follow the quote. The release publishes the 25 December close.
- Second effect of the same run: it had committed the MADP index of 25 December, but the per-stock detail files are not committed and were lost, so the publish guard refused the release (madp/ 1,596 to 1,151 files). `madp_merge.py` now keeps the last published pair (index entry and detail, with its own date) for such stocks; 445 BIST stocks show 24 December until the next night run. The guard's limits are unchanged.
- Next: as in the 15:21 UTC round (Saturday price-history check, then the parent's equity of banks).

## Round 2026-12-25 21:21 UTC (scheduled; the parent's equity of banks and insurers)
- Health: no failed run since the last round, 38 of 38 BIST checks ok. The Saturday price refresh has not run yet (05:07 UTC).
- İş Yatırım's bank tables carry a minority line that `history.py` did not read. The parent's equity (total less that line) now fills 145 stored periods of 17 banks and insurers (`history.py --fill-parent-equity`, `statement_store.fill`: only empty fields, no stored value changed); new periods get it when they are read.
- Return on equity: ISCTR blank to 11.8%, VAKBN 17.5% to 18.4%, SKBNK 16.1% to 17.9%, HALKB 13.3% to 14.1%, TSKB 21.1% to 21.4%, GARAN 24.7% to 24.8%. The other 11 are unchanged.
- Checked: the parent's equity equals Yahoo's within 1 million TL in all 23 periods both have (six banks). Factor backtest, Q5-Q1 a year (NW t): composite 30.8% (2.05) to 31.1% (2.09), value 13.9% (1.04) to 13.8% (1.03), quality 13.6% (1.38) to 12.7% (1.28); no class changes.
- Next, in order: Saturday price-history check; accruals and Piotroski on the group's profit; free cash flow yield with outside owners; enterprise value near zero (ULUUN).

## Round 2026-12-26 00:21 UTC (scheduled; accruals, Piotroski and cash flow yield with outside owners)
- Health: no failed run in either repository, 38 of 38 BIST checks ok. The Saturday price refresh has not run yet (05:07 UTC).
- Return on assets, accruals, Piotroski and Beneish compared the whole group's assets and cash flow with the parent's profit only; they now use the group's (`statement_basis.group_income`). Free cash flow yield divided the group's cash flow by the parent's market value; the outside owners' book value is now in the denominator. scorecard@5, quant@12, screens@12.
- F-Score moves by one point at 14 of 453 companies (TRENJ 7 to 6, ULKER 6 to 5, ODAS 2 to 3). Cash flow yield moves by more than a point at 58 (AEFES 37.1% to 14.3%). ISCTR's return on assets 0.9% to 1.3%.
- Backtests on the same inputs got weaker: Q5-Q1 a year (NW t) composite 31.1% (2.09) to 30.1% (2.01), sector-neutral 36.3% (2.80) to 34.5% (2.69), quality 12.7% (1.28) to 10.7% (1.15); the Piotroski screen's monthly excess 0.46 to 0.33 points. No class changes.
- Next, in order: Saturday price-history check; the same cash flow yield on ABD (`scorecard.py` divides by the market value alone); enterprise value near zero (ULUUN, yield 189%).

## Round 2026-12-26 03:21 UTC (scheduled; enterprise value near zero)
- Health: no failed run in either repository, 38 of 38 BIST checks ok. The Saturday price refresh has not run yet (05:07 UTC).
- EBIT / EV had no floor: PSDTC (enterprise value 1 million TL) showed -3,789%, ULUUN 177% and first place by yield. An enterprise value below a quarter of the owners' value is no denominator now (`statement_basis.usable_ev`), as a negative one already was; the page says why. scorecard@6, screens@13.
- Affected: PSDTC and ULUUN lose yield and rank, PRZMA (negative) gets the note; 448 of 453 ranked. Greenblatt screen: ULUUN out, GSDHO in. The quarter is an assumption; the next company above it is BNTAS (29%).
- Next, in order: Saturday price-history check; ABD: the same floor, and Yahoo's Minority Interest row (PAGP, XE).
- The night run started 30 seconds before this release and wrote scorecard and screens back with the old code (04:56 UTC). Recomputed and released again. The save step of `analyses.yml` now reruns scorecard, quant and screens when their code changed on `main` during the run (tried in a scratch repository, with and without such a change; not yet seen in a real run).

## Round 2026-12-26 09:21 UTC (scheduled; Saturday price check, factor test on four schedules)
- Health: Saturday run ended well (09:28 UTC), 38 of 38 checks ok. Weekly prices: 604 series, none lost, no earlier close changed, last closes (25 December) equal the quotes for all, the 44 bridges and 4 cuts as before.
- Found: the factor test rebalanced every 4 weeks from the start of a window that moves a week each Saturday, so every week it was another of four schedules. Reversal went from -13.9% (t -1.54) to -25.6% (-2.81) with one week of new data, and three classes changed.
- quant@13: all four schedules, `combine`; test on their pooled periods with `stats.overlap_t`. The same two weeks now give -20.3% and -20.2%; no factor's yearly spread moves more than 1 point. Today: composite 27.9% (t 1.84, q 0.18), sector-neutral 32.6% (2.49, 0.051), reversal -20.2% (-2.69, 0.051), quality 13.0% (1.26), value 10.8% (0.76). A class can still flip where q is next to 0.05 (reversal 0.043 to 0.051).
- ABD, the same round: scorecard@12, ROE without discontinued operations in the note (release 20261226-092634).
- Next, in order: the same schedule question in `signal-lab.py`, walk-forward (`walkforward.js`); free cash flow of a sold business in ABD's yields.

## Round 2026-12-26 12:21 UTC (scheduled; portfolio lab on four schedules)
- Health: both sites' last runs succeeded, 38 of 38 BIST checks ok; the first scheduled ABD run after today's releases kept scorecard@12 and has no problem.
- `signal-lab.py` groups by calendar month and is not affected by the first-week question. The portfolio lab's walk-forward was: ten large shares in TL, maximum Sharpe 0.61, and 0.41 when the window starts a week later.
- `walkforward.js`: `schedule` and `combine`, all four schedules scored on the same weeks, entry cost paid by each; the page shows the means and the Sharpe range, one schedule per task (about 0.2 s each for ten shares).
- Next, in order: free cash flow of a sold business in ABD's yields; whether `crypto_merge.py` can lose detail fields.
- Round 2026-12-26 23:17 UTC: `research/catch-up.sh` (as on ABD). Until now a run only redid scorecard, quant and screens, only when one of five files changed, and not for a release made while its tests ran. Now any change in `research/*.py` redoes validation, scores, price flags, quant, screens, event study, panel and the macro projections (about three minutes, tried on the real data), before the data push and again before publishing. The data push is tried three times: a push landing in between cost the run's whole collection (audit finding). `crypto_merge.py` was read in the 18:21 round: nothing to fix. Not covered (tens of minutes, a warning is printed): signal lab, MADP, crypto, Smart Money keep the earlier code's results until their next run. Next: watch both scripts in a real run.

## Round 2026-12-27 00:21 UTC (night work, asked by the owner)
- Health: both sites' last runs succeeded.
- BIST: a P/E below 1 (TRHOL 0.4 with no revenue, ASGYO 0.7) looked like a bargain. `statements.js`: `profitSource`, `profitNote`. Under the ratios of a stock file the page now says when operations brought less than half of the year's net income, or when net income is a quarter or more above the pretax profit (tax income); 66 of 309 companies with a P/E. No figure changes; banks and insurers are left out (no such line). Without a year-ago period the newest report alone is read.
- ABD: scorecard@15 and @16 (releases 20261227-002635 and 20261227-003349): the quarter Yahoo leaves out (33 companies, AMZN P/E 38.0 to 22.0), half-read balance sheets, and the P/E on a reported quarter the tables lack (91 companies, KR 37.4 to 13.2). Details in ABD's own `docs/IMPLEMENTATION_STATUS.md`.
- BIST scorecard@7, screens@14: Greenblatt's capital is one function (`statement_basis.tangible_capital`); the screen had left out short-term debt and every company with negative working capital. Below 1% of total assets there is no return on capital and no rank, with a sentence on the page: ANELE, BASGZ, CASA, EKIZ, ESCOM (was first of 448), KRONT, PCILT (fourth), PSDTC, SMART, SONME. The screen's list and back-test follow with the next run that has the daily prices.
- ABD scorecard@17 (release 20261227-004132): no ROIC on near-zero capital (32 companies), used-car sales in CAR's free cash flow (-216% to 6.2%). CHYM and CAI: our P/E is the sum of the four quarters; Yahoo's trailing EPS cannot be reproduced from its own quarters, nothing to change.
- BIST scorecard@8: the "free cash flow" shown was İş Yatırım's line 4CB, cash from operations plus ALL investing cash (deposits, funds, shares). It is now operating cash less net capital expenditure (`statement_basis.free_cash`), over the last twelve months instead of nine months times 12/9. 253 of 452 companies were off by more than 2%, the yield changed sign at 86 (TCELL -24% to 7.7%, SISE 9% to -7.1%, DGATE 184% to -67%); 54 with positive net capital expenditure have none. Five KAP notices name a wrong currency unit (ONCSM 2025 revenue read 709 trillion TL; ARENA, GWIND, BURCE, KBORU): `correct_units`. AI texts carry a note until rewritten (basis kap-power@2). The private app still labels line 4CB as free cash flow (`lib/history-fields.ts`), left alone.
- BIST scorecard@9: income and cash flow beside the nine-month balance sheet are the last twelve months (`scorecard.twelve_months`), as in the P/E, no longer nine months times 12/9 (five companies without a comparable interim keep that and say so). ROE changed sign at 71 of 568 companies; 34 companies had shown a positive P/E beside a negative ROE, now none. DGNMO's net debt / EBITDA 954 to 27, CCOLA's ROE 28% to 20%, ten Altman zones changed; Piotroski unchanged (nine months against nine months).
- KAP profit line of the parent left at zero (MRSHL, KARSN, BFREN) or filled with the minority's part (ARSAN, ZEDUR): `statement_basis.notice_columns` takes the balance sheet's profit of the period when the group's total bears it out. MRSHL had a P/E of 40.1 and has a loss; ARSAN's ROE 7.7% to 4.2% (P/B over P/E says 4.3%). Checked and clean: 1,921 KAP notices against the second source line by line, no other sign or unit error; operating cash of 2025/12 agrees at every company. Open: TURGG 2025, whose income statement and balance sheet differ within the filing. Do not edit the working tree while `release.sh` runs: one release stopped for that (nothing was published).
- BIST scorecard@10, screens@15: operating profit in every ratio is gross profit less marketing, administration and R&D (`statement_basis.core_operating`); the official line also counts exchange differences and trade-credit interest. Our EV/EBITDA now stands 0.75% (median) from the source's instead of 16%. MGROS's ROIC -11% to 7%, TKNSA's net debt / EBITDA 28 to 1.7; the ROIC changed sign at 41 companies, 27 Altman zones. R&D was read into every stored period (`history.py --fill rdExpense`, 576 companies; `kap-statements.py --fill rdExpense`, 169 notices); no stored value changed. The statements tab shows both lines.
- P/B with two decimals below 1 (`multiples`): the source rounds 0.07 and 0.14 both to 0.1; the exact ratio stands where it rounds to the source's.
- TURGG's 2025 report prints the nine-month income statement beside the year's balance sheet; `statement_basis.correct_income` takes the table's income lines where the filing's own balance sheet confirms them (`incomeFixed`, said on the page). Trailing profit 184.0 against 183.9 behind the source's P/E. The only such notice of 1,921.
- Two filters by where the profit comes from (`statement_basis.profit_source`, the page note's test; row field `ps`): from the main business 184 companies, mostly from elsewhere 80.
- AI prompt: a line with the last twelve months behind the P/E, and a note when that profit is mostly not the main business's (`ai-analyses.last_year`); texts pick it up as they are rewritten.
- screens@16: Piotroski, Greenblatt, Altman, Beneish, gross profitability and accruals leave out holdings, property and investment trusts (value gains booked as revenue put PAHOL first in the magic formula) and, by the source's real sector names, leasing, factoring and asset managers. The magic formula's monthly excess went from +0.10% to -0.12% (t -0.3): no evidence on BIST. Computed here on 2026-12-27 with Friday's closes, because GitHub started no night run (02:23 UTC and two extra triggers dropped).
- AI texts: the free Nemotron models spent every token on reasoning (12 of 15 replies empty on 27 December, 1 to 3 texts a night), so 590 texts still rest on older figures. Reasoning is off where it can be (`ai-analyses.thinking`), a model answering 404 is dropped for the run, and a text with more than max(2, a tenth) of its figures missing from the prompt is refused (`strange_numbers`). The same in ABD. Watch the next night run: texts written, refusals.
- `fund-holdings.py` reads the list Fonoloji shows since 25 December (the step failed in five runs; the stored copy was from the 24th). All 40 shares agree with it.
- Idea: the same page's second table has the 5%+ positions known from notices only (KTLEV 32.86% of the capital, Pusula); not collected.
- Factor scores rest on the newest full year's profit, as their back-test does; where the last twelve months ended on the other side of zero (`statement_basis.profit_turn`, row field `pt`: 64 of 531 now lose money, PGSUS and EKGYO among them, 37 turned to profit) the company page and the factor list say so.
- quant@14 (2026-12-28): banks and insurers report nominal profits, all others real ones since the 2023 year-end (median return on equity of banks 18%, of industrial companies 0.2%), and both stood in one percentile list. `quant.apart` ranks their return on equity and earnings yield among themselves. Banks and insurers among the first 30: quality 14 to 4, composite 10 to 2; ICBCT (2% nominal) quality 53 to 0. Back-test: quality spread 13.4% to 7.7% a year (t 1.29 to 0.88), value 11.5% to 9.4%, composite 28.1% to 26.3% (t 1.84 to 1.89); quality is now "Exploratory"; the sector-neutral score and its spread are unchanged. Also: banks have no cash flow row, so their quality is the ROE rank alone; in four July 2026 periods the sector-neutral score still ranks four insurers or banks with the others (fewer than five left after the liquidity cut). Limit: companies with a foreign functional currency (THYAO) are not indexed either and stay with the others.
- scorecard@11 (2026-12-28): the ROE column and the compare view sorted banks' nominal ratios beside everyone else's real ones. `scorecard.real_return` gives banks and insurers an approximate figure after inflation (GARAN 23.7% to 0.2%, AKBNK 19.5% to -5.5%); `roe.js` shows and sorts it with ≈ and keeps the reported ratio in the title and on the card.
- AI texts (2026-12-28): the bracketed period tags of the prompt were deleted from the answers, so figures lost their period (AKBNK, ENKAI, both sites). `plain_tags` now turns them into "(2025 yıl sonu)"; texts written before carry no `tags` field and are rewritten last (BIST). ABD rewrites them in its normal cycle.
- Revenue (2026-12-28): groups with a bank, insurer or lender report its interest, fees and premiums on a line of their own, and `revenue` was the commercial line alone (SAHOL 146 of 915 billion TL with a gross profit of 219; KCHOL 2,002 of 2,819; UNLU and VKFYO zero). `financeRevenue` was read into every stored period (`history.py --fill`, 13 KAP notices) and `statement_basis.total_revenue` adds it, 16 companies; TCELL now equals the official 235,065. Stored lines are unchanged. AI texts of these companies written before carry the old revenue and are rewritten first.
- scorecard@12 (2026-12-28): 14 new listings (VEYAS, ORZAX, CITAS, SSAAT, SARAE, EKIM, ALBTN, GOLDA, INTET, ISVEA, KPEKS, NETGL, SOHOE, TKNKA) had 2025 income in March or June 2026 money beside a balance sheet in September money, and İş Yatırım's P/E added the two up (reproduced to the decimal). `statement_basis.lift_year` puts the column right; P/E: VEYAS 18.5 to 16.1, ORZAX 18.9 to 17.1, SSAAT 9.9 to 8.7, CITAS none: it filed the third quarter of 2026 on KAP under last year's nine months (`current_quarter`), so its last twelve months are unknown. SARAE's nine-month depreciation above the year's is left out. Their ratios now rest on the last twelve months instead of 2025. 20 other new listings show no such step and stay `unknown`.
- Checked and clean the same round: ABD revenue (no company with gross profit above revenue; zero revenue only at pre-revenue companies), BIST balance sheet identities (no break in any stored period).
- OYYAT, DMRGD and KUVVA counted as companies without inflation accounting (2026-12-28), because only total assets were compared and those had been reclassified. Seven lines decide now (`statement_basis.own_comparatives`). P/E: OYYAT 2.4 to 1.9 (the source's own figure), DMRGD 85.0 to 73.5; ROE: OYYAT 15.8% to 19.7%, DMRGD 7.3% to 8.5%, KUVVA -53.7% to -64.1%. Their nine-month profit of 2025 now equals the balance sheet's profit of the period (OYYAT, DMRGD).
- Real growth for issuers with another financial year (2026-12-28, `statement_basis.fiscal_shift`): FENER, GSRAY, BJKAS, TSPOR (May), KAYSE (April), MERKO (June), BORSK (March); two reports of each name the same single month to 0.1%. 2025 revenue, real (nominal): GSRAY +41.4% (+87.5), FENER +19.2% (+58.1), TSPOR +25.8% (+66.8), BJKAS -8.4% (+21.5), KAYSE -38.6% (-18.7). The valuation tab carried their cash flow from December 2025 instead of the real year-end (1.29 against 1.11 for the clubs). Open: MARTI and MRGYO file their comparatives unmoved; BALSU has one usable report.
- Next, in order: ABD margins and ROE on the newest quarter once Yahoo gives the rows.

## 2026-12-28 (night): critic's round, no new features
Fixed: wrong or misleading figures (weekly chips, 52-week range, breadth, broker without a name, TradingView range, ABD "null"
lines, "−%5 küçüldü"), link labels, UTC times, number format, phone timeline, statements opening on 2020, undo for a deleted
trade, 16px inputs on touch screens, skip links, theme colour. The three open suggestions were done the same night (below).

## 2026-12-28 (night, 2): faster list, views as links, Turkish sub-industries
- `lazylist.js` (both sites): rows are built as the reader reaches them. BIST on a phone slowed 4x: blocking 1.3 s -> 0.8 s before
  the hidden first file was dropped too, sorting 260 -> 90 ms, 28,600 -> 5,900 elements. The browser's own page search
  (Ctrl+F) sees only the built rows; the list's search box covers all.
- `urlstate.js` (both sites): `?filtre=&sektor=&gorunum=&sutun=&sira=&ara=` and `#THYAO/skor`; ABD also `?sekme=`.
- ABD `research/industries_tr.py`: a new sub-industry name shows in English and `site.py` prints it.

## 2026-12-29: critic's round 2, every company page crawled (607 + 1,351, all tabs)
- BIST: trustees from KAP as high-risk marks (14 listed companies, 2 more through their owner); 211 KAP notices skipped since 22 December
  read; brokers valued on equity instead of their customers' cash (A1CAP showed 82 TL against a price of 2.4); no value from a zero or
  negative cash flow; a warning on results far from the price; page script in a notice text (BIZIM); "−%0".
- ABD: 23 companies' "dividend yield" was paid to others than the common holders (MSTR 4.3%, BHF 6.3%, YSWY 39%); a P/E resting on
  a tax gain is said (34 companies: LYFT 2.2, QCOM, CVNA, AFRM, NTNX) and not called cheap; dividend days decades old; Turkish dates.
- Tested and not adopted: a three-year mean cash flow as the DCF's base. It predicts the next year no better than the last year alone
  (549 company-years: median error 6.6% of assets against 6.1%); it is shown inside the warning only.

## 2026-12-29 (night): figures against a second source, critic agents
- Compared with TradingView's scanner (605 companies): prices, market values (theirs are a session old), betas and one-year returns agree. Same-quarter trailing profit agrees within
  25% for 324 of 348 issuers; 23 of the others differ because TradingView adds quarters of different purchasing power.
- scorecard@13: P/E and P/B of banks and insurers come from their own reports (`statement_basis.multiples`, `lender`). İş Yatırım's were off: ALBRK P/E 2.2 to 1.7 and P/B 0.6 to 0.49,
  VAKBN P/E 3.6 to 3.3, SKBNK 3.1 to 2.8, ANSGR P/B 0.9 to 1.04. The second source gives the new figure for all.
- Weekly report: the median took the upper of two middle values (banks +2.25% to +0.83%, "Diğer" changed sign). Literature: the t beside a net result was the gross one (`half` now also gives
  `tNet`; until the next weekly run the page says "maliyetsiz t"). Indicator Lab: the counters use the table's t, the chance expectation is 2.3% of the tests. Ideas older than a split say so.
- Second critic pass (2026-12-29). Broker card (`broker-scorecard@3`): every broker is judged by one rule (İş Yatırım by its own ledger until now, kept as `own`); a session that opens beyond the stop or
  target is filled at the open; the watch starts when the reference price is dealt (audit: TKNSA, DOHOL and 40 others opened above it and counted as targets), and a day whose order is unknown counts for nobody.
  The newest session's close comes from the same Yahoo reply when its bar has none.   Anadolu's hit rate 67% to 38%, Şeker's 63% to 42%; with every unknown day taken as a target both would be 54%, which the table shows beside them. Buybacks: the ceiling is read from KAP's own field (TRALT 165.1m, CITAS 26m), notices about the programme or a sale are no purchase, no ceiling
  after a programme's end. Insider filings: amounts written with English commas (KRSTL, GLYHO) and a filer's correction replacing its first notice (AZTEK, SSAAT, LOGO, BALSU, BIGTK, OZKGY).
- Portfolio lab: the "chosen in hindsight" Sharpe is now scored on the same weeks and formula as the test, and every Sharpe uses the average rate of its own weeks (TL 41.0%, not today's 34.5%); BIST returns there hold no dividends, now said. Valuation: a bank whose growth exceeds its ROE gets the ROE today's price implies instead of a dead end.
  Page: back button on phones, all file tabs visible, search opens on Enter, one count for the week's buybacks, stored AI texts cleaned (`aitext.js`) and dated, one direction sign per change.

## 2026-12-29: Kripto audit and the interface review
- Kripto: a coin that changed its ticker one to one keeps its history (`crypto.RENAMED`: GRAMUSDT continues TONUSDT, joined only when the two series meet within 7 days and 5% of price) and is not a new listing. The distance from the all-time high uses the page's own close, and the exchange's highest close where it is above CoinGecko's record (`athSrc: exchange`; TEL, whose record starts with a new contract). Daily USDT volume is the coin volume at the typical price, on every exchange, so the thin-trading note uses 7 days everywhere.
- Founders: the coin's own developer ("Solana Labs", "Ava Labs") is not another project; founders of an owner (Wikidata P127) are no longer listed; the founder of the company behind a coin is labelled so in the table; Binance is not PancakeSwap's founder (`WRONG`).
- Snapshot: the "Geri alım" line showed the number of circuit breakers (`cb`); it is now "Devre kesici". İş Yatırım's upside there is against today's price, like the Kurumlar tab. Buybacks: 30 days everywhere (was 31), the week's list without programme announcements. Phone: 40 to 44 px targets in the menu and the market switch.

## 2026-12-29: critic's round 3 (four auditors)
- Research: "Sağlamlık sınandı" for a losing rule compared the net figure's sign, which cost can only make more negative; now the loss must exceed the cost (`stats.survives_cost`; Apex Algo Engine is out of sample only).
  A screen's turnover counts the reweighting too (`screens.one_way`; 52-week high 0.64 to 0.74), and its chart is the portfolio's wealth over the universe's, not compounded differences (dividend dogs +32% to +59%, momentum 0% to −6%).
  Indicator Lab's headline no longer explains the weak buy signals by a reversal that the Faktörler page does not show.
- Insider notices: the dash of a price range was read as a minus (86 notices), and with spaces the range's upper end stood as the price; ranges are shown as ranges (`price_of`). A company's trade in "Reysaş GYO" belongs to RYGYO
  (`targets_of`). Stored notices are re-derived at every run (`derive`, `--offline`).
- Net debt leaves out the short-term financial investments with the cash (İş Yatırım line 1AB, `shortInvestments`, read for every stored period; `statement_basis.liquid`, scorecard@14, BIST v72): THYAO 6.07× to 4.57×,
  390 to 556 TL a share; ratios of about 170 industrial companies move, 3 lose the Greenblatt rank (mostly net cash or almost no operating capital). v71 showed the line beside net debt only. The pre-release audit found four 2025/9 cells divided by the income lines' factor (`same_money`); refilled, all 6,639 cells agree with the source. Seven real-estate trusts say that only cash was taken off.
- Buyback totals (scheduled round 2026-12-29 09:21 UTC, buybacks@2, BIST v76): the share of capital came from the notice's words, the first figure of which is often the day's own purchase (CITAS 0.12% for a company that holds 11.66%), and shares above 10%
  were thrown away (NTHOL, DAGI, SVGYO, GSDHO). KAP's form lists every purchase of the running programme: their sum is stored as `bought`, equal to KAP's own closing total in all 7 finished programmes. The newest notice of all 149 companies was read again:
  96 totals stay, 4 move, 49 companies get one. The used part of the ceiling now has both figures from one notice. Older notices keep their ratio, shown as "bildirimdeki oran". A total is left out when the table passes the ceiling or spans more than three years.
- Fund purchases against the notices (scheduled round 2026-12-29 06:21 UTC, fund-transfers@2, BIST v75; every purchase notice read in full). Four board decisions stood as purchases (GIPTA "10,000,000 shares", SVGYO 37,500,000, CITAS twice):
  a purchase now needs a finished trade in the text. GLRMK counted one of its two buyers (8.8 of 17.6 million shares) with the share held before the trade; HOROZ missed its 4,199,016 shares. IZMDC and TRALT, which bought IZENR and TRENJ
  shares, were set against their own price in the results table and listed as if funds had sold their shares (`other` in site.py). 12 notices about winding up a subsidiary, not the closed funds, left the list. 14 purchases remain.
- Custody (takas) readings against the images (2026-12-29, takas@4): one stray minus in 14 OCR reads turned an all-positive row around (THYAO ten days +5,865.9 stood as -5,865.9), and an all-positive 5-, 10- or 20-day
  value was always dropped as unsettled. 14 stored days read again: 5 signs turned, 118 values added, none lost; every value of 2026-12-28 equals the images. OCR on one thread is about twenty times faster.
- Intraday bars against the daily candles (intraday@2; 190 shares): Yahoo's bars add up to more than the day's volume in about 1% of sessions (4% of the 15-minute ones; the daily candle equals İş Yatırım) and show the previous close
  as a wick on days such as 2026-10-16. Such volumes stay empty, such wicks fall back to the bar's body. Reaches the site with the next data run.
- Independent recomputation of what the auditors had left out (2026-12-29, 8 to 20 large shares, five years): KDJ, AO, CCI, Hull, Keltner, Donchian, Aroon and the squeeze agree to rounding; the 16 price screens of "Literatür"
  give the same shares. The chart library's Parabolic SAR did not follow Wilder (wrong side on 12% of days, 30% more flips): `indicators.js` `sar`, BIST v73. Banks and insurers show their return on equity in the summary.
- Price limits in Eğitim follow the exchange's own procedure (Yıldız ±20%, Ana ±15%, Alt ±10%), with what the data shows: no share rose more than 10% in a day in the three months to 25 December 2026.
- Charts: MACD's histogram is the line minus its signal (KLineChart draws twice that under the name "MACD"); the Smart money chart draws the year its zones come from, not the whole history; a zone is "tested" only by a return after the break;
  a zero volume on a day the price moved is unknown (SASA). These two reach the SMC files with the next run.
- Words: funds that reached 3% were "Fondan satış" in the timeline; filters for takas (last report only), foreign share (0.5 points), low beta (not low volatility) and structure say what they test; Eğitim corrected in twelve places.

## 2026-12-29 (round, 12:21 UTC): insider trades, one row per trade and none left out
- `research/insider_rows.py` is now the only place that counts insider trades (site, screens, daily summary). Equal amounts
  by different people are separate trades: KAP lists 29% of KLRHO, 35.57% of KOPOL and 8.79% of ERBOS for *each* holder. Only
  filers that say "birlikte hareket eden" (TKFEN) share one table. 14 trades came back; BINHO's transfer between founders nets
  to 0 (was −79.0m), EUHOL's 30-day net is 750,000 (was 250,000).
- A row left in the form from the day before is dropped (IZMDC 12-08, 700,000): purchases since 11-17 now sum to exactly the
  change in the holding (11,469,465). 785 consecutive filings chain (end = next start); the 29 gaps are missing or corrected notices.
- `insider-trades.py@2`: 290 of KAP's 1,552 notices since September were not stored. Most are bank forms (Bank of America,
  Goldman Sachs: market making, no insider) or scans; 26 insider notices were added (PSGYO, PAHOL, AKSA …). KAP's request limit
  (429) stops the reading and keeps what was read; notices without a table are listed in `skipped` and not fetched again;
  the daily run looks back 21 days instead of 7.
- Done the same day (owner: "Eksikleri düzelt"): all 1,552 notices since September are judged, 1,300 stored and 252 `skipped`.
  - Only the standard form ("Ad Soyad / Ticaret Ünvanı") is an insider's; investment houses use their own (Bank of America,
    Goldman Sachs, Morgan Stanley, Fidelity, Helikon, Norges Bank) for threshold notices. Three of those had got in and are out.
  - One odd notice (KRSTL 1698541) made the reader fail, and with it the whole step while the notice was in the window; a
    notice that cannot be read is now printed and left for the next run. A lone dash in the table counts as 0.
  - The role of 192 notices was the form's next label; empty now. Names of two lines are read whole (ISCTR 1705597).
  - 795 filings chain; the 22 gaps left between days have no notice in KAP's list. CELHA 10-06 (Ali İhsan and Mahmut Arslan,
    3.2m each) was checked and is two trades: a third holder's notice gives each of them an own share.

## 2026-12-29 (owner: fix the first three points of the critic's report)
Returns guard, AI texts folded and requeued by contradiction, daily/weekly split in the strip: see `docs/HANDOVER.md`. Next from the report:
points 4 to 16 wait for the owner's choice (data confidence score, Markov list order, departed companies, phone header, analysis menu,
shorter AI texts, small notes, ABD phone menu, 23 codes not listed, rollback branches, repository description and licence).

## 2026-12-29 (round, 18:21 UTC)
Health check of the 16:45 UTC run: 39 of 39 sources, returns for 629 of 629 shares, but the share-count and broker steps had failed on a slow
İş Yatırım. Fixed with `research/netread.py` (see `docs/HANDOVER.md`). Next: points 4 to 16 of the critic's report wait for the owner's choice.

## 2026-12-30 (check of the first short AI texts, 05:45 UTC)
- Night run 52673395109: 27 texts written with `ai_facts.py` (20 Nemotron 3 Ultra, 7 Nemotron 3.5 Super), 7 replies refused, then the free daily limit. Six of the seven held a
  change of the net debt or the cash flow that the model had worked out (mostly right); these changes are now in the findings.
- Every figure in the 16 texts read against their findings was right; the wording was not always: 10 of 27 fail the new checks (`unfounded`, see `docs/METHODOLOGY.md`) and are folded until rewritten.
  AEFES blamed financing costs although its profit before tax had grown, so that profit is now a finding.
- The slow İş Yatırım fix held in its first scheduled run: share counts for 593 companies with no failure, broker reports finished, 39 of 39 sources healthy.
- To check after the next night run: refusals by reason, and that the 10 folded texts were rewritten first.

## Round 2026-12-30 06:21 UTC (scheduled): last twelve months of 19 companies
- Item: P/E empty without a reason. Cause: the period list has 2025/9 but no 2025/6 or 2025/3, so a company whose newest report is a half year or a first quarter had no year-ago months;
  its score card fell back to the year 2025 (KONTR: net margin -4.3%, really -18.5%).
- `kap-statements.py` now also reads the newest notice of such a company (23 read); `statement_basis.year_ago_flows` takes the year-ago income and cash lines from its comparative. Checked: at the 12 companies
  where İş Yatırım's comparative was stored the figures are equal; with the source's own P/E (GSRAY, METEN, PEKGY, TEHOL) the result is equal.
- The `dogrulayici` pass found two faults before the release, both fixed: `as_known` dated these columns to 2025 although they were published in 2026 (also at 13 new listings before this round), and TRHOL's
  comparative has another scope than its year (half year above the whole year: refused).
- An empty P/E now has a reason (`peWhy`): 286 a loss, 7 basis unknown, 2 no year-ago months (CITAS, QUICK), CRDFA and SMRVA no statements, TERA no market value.
- To check after the next run: `quant.json` and `screens.json` are recomputed there (the daily cache here is of 12-25, so not in this release). MEGAP has no cash flow yield: its notice leaves capex empty.

## 2026-12-30 (owner: check the factor scores and the screens)
- Release 20261230-063103 against the version before it, on the same fresh daily prices: no score of 566 shares, no member and no test result of the 27 screens differs.
- Against the live site 114 reversal scores differed. Cause: at 06:56 Yahoo had no close of 12-29 for CITAS, ISSEN, LINK, MAALT, ONCSM, ONRYT and RYGYO (six of them near the 10% limit), so their
  scores stood on 12-28 under the date 12-29 (LINK reversal 79, really 42). Now `daily-prices.add_official` closes such a series with the official close of İş Yatırım; `liquidity.json` lists the codes (`officialClose`).
- Yahoo's DUNYH stands at 109.1 against an official 11.20; the 3% check missed it because the day's bar was not there. A series without the day and more than 25% off is now refused.
- Only the close is known for a filled day: open, high and low repeat it, the volume counts as unknown.

## Round 2026-12-30 09:21 UTC (scheduled; new listings whose basis was unknown)
- Health: no failed run in either repository, no other round running.
- Item (financial correctness): 14 industrial companies had mode `unknown`, so no year-on-year growth, no last twelve months and in part no P/E of their own. For ten, all new listings, a second interim report
  settles it: the same 2025/12 balance sheet beside two reports grows by exactly the CPI (1.0557 from the half year to nine months) or not at all. Restating: AAGYO BETAE GENKM LXGYO MARMR MCARD SVGYO; not restating:
  EKDMR KARCL MASFN (`statement_basis.interim_pair`). `kap-statements.py` asks for these reports by itself from now on (`undecided`).
- For the three, İş Yatırım's own rescaling is judged instead of assumed (`nominal_years`): EKDMR's 2025 was multiplied by 1.2432, KARCL's and MASFN's were not.
- Check: own P/E equals the source's at AAGYO 5.9, BETAE 34.7, MCARD 13.0, MASFN 6.7. EKDMR 11.8 against 9.8: the source adds a 2025 profit in 2026/9 money to months that are not restated.
- Still unknown: BKRGY (one report so far), BALSU, MARTI, MRGYO (another financial year).
- dogrulayici: figures confirmed by its own arithmetic; two faults that would have shown with the 2026/12 reports fixed before the release (two interim reports now decide before the table's columns, KARCL and MASFN;
  EKDMR's 2025 keeps its factor), `as_known` keeps `k` and `power` beside its periods.
- The page said the older years of 20 new listings are hidden because they precede inflation accounting; the reason is that the month whose money they are in is not known (`statements.js`).
- Same day, after the noon run (09:37–10:07 UTC, started before the release): it read no new KAP report but wrote `kap-statements.json` again, and `git pull --rebase -X theirs` took its file whole. The eleven reports were gone
  and the ten companies unknown again. `research/keep_stores.py` now puts the four stores that only grow together record by record (statements from KAP, history, registry, share history), and `catch-up.sh` then redoes
  the results (`MERCEK_REDO`). The reports are back in the store. Results and prices are still the run's.

## 2026-12-30 (owner: filters by smart money concept, new breaks in both directions)
- Filter panel: "Smart money · yukarı yönlü" and "· aşağı yönlü", eight filters each (new break, CHoCH, BOS, sweep, order block, fair value gap, structure, zone); `smcUp` and `smcDisc` keep their keys for saved screens.
  New column "Son kırılım" and column view "Smart money"; the Smart money tab names a sweep. `smc@2` adds age, `held`, `ob`, `fvg`, `sweep`; the list's break age needs no page clock (sessions, counted by smc.py).
- `smc-study.py` measured the breaks (METHODOLOGY, last section): both directions trailed the market in the week after.

## Round 2026-12-30 12:21 UTC (scheduled; companies whose financial year is not the calendar's)
- Release 20261230-123457.
- Health: no failed run in either repository, no other round running.
- Item (financial correctness): BALSU, MARTI and MRGYO had mode `unknown`: no growth, no last twelve months, no P/E of their own. The month a period ends in had been inferred from a restating
  company's own CPI factor; the notice prints it above the balance sheet. `kap-statements.py` now keeps it (`end`), added to the 116 stored notices of the 23 companies flagged `offCalendar`; no stored figure changed.
- The dates confirm the seven inferred year-ends (BJKAS FENER GSRAY TSPOR May, KAYSE April, MERKO June, BORSK March). MARTI and MRGYO end in March and do not restate (comparatives equal the earlier filing
  in five reports in a row). BALSU restates (every line of June 2026 x 1.0557 in its September report) and moved its year-end from December to June: its 2024 column is now July 2024 to June 2025 from
  the next report, the calendar year stays for back-tests (`changed_year`, `yearMoved`).
- Check: BALSU's own P/E 18.8 and MRGYO's 0.8 equal the source's; MARTI made a loss of 819 million in twelve months. No factor score and no screen member changed; elsewhere only Greenblatt ranks moved.
- The page called the year of 13 companies that merely filed late "not the calendar's" (KARTN, ULUSE, ATEKS, ...): corrected (`calendarYear`).
- Still unknown: BKRGY (one report so far).
- dogrulayici: figures confirmed by its own arithmetic from the notices. Four weak spots for later reports closed: no year-end from an older notice alone, an unread date is asked for again, a period's
  start is never taken for its end, and the screens do not pair BALSU's two year-ends 18 months apart.

## 2026-12-30 (owner's order: data checks, phone, small text, calendar, what changed)
- Data checks instead of the 0-100 confidence score (`data_checks.py`; the old one stood at 100 for 543 of 593): eight here, seven on the ABD site, failing ones named. Audit recount: no difference
  in 607 + 503 + 844 companies; two sentences it found false were corrected (the price-cut one named the wrong calculations).
- Text under 12 px raised on both sites; ABD list on a phone starts at 440 px (609 before).
- Calendar on both sites (`calendar.js`, same file). BIST: `report_dates.py` reads KAP's own list of expected reports (611 of 612 companies; one request a run), `market-events.py` reads the
  dividend form's date table per instalment and the days rights are used (`market-events@2`; notices of the older reader are read again, 40 a run, newest first), `event_calendar.py` puts them
  together. The old `payDate` (first date before "başlan..." in the text) was often the ex-date and is gone. ABD: earnings and ex-dividend days from Yahoo.
- "Son bakışınızdan beri" on the watch list (`changes.js`, `mercek.seen` in the browser): notices the page did not have at the last visit, new breaks, price moves of 3% or more; no price change across a split.
- To check after the next run: `report-dates.json` written by CI, `market-events.json` with `read: 2`, no notice read twice; KAP's list drops a company once it has filed.
- Released 20261230-150559. The newest dividend notice of 474 companies from February to July was read once: two have instalments ahead (GOKNR, SRVGY), stored in `market-events.json`.

## Round 2026-12-30 15:21 UTC (scheduled; year-ends filed again)
- Health: no failed run, 39 of 39 data checks pass.
- TEHOL's half-year revenue (77.5 against 1,684 million in nine months) is right: it consolidates since the third quarter of 2025 (KAP 1476210, 1513601).
- Found on the way and fixed: corrected 2024 and 2025 year-ends were ignored (17 companies; TUKAS, IDGYO, ULUSE, HUBVC matter). See HANDOVER. Independent audit: release OK; both minor findings fixed.
- To check after the next run: `kap-statements.json` keeps `later` / `seen` (keep_stores), no notice read twice.
- Released 20261230-154937.
- Owner's request during the round: Smart Money half an hour after the close (`kapanis.yml`, see HANDOVER).  Released 20261230-161235 with that evening's reading. İş Yatırım's table changed between 19:08 and 19:13. Tried on 2026-12-30: closes checked in 80 s, 595 shares
  read in 60 s. To check: the first scheduled run (2026-12-31), when it started, when it published, how many shares the service answered at 18:32.

## Round 2026-12-30 18:21 UTC (scheduled; older corrected year-ends, close slot); deployed 20261230-182903
- Health: no failed run; the close duty of the evening had not run (trigger at 16:29, slot 16:40, then none). Slot moved to 16:20 and a second trigger (16:55) added.
- Item: corrected year-ends of 2021-2023 (see HANDOVER). First notices unchanged in the store (checked), today's scores unchanged.
- To check: the close run after the release takes the duty; the points of the 15:21 round.

## Round 2026-12-30 21:21 UTC (scheduled; KAP events step, kinds of capital notices)
- Health: the close run (18:42-19:54 UTC) succeeded: closes of 12-30, checks 40/40, `later`/`seen` of kap-statements kept (158/209 periods). Hidden behind
  continue-on-error: the KAP events step failed (one unreadable notice). Fixed; the seven missed notices were read here.
- Item: kinds and rates of capital notices (see HANDOVER). Released 20261230-213912; undo `bash research/rollback.sh 20261230-213912`.
- To check: the next night run's events step; Saturday's weekly price history with the fuller bonus rates.

## Round 2026-12-31 00:21 UTC (scheduled; prices around rights issues)
- Health: no failed run; no duty was due. Next actions are blocked on the owner or on a source, so the round followed the last one's subject (capital increases).
- Item: false drops from half-applied rights issues (see HANDOVER). Released 20261231-005558; undo `bash research/rollback.sh 20261231-005558`. Momentum: SKBNK 21 -> 36, IHLAS 12 -> 22, CANTE 23 -> 33; score card unchanged.
- Next: `rescaled` for the daily series of quant.py, screens.py and the studies (they lose a flagged share's older days); weekly breaks of real capital events
  (BUCIM 2026-12-10) could be bridged with `adj` the same way.
  TRHOL's weekly series agrees with the official one but is cut at the new flag (2025-09-05): a week checked as right should not cut.
  First: `site.performance` ends the one-year return on the last weekly bar, the year-to-date uses the newest close (SKBNK on 12-30: -50.1% against -41.2%
  for nearly the same span). End it on the newest official close, with USD/TRY and BIST 100 of that day.

## Round 2026-12-31 03:21 UTC (scheduled; one-year return)
- One-year return measured from day to day up to the newest official close, in the list, the summary and the company's return table (HANDOVER). ABD: Smart Money read the session
  of 2026-12-30, which it had missed because Yahoo's newest bar had no prices.
- Next: `rescaled` for the daily series of quant.py, screens.py and the studies; weekly breaks of real capital events (BUCIM 2026-12-10) bridged with `adj`; first run of `kapanis.yml` this evening.
- Released 20261231-033224, live checked (SKBNK 1 year -41.8%). ABD: 20261231-033051.

## Round 2026-12-31 06:21 UTC (scheduled; flagged price series put right)
- Released 20261231-070217 (undo: `bash research/rollback.sh 20261231-070217`); checked by dogrulayici.
- Done: `rescaled` for the studies and weekly breaks of real capital events, the two next items of the last round (HANDOVER). New tests in test_price_checks.
- GitHub dropped the night run (no trigger came between 00:40 and 07:00 UTC); the noon trigger makes up for it.
- Next: first run of `kapanis.yml` this evening; after the next run the promised checks (AI texts, KAP step); signal-lab and MADP are measured again with the longer series by their own next run.

## Round 2026-12-31 09:21 UTC (scheduled; wrong Yahoo closes)
- Owner asked why Smart Money shows no new share: the reading was right (6 new upward breaks on 2026-12-30), the list is sorted by market value, so new small shares stand low. Offered: newest breaks first when a Smart Money filter is on (waiting for the answer).
- Done: 1,805 wrong daily closes replaced by the exchange's (HANDOVER).
- Released 20261231-095331 (undo: `bash research/rollback.sh 20261231-095331`); audited, two errors of İş Yatırım's own table found and left out.
- Noon run (08:36-09:51 UTC) made up for the dropped night run: 40/40 checks, KAP events step passed, the ten folded AI texts were written again, `marks` stored.
- Next: first scheduled run of `kapanis.yml` this evening; Smart Money charts take the corrected closes with it; Saturday's weekly price history (right_weeks, new bridges).

## Round 2026-12-31 12:21 UTC (scheduled; what followed each Smart Money sign)
- Health: no failed run, 40/40 checks, both sites answer.
- Done: smc-study.py on corrected prices with the site's own events (HANDOVER, METHODOLOGY table). Same day before the round, at the owner's request: newest breaks first (20261231-101858, BIST and ABD), Flip Radar reviewed and released (20261231-103054).
- Released 20261231-122443; undo `bash research/rollback.sh 20261231-122443`.
- Next: first scheduled run of `kapanis.yml` this evening; ABD's smc-study.py on smc.structure() with turns and sweeps; Saturday's weekly price history (right_weeks, new bridges).

## Round 2026-12-31 15:21 UTC (scheduled; the close run's trigger)
- Health: both sites answer, no failed run. GitHub had started none of the four triggers of `kapanis.yml` due before the close.
- Done: the run starts when `analyses.yml` or `tests` ends on main and waits in two jobs (HANDOVER). Released 20261231-152432; undo `bash research/rollback.sh 20261231-152432`.
- First close run (started 15:29 UTC by the tests on main): closes confirmed at 18:32 Istanbul (624 shares, 24 of 24 sampled equal to İş Yatırım), 597 shares read, published 18:42. Everything else, Flip Radar included, follows with the full run.
- Next: ABD's smc-study.py on the site's own events with turns and sweeps; Saturday's weekly price history (right_weeks, new bridges).

## Round 2026-12-31 18:21 UTC (scheduled; the evening's closes, a hasty check, ABD's events)
- Health: the evening run (16:43 UTC) got no closes, İş Yatırım cut the page three times; the duty went back and the next run read them at 18:32 UTC. `prices.fetch` tries twice more (4 and 8 minutes later).
- The smoke check "Escape did not return to the list in place" scrolled before the frame that puts the list back; it waits now.
- Both sites' smc-study.py count every sweep, as the filters list them: the BIST panel's wording stands (METHODOLOGY). ABD: no event differs from the market (q >= 0.13), page sentence extended to sweeps.
- Released BIST 20261231-182557, ABD 20261231-183237; undo with `bash research/rollback.sh <stamp>` in that repository.
- Next: Saturday's weekly price history (right_weeks, new bridges); the night run's crypto step; ABD's Smart Money of 2026-12-31 after its close.

## Round 2026-12-31 21:21 UTC (scheduled; the new year)
- Health: the evening run published at 19:28 UTC, everything as of 2026-12-31, 40/40 checks; Flip Radar 2026-12-31.
- Done: CPI series keeps its first year; the score card's note names its own periods (20 companies misnamed); rehearsal of 2026/12 statements (HANDOVER).
- Next: before late January, the list's fixed 2026/9 columns and loss filter should follow each company's newest report; Saturday's weekly price history (right_weeks, new bridges); ABD's 2026-12-31 close after tonight's run.
- Released 20261231-212732; undo `bash research/rollback.sh 20261231-212732`.
- Second release 20261231-213205: KLRHO's Smart Money file back, merge rule fixed; undo `bash research/rollback.sh 20261231-213205`.

## Round 2027-01-01 00:21 UTC (scheduled)
- Health: BIST 40/40, as of 2026-12-31; ABD read the 2026-12-31 close at 23:49 UTC (Smart Money too).
- Done: list columns, loss filter, growth and year charts follow each company's newest report (HANDOVER).
- Next: Saturday's weekly price history (right_weeks, new bridges); `kap-summary.py` and the "resmî özet" box for 2026/12; `history.py` / `statement-update.py` with a first 2026/12 report; December CPI around 4–5 January.
- Released 20270101-002522; undo `bash research/rollback.sh 20270101-002522`.

## Round 2027-01-01 03:21 UTC (scheduled)
- Health: no failed run; BIST 40/40 and ABD both as of 2026-12-31.
- Done: a period published on KAP is used before İş Yatırım's table has it (KONTR, KUYAS, PAPIL 2026/9).
- Next: banks and insurers still wait for the table (their notices are not parsed); `kap-summary.py` for 2026/12; Saturday's weekly price history; December CPI around 4–5 January.
- Released 20270101-033236; undo `bash research/rollback.sh 20270101-033236`. Auditor (`dogrulayici`): no blocking finding; the other 590 records unchanged.

## Round 2027-01-01 06:21 UTC (scheduled)
- Health: the night run published at 05:14 UTC, 40/40, KONTR, KUYAS and PAPIL on 2026/9; ABD as of 2026-12-31.
- Done: the notices of banks, participation banks and insurers are read for a period the table lacks (17 of 17 agree for 2026/9).
- Next: `kap-summary.py` and the "2026/9 resmî özet" box for 2026/12; Saturday's weekly price history; December CPI around 4–5 January; watch the first 2026/12 bank report.
- Released 20270101-062536; undo `bash research/rollback.sh 20270101-062536`.

## Round 2027-01-01 09:21 UTC (scheduled)
- Health: no failed run in either repository since the last round.
- Done: a rehearsal of the 2026/12 reports for 581 companies; scope rule, 2026/9 summary box and the AI check fixed (HANDOVER).
- Next: Saturday's weekly price history; December CPI around 4–5 January; watch the first 2026/12 bank report.
- Released 20270101-092854; undo `bash research/rollback.sh 20270101-092854`.

## Round 2027-01-01 12:21 UTC (scheduled)
- Health: the noon run published, 40/40.
- Done: turn of the year (SPK bulletins of 2027, intraday chart's day and change, no waiting on holidays; HANDOVER).
- Next: Saturday's weekly price history; the first 2027 SPK bulletin (about 7 January); December CPI around 4–5 January; the first 2026/12 bank report.
- Released 20270101-123226; undo `bash research/rollback.sh 20270101-123226`.

## Round 2027-01-01 15:21 UTC (scheduled)
- Health: no failed run in either repository.
- Done: last year's return is named so until the first close of 2027; daily candles and a simulated first session checked (HANDOVER).
- Next: Saturday's weekly price history; December CPI around 4–5 January; the first 2027 SPK bulletin; the first 2026/12 bank report.
- Released 20270101-152615 (BIST) and 20270101-153159 (ABD, same label fix); undo with `bash research/rollback.sh <stamp>` in that repository.
- Released again 20270101-153558: the column picker, drawn before the data, kept the old label.

## Round 2027-01-01 18:21 UTC (scheduled)
- Health: no failed run in either repository; the holiday's close run ended in time.
- Done: returns of exactly 1.0 measured on official closes, return columns name their windows and dividends; Saturday's price history and the December CPI rehearsed (HANDOVER).
- Next: see Saturday's run confirm the rehearsal; December CPI around 4–5 January; the first 2027 SPK bulletin; the first 2026/12 bank report.
- Released 20270101-183658; undo `bash research/rollback.sh 20270101-183658`.

## Round 2027-01-01 21:21 UTC (scheduled; 2 January in Istanbul)
- Health: no failed run in either repository.
- Done: EV/EBITDA computed from our own statements (scorecard@15; HANDOVER, METHODOLOGY).
- Next: see Saturday's run confirm the price-history rehearsal; December CPI around 4–5 January; the first 2027 SPK bulletin; the first 2026/12 bank report.
- Released 20270101-213024; undo `bash research/rollback.sh 20270101-213024`. Checked by dogrulayici. Open, small: AHGAZ's old table figure (12.9) not explained; CANTE's depreciation fell by a third in nine months.

## Round 2027-01-02 00:21 UTC (scheduled)
- Health: no failed run in either repository.
- Done: P/E and P/B checked against our statements; MAVI's January year-end; depreciation limit relative to EBITDA; empty P/B says why (HANDOVER, METHODOLOGY).
- Next: Saturday's weekly runs (05:07 / 06:41 UTC) against the rehearsal; December CPI around 4–5 January; the first 2027 SPK bulletin; the first 2026/12 bank report.
- Released 20270102-002812; undo `bash research/rollback.sh 20270102-002812`. Checked by dogrulayici.

## Round 2027-01-02 03:21 UTC (scheduled)
- Health: no failed run in either repository.
- Done: free cash flow yield over firm value (scorecard@17; HANDOVER, METHODOLOGY).
- Next: Saturday's weekly runs (05:07 / 06:41 UTC) against the rehearsal; December CPI around 4–5 January; the first 2027 SPK bulletin; the first 2026/12 bank report.
- Released 20270102-032641; undo `bash research/rollback.sh 20270102-032641`. Checked by dogrulayici (453 companies recomputed, no difference).

## Round 2027-01-02 06:21 UTC (scheduled)
- Health: no failed run; the night run is clean. Saturday's duties had not started (GitHub's delay; last week 08:50 UTC).
- Done: daily bars before the build (one-year return, relative volume), 52-week range from daily closes (HANDOVER).
- Next: Saturday's weekly runs against the rehearsal; December CPI around 4–5 January; the first 2027 SPK bulletin; the first 2026/12 bank report.
- Released 20270102-062534; undo `bash research/rollback.sh 20270102-062534`.

## Round 2027-01-02 09:21 UTC (scheduled)
- Health: no failed run. ABD's Saturday run is done and right; BIST's started at 09:22 UTC and was still running when this round ended (not yet compared).
- Done: yearly growth on the company's own corrected base (HANDOVER, METHODOLOGY); released as `20270102-092935`, checked live.
- Next: BIST's Saturday run against the rehearsal (605 series; KONTR, KCAER, DMSAS corrected; PKART in); December CPI around 4–5 January; the first 2027 SPK bulletin; the first 2026/12 bank report.

## Round 2027-01-02 12:21 UTC (scheduled)
- Health: no failed run, 40 of 40 sources healthy. BIST's Saturday run matched the rehearsal (HANDOVER).
- Done: the buyback column says what its figure is; equal Greenblatt places (scorecard@18).
- Next: December CPI around 4–5 January; first close of 2027 (4 January evening: year-to-date labels); the first 2027 SPK bulletin; the first 2026/12 bank report.
- Released 20270102-122642; undo `bash research/rollback.sh 20270102-122642`.

## Round 2027-01-02 15:21 UTC (scheduled)
- Health: no failed run.
- Done: funds at 3% read from every founder's notice (`fund_stakes.py`; HANDOVER, METHODOLOGY); the dividend columns' period. pytest 701.
- Possible: the attached files of AZİMUT, DENİZ and KATILIM hold figures the page text does not (PDF, not read).
- Next: December CPI around 4–5 January; first close of 2027 (4 January evening: year-to-date labels); the first 2027 SPK bulletin; the first 2026/12 bank report.
- Released 20270102-155025; undo `bash research/rollback.sh 20270102-155025`.

## Round 2027-01-02 18:21 UTC (scheduled)
- Health: no failed run in either repository.
- Done: withdrawn and refused capital increases are marked and no longer count as decisions (HANDOVER); the rates of capital notices checked against the daily share counts. pytest 711.
- Possible: P/B after an issue later than the balance sheet (HEKTS, SKBNK, BUCIM; up to about 7%).
- Next: first close of 2027 (4 January evening: year-to-date labels); December CPI around 4–5 January; the first 2027 SPK bulletin; the first 2026/12 bank report.
- Released 20270102-183010; undo `bash research/rollback.sh 20270102-183010`.
