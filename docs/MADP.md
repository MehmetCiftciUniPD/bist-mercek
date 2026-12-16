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
