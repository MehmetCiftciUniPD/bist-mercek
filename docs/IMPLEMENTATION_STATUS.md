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
| Scenario card in the portfolio lab: weekly OLS of the mix on BIST 100 and USD/TRY, shock presets and custom shocks, 95% band for the mean response, per-holding sensitivities; engine unit-tested (`scenario.test.cjs`) | Verified in browser (desktop/phone, axe 0) | see the release row |

## Blocked / needs the owner
- ABD SEC Form 4 / 13F: set repository variable `SEC_USER_AGENT`.
- Scheduled improvement task re-enabled on 2026-11-30 with the reversible release rule.

## Next actions (in order)
1. BIST: shares delisted from Borsa İstanbul are still missing from the backtests (no free delisted price source found yet); stated on every lab page.
2. Docs: `docs/DATA_SCHEMA.md`, `docs/METHODOLOGY.md`, `docs/DATA_SOURCES.md` from the scripts' docstrings.
3. Shared design tokens across both sites.
4. ABD: SEC Form 4 / 13F once `SEC_USER_AGENT` is set (blocked on the owner).
