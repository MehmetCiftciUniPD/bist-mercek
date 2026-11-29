# Implementation plan (both repositories)

Order: financial correctness → statistical validity → data reliability →
software reliability → performance → UX. Work happens on
`feature/mercek-research-upgrade`; nothing is merged or published without approval.

## Milestone 1 — financial data integrity
| Task | Repo | Files | Depends on | Size |
|---|---|---|---|---|
| Statement registry from KAP notices (done) | BIST | `statement-registry.py` | — | M |
| Parametrize statement periods; normalize the latest KAP period automatically; keep versions | BIST | `history.py`, `kap-summary.py`, `scorecard.py`, new workflow step | registry | L |
| Statement vintages (append-only, per period and notice) | BIST, ABD | registry + new store | registry | M |
| SEC Form 4 / 13F activation and validation | ABD | `insiders.py`, `institutions.py` | owner sets `SEC_USER_AGENT` | M |
| Cross-source validation report (KAP vs İş Yatırım; SEC Company Facts vs Yahoo) | both | `validate.py`, new `validation-report.json` | — | L |
| Health: status vocabulary, not-run ≠ ok (ABD done), confidence dimensions | both | `health.py` | — | M |
| Financial calculation tests (ratios, TTM, F/Z/M scores, edge cases) | both | `tests/financial/` | — | M |

## Milestone 2 — quantitative correctness
Point-in-time statements (BIST done), historical share counts from capital
events, historical index membership where a free source exists (else label
survivorship), execution model (`execution.py`: next-session fills, cost
scenarios, ADV participation), BH-FDR and HAC errors, chronological
train/validation/test and walk-forward, indicator prefix-invariance test on
every signal, raw vs winsorized event studies, ABD missing-return handling and
out-of-sample pairs.

## Milestone 3 — architecture and performance
Split `data.json` (company index < 750 KB) and lazy-load `analyses.json` per
company (ABD `co/<SYMBOL>.json` pattern); versioned service-worker caches;
frontend smoke tests in CI; shared design tokens across both sites.

## Milestones 4–5
DCF / reverse DCF (sector-aware), strategy builder (JSON rules, no user code),
unified multi-currency portfolio, behavioral/event-study lab, macro scenarios.
Start only after Milestones 1–2 hold.
