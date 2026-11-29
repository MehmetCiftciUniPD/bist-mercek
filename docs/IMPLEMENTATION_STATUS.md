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

## Blocked / needs the owner
- ABD SEC Form 4 / 13F: set repository variable `SEC_USER_AGENT`.
- Scheduled improvement task paused (it pushed to main).

## Next actions (in order)
1. BIST: parametrize `history.py` / `kap-summary.py` periods from the registry so a
   "pending" period is normalized automatically (with versions); scorecard follows.
2. Cross-source validation report (KAP vs İş Yatırım values) and data-confidence fields.
3. ABD: missing-return handling in `backtest.py`; pairs FDR + out-of-sample.
4. Execution/cost model and BH-FDR for screens and the indicator lab.
5. Milestone 3: lazy `analyses.json`, split `data.json`.
