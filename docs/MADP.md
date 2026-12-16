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
