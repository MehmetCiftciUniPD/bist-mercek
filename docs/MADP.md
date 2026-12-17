# Markov direction research pilot

The public site's Indicator Lab links to madp.html when data/madp.json exists. The private app is unchanged. The page never sends orders. Keep the two-market archive study separate from the BIST refresh.

## Install and test

```sh
python -m pip install -r research/madp-requirements.txt
python -m unittest discover -s tests -p test_madp.py -v
node tests/frontend/madp.test.cjs
```

## Reproduce the historical study

```sh
python research/madp_archive.py /tmp/madp-study
python research/madp.py --csv /tmp/madp-study --archive --cutoff 2026-03-06 --out /tmp/madp-study.json
```

The pinned CSV snapshots are from [elfakb](https://github.com/elfakb/Historical-Stock-Data-Analysis/tree/9df9aadadadb89aaa9cbaf9ea8a6f31eee79a9ee/data) and [megecr](https://github.com/megecr/bist-pairs-trading/blob/f4a353bf9cf1ac3621c294fb397b812c5691e099/data/PGSUS.csv). Adjustments are assumed, not independently audited. TCELL and AVGO are missing. PGSUS begins in August 2021 and PLTR in September 2020. Most others start in January 2016. This is a selected survivor sample. Do not treat it as the historical index universe.

For custom files omit --archive. Use one CODE.csv per ticker with Date, Open, High, Low, Close, Volume. Supply consistently split and dividend adjusted prices. The ten US pilot symbols are classified as US, other symbols as BIST. Use --symbols to choose tickers. Do not reuse the pinned study flag for other data.

## BIST cache path

Run after the regular daily-prices.py and price_checks.py steps. Use the complete market cache for calendar quality checks. No optional ML imports are needed by the site builder. Delete data/madp.json locally to hide the link on the next build.

```sh
python research/madp.py --cache /tmp/mercek-daily.json.gz
python research/site.py
```

The default sample is THYAO, GARAN, AKBNK, KCHOL, BIMAS, PGSUS, TCELL, ASELS, TUPRS, EREGL. Fewer than eight usable pilot histories abort refresh before replacing prior data. A series needs 750 traded bars. Cache mode applies the repository's market-day, flagged-break and dividend rules. The reader suppresses any claim of live signals. A calendar-age warning appears after four days.

## Protocol

* 60 prior observations for state normalization. Classes use cutoffs of ±0.5 and ±1.5. The displayed matrix uses the last 756 transitions, shrunk toward unconditional frequencies with five pseudo-observations. It describes tomorrow's state.
* Realized cumulative log returns over 1/3/5/10/20 traded bars are compared to ±0.35 times current 60-bar volatility times square root of horizon. Class order is down, flat, up. No matrix power is used as a cumulative forecast.
* Direct class estimates use the last 756 matured targets after warm-up. First-order, two-state sequence, three-state sequence and regime-specific counts shrink to simpler distributions with strengths 35, 22, 14 and 35. A three-state zero-mean Gaussian HMM is fitted on the first 252 returns only and then filtered forwards. No retrospective decoded paths.
* Fixed logistic and histogram gradient boosting fits start at observation 631, expanding every 126 bars. Features use price, volatility, volume and drawdown. Predictions can be evaluated from the first fit. Inputs for each training date use only labels available at its close. Composite weights use rolling log loss with a 252-bar window and 15% uniform allocation. No test-set tuning. Compare technical vs hybrid logistic to isolate additional features.
* Archive evaluation is prequential from 2025, allowing previously matured rows to enter later fits. Exclude boundary-straddling labels from the earlier evaluation. Use the unscaled sum of three squared probability errors. Positive Newey–West t means lower composite Brier loss than trailing class frequencies. Two-sided approximate normal tests use max(5,2h) lags. BH q values apply to the composite comparison across all ticker-horizon pairs only. No independence assumption for counting overlapping forecasts. Calibration buckets are descriptive.
* Costs are exploratory. Enter at the next observed market session close when up probability reaches 50% and exceeds down by 15 points. Hold h further market sessions. One position per stock, no leverage. Charge each side 10/20/40 bp. Reject a missing entry or locked BIST upper close. Delay lower-limit exits, mark unsold positions. Buy-and-hold uses the first following traded close and last close with 20 bp each side. The pilot calendar is the union of included stocks by market. Taxes, interest, capacity and actual order book fills are excluded. Results are per stock, not an investable portfolio.
* The Monte Carlo illustration uses 10,000 paths with fixed smoothed transitions, resampling log returns from the destination state. No parameter uncertainty or coverage guarantee. The historical distribution uses actual conditional returns.
* Not an optimized trading system. Additional market data, calibration fitting, liquidity limits, untouched prospective validation, other HMM orders, model selection and broader universe research remain open.

## Initial run

18 symbols, 90 comparisons, 25,893 overlapping predictions. Equal-weight means across pairs for Brier scores were 0.66688 for frequencies, 0.66813 for first-order Markov, 0.66509 for technical logistic and 0.66385 for the composite. Three improvements against frequencies survived BH at 5% (TUPRS 1 day, NVDA 1 and 3 days). Technical logistic had lower loss than the composite on those three. Evidence for the independent value of the Markov component is weak. Results are specific to this sample and data vintage.

## Version 2 and scheduled market input

Run `python research/madp.py --live` after installing the requirements. This is the scheduled path. It reads five years of daily prices directly for the ten BIST and ten US pilot stocks, checks symbol, currency, freshness and the overlapping BIST reference, and separates the regular-market quote from completed OHLCV bars. It uses Istanbul 18:30 and New York 16:20 as conservative thresholds on regular sessions. No exchange holiday API is assumed. The optional existing delayed live.json can supersede an older BIST quote. These snapshots update with the existing Mercek jobs, not on every tick. A failed refresh or less than eight usable series in either market leaves the previous file intact. Each stock has its own date. Archive and cached BIST modes still work.

* KNN compares 20-day cumulative log-return paths divided by their own daily root mean square. Out of at most 756 prior candidates, take the nearest 100. DTW uses squared distances and a two-day Sakoe-Chiba band to rerank the 200 closest candidates. A minimum lag of 40 days separates origins so that the longest target resolves before the first query return. Historical neighbors can overlap each other. Each 100-outcome distribution is shrunk by 30 pseudo-observations toward the causal baseline.
* Conditional volatilities are one-step forecasts from GARCH(1,1) and asymmetric EGARCH(1,1). Zero conditional mean, a variance target from the first 252 returns and Gaussian quasi-likelihood over fixed parameter grids. Select coefficients every 126 days using losses available through each selection date. Fit separate regularized logistic models to volatility and standardized shocks for each horizon.
* The original composite is preserved at index 9. The updated composite assigns half its weight to v1 and half to the four new forecasts, whose relative weights use recent matured log losses. Report BH-corrected comparisons versus v1 and base rates separately. The pre-existing 2025 evaluation period was examined during development. Treat v2 comparisons on that period as exploratory.
* Historical rerun on the same 18 stocks had mean Brier 0.663327 versus 0.663852 for v1. 63 of 90 pairs improved and none survived the paired comparison versus v1 at adjusted 5%. A rolling live rebuild can differ as history, revisions and sample membership change.

## Version 3: forecast ledger, base-anchored blend, pooled model

The 2025+ period was examined while versions 1 and 2 were built, so comparisons on it are exploratory. Version 3 adds a test development cannot have seen, and a fallback for when the blend does not help.

* **Forecast ledger** (`research/madp_ledger.py`, `data/madp-ledger/<kind>-YYYY-MM.json`, one forecast date per line).
  * Every `--live` run freezes the final and base-rate probabilities (per thousand) and the flat band for each stock's latest completed session. It also stores the model version, a hash of the model source and the recording time.
  * An entry is recorded only between the regular close of its date and the regular close of the next weekday session (Istanbul 18:10, New York 16:00).
    * A full holiday only makes this stricter. A half-day close leaves a few hours more.
    * The forecast itself never sees the next bar: bars are complete only after 18:30 / 16:20.
    * Missed days are not backfilled.
  * A frozen entry is never replaced. Its outcome is filled once, against the frozen band, when h + 5 further traded bars of the same total-return series exist. The five confirmation bars stop a provisional last close from being frozen.
  * Some outcomes are void (y = −1), counted separately and not scored:
    * `jump`: the window has a daily move of 40% or more. An unadjusted split looks like this, and BIST limits are ±10%.
    * `missing`: the date or the stock left the series, and the entry is more than 1.5 h + 30 calendar days old.
  * `save` refuses any change to existing entries or filled outcomes.
  * Each month file stores a running entry count, and months must be contiguous, so a lost month in the middle is refused.
  * A ledger shorter than the count in the previous snapshot aborts the run.
  * Non-live `madp.py` runs carry the snapshot's ledger summary forward. (v3 also had a `madp_panel.py` command line; v4 removed it.)
  * Temporary files are written outside the ledger folder.
  * `madp-ledger/` is in the publish guard's directory list.
  * The summary in `madp.json` → `ledger` gives settled, pending and void counts, Brier and hit rate against base rates, and a Newey–West t of the date-averaged Brier difference (max(5, 2h) lags). The t is reported only from 60 forecast dates. BH q is computed across every market and horizon of that ledger.
  * The files are published under `madp-ledger/` and in the git history.
* **Anchored blend** (`combine(..., anchor=0, overlap=True)`). The final forecast weighs base rates, v1 and the KNN/DTW/GARCH/EGARCH group by exponential weights on matured log loss over 252 rows.
  * The 15% floor sits on base rates instead of being spread evenly, so a blend that keeps losing returns toward trailing frequencies.
  * Losses are divided by h, because 252 overlapping h-day labels hold about 252/h outcomes.
  * v1 is unchanged.
  * On the cached BIST pilot (test 2025+), the mean Brier of the final blend went from 0.6801 to 0.6762 at 20 days and from 0.6753 to 0.6736 at 10 days, against 0.6732 and 0.6730 for base rates. It was essentially unchanged at 1–5 days. The fallback limits damage; it does not create skill.
* **Pooled model** (`research/madp_panel.py` → `data/madp-panel.json`, after `daily-prices.py` and `price_checks.py`). One multinomial logistic per horizon (C = 0.05, standardised inputs) on all liquid BIST stocks together.
  * Inputs at close t: the ten technical features, the five-state one-hot, and the stock's own trailing base and first-order Markov rates (log).
  * Universe: on each session, the 150 stocks with the highest trailing 60-session median raw traded value among series with at least 312 traded bars.
  * Refits on the market calendar every 126 sessions from session 630, on rows whose label matured before the refit session.
  * Evaluation:
    * Brier against base and Markov rates.
    * Loss differences averaged per date, then a Newey–West t with max(5, 2h) lags. BH is applied across the five horizons.
    * A gross quintile ranking diagnostic: the next-session close entry over h bars, without costs, limits or capacity. It is not a backtest.
  * Latest forecasts enter the ledger as kind `panel`.
  * The cache holds only current listings, so delisted stocks are missing (survivorship). Three whole-series filters also use later data: series with a daily move above 65% are skipped, series need 400 traded bars in total, and `price_checks.trim` starts a series after its last flagged break. Settings were fixed before the first run.
  * First run (cache 2026-12-11, 549 series, test 2025+): Brier base → panel was 0.6672 → 0.6635 (1 day, q 0.017), 0.6683 → 0.6639 (3, q 0.002), 0.6694 → 0.6656 (5, q 0.026), 0.6733 → 0.6713 (10, q 0.42) and 0.6823 → 0.6784 (20, q 0.42). Up-probabilities above 40% at 10–20 days were overconfident. The quintile spread was not significant at any horizon.


## Version 4: every stock, both markets, pooled tests

A single stock has about 500 test sessions after 2025. Its Brier difference against base rates is about 0.002, which is far below the noise of overlapping labels. So per-stock q values seldom pass, whatever the model does. Version 4 increases power by testing more stocks together and fixing the primary hypotheses in advance. It does not loosen any threshold.

* **Coverage.**
  * BIST: every stock in the daily cache with at least 750 traded bars after `dividends.adjust`, `price_checks` and `clean`.
  * US: the current S&P 500 (`data.json`) and Nasdaq lists (`data-nasdaq.json`: not in the S&P 500, at least $1 bn) of the published ABD Mercek site. Prices come from Yahoo v8 chart (5 years). If the lists cannot be read, the previous index's US codes are used.
  * A US ticker with the same code as a BIST stock (e.g. LILAK) is skipped, because codes key the index and the detail files.
  * Series shorter than 750 bars, missing series and series that look like an unadjusted split are listed in `skipped`.
    * The split rule (a daily close change above 65% anywhere in the series) is a whole-series filter, so it selects on later data, including the 2025+ test. This applies to the per-stock, pooled and panel tests alike. It is kept for the US. There it mostly removes real biotech and small-cap moves (80 series in the first run). Starting those series after their last jump would bring back 28 of them, but it would drop the most extreme real events, so it was not done.
    * Missing series are mostly recent listings and spin-offs (e.g. GEV, SOLV, RDDT) that do not have 750 bars yet.
* **Pooled test** (`madp_engine.pooled`, primary family).
  * For each market and horizon, the per-model Brier of every test row (2025+) is averaged over the stocks with a row on that date. The reported Brier is the mean of these daily averages, so each date weighs the same as in the test.
  * The date series of base minus final gets a Newey–West t with max(5, 2h) lags. Stocks moving together on the same day are therefore not counted as independent.
  * BH q covers 2 markets × 5 horizons. The final blend versus v1 (`qOld`) and each component versus base (`qModels`) are separate, exploratory families. Per-pair q (all stocks × horizons) is exploratory as well.
* **Pooled model** (`madp_panel.run`, `madp-panel@2`): now one block per market, with the top 150 BIST and top 300 US stocks by trailing median traded value. Input series are the ones that entered the per-stock run.
* **Ledger v2** (`madp-ledger@2`): monthly files per kind (`stock-BIST`, `stock-ABD`, `panel-BIST`, `panel-ABD`). Each entry is a flat list: run index, five bands (1e-6), final and base down/up per mille, and five outcomes (0/1/2, −1 jump, −2 missing, null pending). Run model, hash and time are in a `runs` table. A market is recorded only when its data are fresh. Version 3 was replaced before its first scheduled run, so no v1 entries exist. The ledger starts with v2.
* **Storage.** `data/madp.json` is a compact index (per mille probabilities, skill and q per horizon). Per-stock detail is written to `data/madp/<code>.json`, which is not committed. `publish-site.sh` carries the published files over with `madp_merge.py`, as it does for SMC: it restores only codes in the index, only files of the same version, and keeps a published file whose date is newer.
* **Safeguards.**
  * A live market whose stock count falls below 90% of its last run (a failed list or rate-limited download) keeps the last run's results, pooled rows and detail files. A lasting drop larger than that needs a deliberate run with the previous `data/madp.json` moved aside.
  * Detail files are staged and moved into `data/madp/` only after the index is written. One stock's model error is listed in `skipped` and does not stop the run. A pooled-model failure keeps that market's previous block.
  * `madp_merge.py` keeps a detail file only when its version and date match the index entry, and the page ignores a detail file whose date differs from the index. If a publish fails after a MADP run, its detail files are lost (they are not committed); the page shows no detail for those stocks until the next run.
  * BH for the primary family always covers every market in the index. A carried market keeps its p from its own run.
  * Ledger files repeat the runs table; tables must agree on their common prefix and the longest wins, so a run stopped between two month files does not lock the ledger. A stock that stays in the series without new bars is void after 1.5 h + 30 days.
* **Schedule.** The step runs on the night and close duties with `--jobs $(getconf _NPROCESSORS_ONLN)`, `OMP_NUM_THREADS=1` and a 60-minute limit. Not `$(nproc)`: GNU nproc honours `OMP_NUM_THREADS` and returned 1, so the runs of 2026-12-16 and 12-17 used one process (24 minutes of analysis). With 4 processes the 12-17 dispatch still took 19 minutes (1.25×): the per-stock work is CPU-bound in the model (about 35 HistGradientBoosting fits per stock, half the time; collecting and writing a result in the main process takes about 0.01 s), and GitHub's 4-vCPU runner appears to be 2 physical cores. A shorter step would need fewer refits, which changes the model and the ledger's comparability: an owner decision, not a speed fix. A local run of about 1,600 stocks took 12 minutes on 4 cores, including the Yahoo requests.
* **Limits.** Both lists hold only current members (survivorship). For BIST this means current listings; for the US, current index members, so names that left or fell below the threshold are missing. This can flatter long horizons and the pooled model most. Test dates (2025+) were seen while versions 1–3 were developed. The prospective ledger is the only clean test; it needs 60 forecast dates.
* **First run** (BIST cache 2026-12-11, 445 stocks; US 2026-12-16, 1,149 stocks; 376 series skipped; test 2025+, pooled Brier base → final). An earlier local run had the US LILAK in place of the BIST one, which added US-only dates to the BIST series; the numbers below are after that fix.
  * BIST: 1 day 0.6659 → 0.6616 (t 16.5), 3 days 0.6659 → 0.6642 (t 4.7), both q < 0.001; 5 days q 0.18. At 10 and 20 days the final blend was worse than base (0.6680 → 0.6688, 0.6728 → 0.6749; not significant). Against v1 the final blend was better at 3–20 days (q ≤ 0.003).
  * US: 1 day 0.6671 → 0.6651 (t 10.6), 3 days 0.6676 → 0.6661, 5 days 0.6683 → 0.6672 (all q < 0.001), 10 days q 0.046, 20 days q 0.79.
  * Per stock, 164 of 7,970 stock-horizon pairs had a significant gain (exploratory BH over all pairs).
  * The short-horizon gain mostly comes from v1 and GARCH/EGARCH, i.e. from the volatility-scaled band. Momentum, reversal, sequence and KNN/DTW alone were worse than base in both markets.
  * Pooled model, base → panel: BIST 1 day 0.6667 → 0.6628 (q 0.001), 3 days q 0.004, 5–20 days not significant; US 0.6673 → 0.6617 (1 day) up to 0.6812 → 0.6663 (20 days), all q < 0.001. The US gain at 10–20 days is large. Survivorship in the current-member list may account for part of it; read it as a hypothesis for the ledger, not a finding.
  * Differences are in the third decimal of Brier. They are not a trading signal after costs.
