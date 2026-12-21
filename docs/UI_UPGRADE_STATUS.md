# Mercek UI 2.0: status

Owner brief of 2026-12-21 ("MERCEK UI 2.0"). This file is the checklist: what was there before, what each round
added, and what is blocked. Status words: **Önceden vardı** (already implemented), **Kısmen** (partially),
**Eksik** (missing), **Yeniden tasarım** (requires redesign), **Veri yok** (blocked by data availability).
A row says *released* only after `research/release.sh` and *live* only after a check on the published site.

Audit baseline: commit e8a21bed plus the uncommitted chart v2 work (intraday intervals, drawing styles), screenshots
at 1920/1440/1024/390 px of the local build (no console errors).

## Audit (2026-12-21)

### 3. Workspace
| Requirement | Status | Notes |
|---|---|---|
| Sidebar, screener, company panel split | Önceden vardı | `.app` grid + `.desk` (11fr/10fr from 1180 px). |
| Collapsible / icon-only sidebar | Eksik | |
| Resizable panels, draggable splitter, keyboard, double-click reset, remembered | Eksik | |
| Screener mode (table full width) | Kısmen | Container queries (`cq1`–`cq9`) already add columns as the table widens; no mode to give it the width. |
| Focus mode, previous/next company, return to the same list state | Eksik | Below 1180 px the file already opens full screen with a back button. |
| State kept across modes (filters, search, sort, scroll, tab, chart) | Kısmen | Filters, sort, tab and chart settings live in `state` / localStorage; register scroll is not restored. |
| Versioned, namespaced preferences | Kısmen | Keys are `mercek.*` but not versioned. |

### 4. Market overview
| Requirement | Status | Notes |
|---|---|---|
| XU100, USD/TRY, EUR/TRY, gold | Kısmen | Weekly closes in `benchmarks.json` (Yahoo); the bar shows XU100, USD/TRY, gold; EUR/TRY unused. |
| BIST 30, banks, industrials | Veri yok | Not collected yet; Yahoo has XU030.IS, XBANK.IS, XUSIN.IS (collector change needed). |
| Brent, VIX, US 10-year | Kısmen | FRED series exist for the scenario card (weekly); not in the bar. |
| Sparkline, timestamp, freshness, source per instrument | Eksik | |
| Breadth (up / down / unchanged / no observation) | Kısmen | `facts` shows up/down; unchanged and no-observation counts missing. |
| Buybacks, insiders, broker calls, custody, factor, data health metrics, clickable | Önceden vardı | `facts` buttons open the filtered view. |

### 5. Screener
| Requirement | Status | Notes |
|---|---|---|
| Ticker, name, sector, price, daily, market cap, P/E, P/B, drawdown, USD 1y, trend, F-score, revenue, net income, spark, last period | Önceden vardı | Column set fixed; shown by width. |
| Weekly / monthly / YTD returns | Kısmen | In the data (`wk`, `mo`, `ytd`), not as columns. |
| Relative return vs BIST 100 | Kısmen | `perf.rel` (1y) exists. |
| 52-week range | Kısmen | `hi52` only; no 52-week low in data.json. |
| Volume, relative volume | Veri yok | Not in data.json (smc files have volume; would need a collector field). |
| EV/EBITDA, ROIC, net debt/EBITDA, FCF yield | Kısmen | Some in the score card (co/ files), not per row; must come from validated calculations only. |
| Quality / valuation / momentum / risk scores, data confidence | Kısmen | Score card, factor scores and `dc` exist; not as list columns. |
| Analyst upside | Kısmen | Broker calls exist for a subset. |
| Company logo | Veri yok | No permitted logo source chosen; ticker fallback only. |
| Configurable columns, order, widths, presets, multi-sort, density | Eksik | Saved filters exist ("Filtreleri kaydet"); column presets do not. |
| Price sparklines | Kısmen | Net-income spark only. |
| Virtualised table | Eksik | 607 rows render in full (acceptable now; measure). |

### 6. Company research
| Requirement | Status | Notes |
|---|---|---|
| Header: ticker, name, sector, price, change, market cap, watchlist, compare | Önceden vardı | |
| Price alert, focus control, sticky header, last update | Kısmen | Alerts exist inside Özet; no sticky header or focus button. |
| Research snapshot (quality, valuation, momentum, risk, catalysts, confidence) | Kısmen | Pieces spread over tabs. |
| Technical chart: candles D/W/M, ranges, line, volume, log, %, indicators, drawings, crosshair, fullscreen, saved prefs, resize | Önceden vardı | Chart v2 adds intraday 15dk–4sa, 3Ay, Yıl and drawing styles. |
| Benchmark comparison, statement and corporate-action markers, SMC overlay on the chart | Eksik | Data exist (KAP dates, splits, SMC zones). |
| Financial overview charts, annual / quarterly / TTM | Kısmen | Statement tables and small charts exist; TMS 29 noted. |
| Research tabs without wrapping, grouped, overflow | Yeniden tasarım | Tabs wrap to a second line at 1440 / 1920 px. |
| "Veri ve Metodoloji" section | Kısmen | Source notes are inline. |

### 7–10
| Requirement | Status | Notes |
|---|---|---|
| Sector heatmap | Kısmen | Sector table heatmap (`.heatmap`) exists; no treemap. |
| Command palette Ctrl+K | Eksik | `/` focuses search; `?` shows shortcuts. |
| Comparison 2–5 companies | Kısmen | Up to 3 companies. |
| Benim Ekranım | Eksik | Watchlist and portfolio lab exist separately. |

### 11–13
| Requirement | Status | Notes |
|---|---|---|
| Carbon tokens, Plex Sans / Mono, tabular figures, light and dark | Önceden vardı | |
| Mercek palette (#0B0F14 …) | Eksik | Current dark is Carbon Gray 100. |
| Logo, favicon, app icon | Kısmen | `icon.svg`, PNG icons and manifest exist. |
| Mobile bottom nav | Kısmen | Hisseler, Akış, Haftalık, Faktörler, Menü (brief asks Piyasa, İzleme, Ara, Portföy, Menü). |
| Bottom-sheet filters, sticky company header on phone | Kısmen | Filter panel is a side sheet. |
| Performance budget measured | Eksik | |

## Rounds

### Round 1 (2026-12-21): chart v2 + Phase 1 workspace
Released 20261221-062156 (undo: `bash research/rollback.sh 20261221-062156`); live smoke with axe passed at 1440
and 390 px. Live smc files now hold the full daily history (THYAO 5,626 bars from 2005). Intraday files appear
after the first CI smc run (Monday's close duty); until then the intraday intervals are disabled with a reason.
- Found while testing: the log scale button never changed the axis (KLineChart 10 ignores `setPaneOptions`
  axis names); fixed with `overrideYAxis`. A whole history that grew 20-fold now opens on the log scale.
- Chart v2 (separate owner request, same release): intraday 15dk, 30dk, 1sa, 2sa, 4sa (Yahoo bars, checked against
  the official close; files appear after the first CI run); 3Ay and Yıl candles; 1G / 5G ranges; TradingView-style
  drawing handles and a compact edit bar; phone pencil button; small price chart 250 sessions (was 130).
- `site/static/workspace.js` (+ `tests/frontend/workspace.test.cjs`): Terminal / Tablo / Odak modes (from 1180 px),
  preferences in `mercek.ui.v1` (Odak is never restored; a `#CODE` address in Tablo opens Odak).
  - Tablo: the list takes the width; columns now follow the list's own width from 1180 px (container query), so
    Tablo shows 12 columns at 1440 px instead of 5.
  - Odak: one company on the width, bar with "← Listeye dön", `CODE · n / N`, previous / next in the list's order;
    Escape returns with the list's scroll position; the technical chart grows with the window height.
  - Splitter between list and file: drag, arrow / Page / Home / End / Enter keys (WAI-ARIA separator), double-click
    resets to the old 11:10 split.
  - Sidebar folds to an icon rail (52 px) with a line icon per section; labels stay as accessible names and tooltips.
  - Research tabs on one line, grouped by separators, fade when more tabs are off to the right.
- Measurements (Playwright, Chromium, local static server; live = production before this round):

  | Page | LCP live | LCP local | CLS live | CLS local | sort click |
  |---|---|---|---|---|---|
  | List 1440 | 1604 ms | 804 ms | 0.151 | 0.116 | 55 / 51 ms |
  | THYAO 1440 | 952 ms | 764 ms | 0.229 | 0.178 | 53 / 50 ms |
  | List 390 | 596 ms | 300 ms | 0.097 | 0.099 | 46 / 48 ms |

  Local LCP has no network latency, so only CLS and the click are comparable; CLS is above the 0.1 target on desktop
  before and after (late data files re-render the list and the file): a Phase 5 item. The list renders all 607 rows
  (~25,600 elements); virtualisation is a Phase 5 item.

### Next, in order
1. Phase 2: market strip (add XU030, XBANK, XUSIN, Brent, VIX, US 10y to `benchmarks.py`; sparkline, date, source per
   instrument), breadth bar with unchanged / no-observation counts, sticky compact company header with last update.
2. Phase 3: column chooser and presets (Genel Bakış … Temettü) over existing fields only; weekly / monthly / YTD
   columns (`wk`, `mo`, `ytd` exist); price sparklines from `prices/` on visible rows only; command palette (Ctrl+K).
3. Phase 3: treemap heatmap (market-cap weighted, percentile colour clip stated on the page).
4. Phase 4: comparison up to five companies; "Veri ve Metodoloji" fold; chart markers (KAP statement dates, splits).
5. Phase 5: CLS fix, list virtualisation, phone bottom nav (Piyasa, İzleme, Ara, Portföy, Menü), Mercek palette.
