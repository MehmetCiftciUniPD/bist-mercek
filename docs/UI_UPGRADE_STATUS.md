# Mercek UI 2.0: status

Owner brief of 2026-12-21 ("MERCEK UI 2.0"). This file is the checklist: what was there before, what each round
added, and what is blocked. Status words: **Önceden vardı** (already implemented), **Kısmen** (partially),
**Eksik** (missing), **Yeniden tasarım** (requires redesign), **Veri yok** (blocked by data availability).
A row says *released* only after `research/release.sh` and *live* only after a check on the published site.

Audit baseline: commit e8a21bed plus the uncommitted chart v2 work (intraday intervals, drawing styles), screenshots
at 1920/1440/1024/390 px of the local build (no console errors).

## Audit (2026-12-21; statuses corrected 2026-12-22)

### 3. Workspace
| Requirement | Status | Notes |
|---|---|---|
| Sidebar, screener, company panel split | Önceden vardı | `.app` grid + `.desk` (11fr/10fr from 1180 px). |
| Collapsible / icon-only sidebar | Round 1 | |
| Resizable panels, draggable splitter, keyboard, double-click reset, remembered | Round 1 | |
| Screener mode (table full width) | Kısmen | Container queries (`cq1`–`cq9`) already add columns as the table widens; no mode to give it the width. |
| Focus mode, previous/next company, return to the same list state | Round 1 | Below 1180 px the file already opens full screen with a back button. |
| State kept across modes (filters, search, sort, scroll, tab, chart) | Kısmen | Filters, sort, tab and chart settings live in `state` / localStorage; register scroll is not restored. |
| Versioned, namespaced preferences | Kısmen | Keys are `mercek.*` but not versioned. |

### 4. Market overview
| Requirement | Status | Notes |
|---|---|---|
| XU100, USD/TRY, EUR/TRY, gold | Round 2 | Market strip above the list (weekly closes, `benchmarks.json`). |
| BIST 30, banks, industrials | Round 2 | `price-history.py` collects XU030.IS, XBANK.IS, XUSIN.IS (optional series); on the site after the next Saturday run. |
| Brent, VIX, US 10-year | Round 2 | BZ=F, ^VIX (week-on-week limit 4×), ^TNX (yield, change in basis points); weekly. |
| Sparkline, timestamp, freshness, source per instrument | Round 2 | 26-week line, week of the close, 'eski' after 10 days, source and symbol in the title. Weekly, never called real-time. |
| Breadth (up / down / unchanged / no observation) | Round 2 | Bar and counts over every company's main share; basis (delayed price or last close) stated. |
| Buybacks, insiders, broker calls, custody, factor, data health metrics, clickable | Önceden vardı | `facts` buttons open the filtered view. |

### 5. Screener
| Requirement | Status | Notes |
|---|---|---|
| Ticker, name, sector, price, daily, market cap, P/E, P/B, drawdown, USD 1y, trend, F-score, revenue, net income, spark, last period | Önceden vardı | Column set fixed; shown by width. |
| Weekly / monthly / YTD returns | Round 3 | Columns in Teknik analiz and the chooser. |
| Relative return vs BIST 100 | Kısmen | `perf.rel` (1y) exists. |
| 52-week range | Kısmen | `hi52` only; no 52-week low in data.json. |
| Volume, relative volume | Veri yok | Not in data.json (smc files have volume; would need a collector field). |
| EV/EBITDA, ROIC, net debt/EBITDA, FCF yield | Kısmen | Some in the score card (co/ files), not per row; must come from validated calculations only. |
| Quality / valuation / momentum / risk scores, data confidence | Round 3 (scores) | Factor scores, volatility, beta, drawdown as columns; data confidence not yet a column. |
| Analyst upside | Kısmen | Broker calls exist for a subset. |
| Company logo | Veri yok | No permitted logo source chosen; ticker fallback only. |
| Configurable columns, order, widths, presets, multi-sort, density | Round 3 (columns, order, presets) | Widths, multi-sort and density not done. |
| Price sparklines | Kısmen | Net-income spark only. |
| Virtualised table | Eksik (ölçüldü) | 607 rows render and sort in 50–90 ms; not needed for the budget (Round 12). |

### 6. Company research
| Requirement | Status | Notes |
|---|---|---|
| Header: ticker, name, sector, price, change, market cap, watchlist, compare | Önceden vardı | |
| Price alert, focus control, sticky header, last update | Kısmen | Alerts exist inside Özet; no sticky header or focus button. |
| Research snapshot (quality, valuation, momentum, risk, catalysts, confidence) | Round 11 | `snapshot.js` above the chart; figures the file holds, links to tabs. |
| Technical chart: candles D/W/M, ranges, line, volume, log, %, indicators, drawings, crosshair, fullscreen, saved prefs, resize | Önceden vardı | Chart v2 adds intraday 15dk–4sa, 3Ay, Yıl and drawing styles. |
| Benchmark comparison, statement and corporate-action markers, SMC overlay on the chart | Kısmen: KAP marks on the chart; no benchmark line or SMC overlay | Data exist (KAP dates, splits, SMC zones). |
| Financial overview charts, annual / quarterly / TTM | Kısmen | Statement tables and small charts exist; TMS 29 noted. |
| Research tabs without wrapping, grouped, overflow | Yeniden tasarım | Tabs wrap to a second line at 1440 / 1920 px. |
| "Veri ve Metodoloji" section | Kısmen | Source notes are inline. |

### 7–10
| Requirement | Status | Notes |
|---|---|---|
| Sector heatmap | Done | Table heatmap and market map (`heatmap.js`). |
| Command palette Ctrl+K | Round 3 of the phases (`palette.js`) | `/` focuses search; `?` shows shortcuts. |
| Comparison 2–5 companies | Kısmen | Up to 3 companies. |
| Benim Ekranım | Eksik | Watchlist and portfolio lab exist separately. |

### 11–13
| Requirement | Status | Notes |
|---|---|---|
| Carbon tokens, Plex Sans / Mono, tabular figures, light and dark | Önceden vardı | |
| Mercek palette (#0B0F14 …) | Done 2026-12-22 | Calm navy-black dark theme (#0e131b / #151c27), muted green and red. |
| Logo, favicon, app icon | Kısmen | `icon.svg`, PNG icons and manifest exist. |
| Mobile bottom nav | Kısmen | Hisseler, Akış, Haftalık, Faktörler, Menü (brief asks Piyasa, İzleme, Ara, Portföy, Menü). |
| Bottom-sheet filters, sticky company header on phone | Kısmen | Filter panel is a side sheet. |
| Performance budget measured | Round 1, Round 12 | LCP 0.8–1.6 s, CLS ≈ 0.01, sort 50–90 ms live. |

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

### Round 2 (2026-12-21): Phase 2 market strip, layout shift
- Market strip (`site/static/marketstrip.js`, Node test `marketstrip.test.cjs`) above the list: BIST 100, BIST 30,
  Banka, Sınai, USD/TRY, EUR/TRY, gold, Brent, VIX, US 10y. Each: last weekly close, change from the week before (basis
  points for the yield; none across a gap of more than two weeks), 26-week line, the close's week, Yahoo symbol, an
  'eski' mark after 10 days. A series that has not arrived is named in the note, not filled. The delayed BIST 100
  level (live.json) is shown under it, labelled delayed, only when newer than the weekly close.
- Breadth bar: up / unchanged / down / no observation over the 607 companies' main shares, from the delayed price when
  there is one, else the last close's daily return; the basis is printed. (`daily-summary.json` counts tickers, so its
  numbers differ.) The header's small index line hides on the list, where the strip repeats it.
- Collector: `price-history.py` adds six optional benchmark series; a per-series week-on-week limit (VIX 4×, others 2×).
  They reach the site after the next Saturday run (the strip shows the four existing series until then).
- Reviews: design (colour only on share indices, arrows elsewhere; sparkline with start level and last point; lead
  cell; 'eski' tag; scroll fade and snap; shorter note, details in titles) and data (the list can never stay hidden,
  a failing optional series cannot block the required ones, the chart's reserved height is always released, breadth
  follows the list's own daily-change rule, "Gözlem yok" instead of "Fiyatı yok").
- Layout shift: the list block is laid out but not drawn (`data-boot`, visibility) until the list and the strip have
  rendered, and the chart box keeps its height while it loads (`#proBox.hold`). Measured the same way as Round 1:

  | Page | CLS before | CLS after | LCP local before | after |
  |---|---|---|---|---|
  | List 1440 | 0.116 | 0.004 | 804 ms | 524 ms |
  | THYAO 1440 | 0.178 | 0.004 | 764 ms | 600 ms |
  | List 390 | 0.099 | 0.001 | 300 ms | 276 ms |

- Released 20261221-071054 (undo: `bash research/rollback.sh 20261221-071054`); live smoke with axe passed. Live, three
  runs each (Playwright, Chromium, from this container): CLS list 1440 0.151 → 0.005, THYAO 0.229 → 0.004, list 390
  0.097 → 0.000; LCP list 1440 992–1772 ms (before 1604), THYAO 1328–1708 ms (before 952, one run), list 390
  664–836 ms (before 596). All under 2.5 s; THYAO may have lost a few hundred ms because the file is drawn with the
  list, not before it. Live DOM is about 42,000 elements (the tape and delayed prices); virtualisation stays Phase 5.
  The six new series appear after the next Saturday run (until then the strip names them as not yet arrived).

- Sticky company line (after the release): once the file's header has scrolled away, the sticky tab bar starts with
  the code, price, change and what the price is ("gecikmeli 14:32" or "18.12 kapanışı"); `Workspace.idLine`, tested.

- Released 20261221-074128 (sticky company line; undo `bash research/rollback.sh 20261221-074128`); live smoke passed.

### Round 3 (2026-12-21): Phase 3 column views
- `site/static/columns.js` (test `columns.test.cjs`): presets Genel bakış (the list as before), Temel analiz,
  Teknik analiz, Değerleme, Büyüme, Risk, Kurumsal hareketler, Temettü, and "Benim görünümüm" (tick and order
  columns; stored in this browser, `mercek.cols.v1`, validated on read). Each column has a description (header
  title and chooser). The narrow Terminal list shows the first four columns whole; Tablo shows all.
- Only existing fields; formulas are the comparison table's. New: 1 hafta / 1 ay / Yılbaşı, 1 yıl TL and vs BIST 100,
  SMC zone, ROE, equity/assets, net debt/equity, net debt/EBITDA, Altman Z'', growth of revenue and net profit
  (December 2025 vs a year before, both positive, nominal TL) and 5-year revenue CAGR, factor scores, İş Yatırım and
  consensus upside, volatility, beta, 3-year drawdown, traded value, insider net, foreign share and its weekly change,
  last cash dividend in the 120-day KAP window and its ratio to today's price (empty after a split or bonus; "not a
  yearly yield"). A missing input leaves the cell empty; empty cells sort last.
- Review fixes: the split check compared a day number with a date (never applied) and is fixed for the list and,
  before this round already wrong, the file's dividend ratio and İş Yatırım upside; a preset sorts by its lead
  column (multiples lowest first) and never by an unlisted column; chooser anchored right, phone sheet with a close
  button and 40 px buttons; dividend wording names the 120-day window.
- Released 20261221-081147 (column views; undo `bash research/rollback.sh 20261221-081147`); live smoke passed,
  sw.js serves `bilanco-v16`, `columns.js` 200.

### Round 4 (2026-12-21): command palette
- `site/static/palette.js` (test `palette.test.cjs`): Ctrl/⌘+K, or the "Ctrl K" header button (desktop), opens one
  field for companies (code, short name, other codes, legal name), sections, column views, filters (choosing an
  active filter turns it off) and commands (theme, Terminal / Tablo, filter panel, clear filters, shortcuts, ABD,
  Kripto, Eğitim). Ranking: exact code, code prefix, name prefix, word prefix, keywords, substring; Turkish letters
  folded (is → İş). Combobox + listbox with `aria-activedescendant`; ↑/↓, Enter, Esc, backdrop click. Nothing is
  stored. Listed in the shortcuts dialog; smoke test opens THYAO and the Risk view from it and checks that Esc
  closes only the palette. Design review: page links are "Sayfa", short hints wrap under the label on phones, kind
  labels in sentence case, the no-match line repeats the query.
- Price line column "52 hafta" (`pspk`, in Teknik analiz and the chooser): weekly closes from `prices/<code>.json`
  after a price break, last 52 weeks, positive closes only, nothing filled in (`Columns.priceLine`, tested). Fetched
  only when a row comes within 300 px of the screen (IntersectionObserver) and kept for the session; hidden cells
  (phones) fetch nothing. Faded with "Seri güncel değil" when the last close is over 21 days old.
- Released 20261221-084449 (palette, price line; undo `bash research/rollback.sh 20261221-084449`); live smoke passed
  (opens THYAO and the Risk view from the palette, price lines load), sw.js `bilanco-v17`, `palette.js` 200.

### Round 5 (2026-12-21): market map
- `site/static/heatmap.js` (test `heatmap.test.cjs`): squarified treemap (Bruls, Huizing, van Wijk 2000) at the top
  of Sektörler. Area = market value (`mc`), grouped by sector; colour = change for Günlük / 1 hafta / 1 ay / Yılbaşı,
  clipped at ±5 / 10 / 20 / 60 % (stated in the legend). The day's change follows the list's rule (delayed price or
  the close; without live.json the last close); week, month and year to date are İş Yatırım's closes. A missing
  change is hatched and counted ("Veri yok"), never zero; a company without a market value is left out and counted.
  Click opens the company. The map is aria-hidden; a hidden sentence points to the sector table and the list.
  Design review: dark tint capped at 50% (text ≥ 4.5:1), a code is shown only when it fits, a readout line under the
  map names the tile under the pointer, 44 px period buttons on touch screens. Open: sector names come from the source
  in mixed forms ("İnşaat- Taahhüt", three electricity labels); normalising them belongs in `research/`.
- Comparison up to five companies (was three); a sixth replaces the first. Series colours are Carbon categorical
  (`--k1`…`--k5`, no green or red, which mean up and down on this site).
- Released 20261221-091011 (market map, five-way comparison; undo `bash research/rollback.sh 20261221-091011`); live smoke
  passed after Pages caught up (first run hit the previous build), sw.js `bilanco-v18`.

### Round 6 (2026-12-21): Veri ve yöntem
- `site/static/provenance.js` (test `provenance.test.cjs`): a closed fold at the end of Özet lists each block of the
  file with its source (https links only), date and limit: close and multiples (İş Yatırım, time fetched), delayed
  price (Yahoo, not an official close), latest statement (KAP notice, used from the next day), statement history,
  KAP period summary, data confidence (not an investment score), broker views, institutional custody (OCR),
  fund holdings (estimated lots), company list (KAP Pazarlar); a row without a named source is left out. Links the
  method document. Design review applied (count in the summary, 44 px summary, dates on their own line on phones,
  the fund source's own date string moved to the note).
- Released 20261221-093711 (Veri ve yöntem; undo `bash research/rollback.sh 20261221-093711`); live smoke passed,
  sw.js `bilanco-v19`.

### Round 7 (2026-12-21): chart event marks
- `ProChart.placeMarks` (tested in `prochart.test.cjs`) and a price-pane indicator without lines (`MERCEK_MARKS`):
  F = a statement's first KAP publication (`r.rep.recent`), B = latest split or bonus day (`r.spl`), T = cash
  dividend decision (`ev_dividends`). Daily and intraday bars: first bar on or after the day (an evening notice shows
  on the next session); weekly and monthly: the bar whose period holds the day; outside the bars: not shown. Hover
  shows the text in the chart tooltip; the footnote lists the letters. Stored drawings and the indicator menu are
  untouched (it is not an overlay and not in the menu). Design review: solid borders, 30 px room above the time axis,
  tooltip text without the repeated kind.

### Round 8 (2026-12-21): phone bottom navigation
- Phones: Piyasa (list), İzleme (watchlist), Ara (command palette), Portföy (Portföy Lab), Menü; Akış, Haftalık and
  Faktörler stay in the menu. The palette has a "Kapat" button on touch and narrow screens and leaves out
  desktop-only commands (Terminal / Tablo, keyboard shortcuts) there.
- Released 20261221-100654 (chart marks, phone navigation; undo `bash research/rollback.sh 20261221-100654`); live
  smoke passed (THYAO marks, phone Ara opens and closes the palette), sw.js `bilanco-v20`.

### Round 9 (2026-12-21): Benim ekranım
- `site/static/screens.js` (test `screens.test.cjs`): "Ekranı kaydet" (was "Filtreleri kaydet", which needed a filter)
  stores filters, sector, column view and sort together in this browser (`mercek.screens`, newest eight, an identical
  screen replaces itself), named after what it holds ("Temettü · Bankacılık"). Restoring checks each part against
  what exists now: unknown filters dropped, a sector that is gone or a sort column not in the view is not applied.
  Filter sets saved before this round still restore their filters.
- Released 20261221-102401 (Benim ekranım; undo `bash research/rollback.sh 20261221-102401`); live smoke passed.

### Round 10 (2026-12-21): data review fixes (dogrulayici)
- Chart marks were up to a week (weekly line, stamped on Fridays) or a month early, and evening KAP notices (most of
  them: 1,199 of 1,294 statement notices after 18:10) sat on the bar whose close came before them. Now: a notice at or
  after 18:00 or on a weekend counts from the next weekday; weekly / monthly bars are matched by calendar period;
  intraday bars by minute. Tests cover Friday- and Monday-stamped weeks, month-end stamps, evening and pre-open notices.
- F marks use the first publication per period (`rep.first`, `site.first_filings`, pytest); re-filings no longer
  draw duplicate boxes (42 rows had them). T is "Kâr payı bildirimi" with an amount, corrections left out. B no
  longer says "fiyatlar düzeltilmiş" where the weekly series has an unadjusted jump at the split (6 companies).
- Veri ve yöntem: the statement date is the latest notice (may be a correction); the next-day rule is stated as the
  backtest rule. Broker row shows when the views were fetched, not a view date. Delayed price note says it is
  refreshed a few times a day. Market map legend counts the companies on the close basis when delayed prices exist.
- Open from the review: the weekly line is not cut at a break (the B mark and the return table state the jump); the
  52-week price line spaces points by index, so a missing week is not shown as a gap.
- Released 20261221-104604 (undo `bash research/rollback.sh 20261221-104604`); live smoke passed, sw.js `bilanco-v22`,
  606 live rows carry `rep.first`.

### Round 11 (2026-12-21): company file, research snapshot
- Design review of the company file (THYAO, ASELS, GARAN at 1440 / 1920 / 390 px, both themes). Applied:
  - `site/static/snapshot.js` (test `snapshot.test.cjs`): "Araştırma özeti" above the chart, six lines (Kalite,
    Değerleme, Momentum, Risk, Gündem, Veri güveni) from figures the file already holds: F-score, ROE, P/E and P/B
    with sector medians (positive values, at least five companies), 1-year and relative returns, distance from the
    52-week high, volatility, beta, 3-year drawdown, Altman Z″ with its zone, net debt/equity, first publication of
    the latest statement, dividend notice, buybacks, İş Yatırım view, data confidence. Quant factor ranks are shown as
    ranks in today's list. Missing inputs are left out; an empty line says "veri yok"; each line links to its tab.
  - Header: the daily change beside the price also without live.json (close-to-close, `r.rt`); zero is neutral, not
    ▲. Year-to-date is signed and coloured. Phone: price on its own row, the other four in a 2×2 grid.
  - Price alert moved after the analysis (before Veri ve yöntem). Statement charts at least 240 px wide.
  - The selected research tab is scrolled into view in its bar on phones.
  - The 52-week price line in the list now places closes by date and breaks at a missing week (none today).
- Not applied: removing "Fiyat, son 5 yıl" (it carries the TL / dollar / BIST 100 views the technical chart lacks);
  AI text number format (belongs in `research/ai-analyses.py`); colour of the chart line (library theme).
- Released 20261221-123149 (undo `bash research/rollback.sh 20261221-123149`). The live smoke then failed one check:
  with the snapshot above it, THYAO's chart sat below the fold and was not built until scrolled to. Cause: the
  chart's IntersectionObserver used the viewport as root, so its 600 px head start never reached inside the file
  pane, which scrolls on its own. Fixed by observing within the pane (sw.js `bilanco-v24`).
- Released 20261221-125005 (undo `bash research/rollback.sh 20261221-125005`); live smoke with axe passed.

### Round 12 (2026-12-21): Phase 5 performance pass
- Live, before (published build 20261221-125005, Playwright Chromium, two runs): list at 1440 px LCP 1.40–1.64 s,
  CLS 0.009; company file LCP 1.42–1.54 s; phone list LCP 0.76–0.89 s, CLS 0.011; sorting 607 rows 46–86 ms (INP
  proxy). All within the budget (LCP < 2.5 s, INP < 200 ms, CLS < 0.1). The page held 43,500 elements: the list
  26,200 (607 rows × 42), the open company file 15,800, of which 13,800 were the hidden Smart money tab's SVG chart.
- The Smart money tab is now drawn the first time it is opened (smoke test: not drawn before, drawn after).
- List virtualisation not done: the list renders in 50–90 ms and stays searchable with the browser's find; revisit
  if the universe grows or a slower device fails the INP budget.
- Released 20261221-130902 (undo `bash research/rollback.sh 20261221-130902`); live smoke with axe passed. Live after:
  29,700 elements (was 43,500), LCP 0.95–1.53 s, CLS 0.009–0.011, sort 51–62 ms.

### Round 13 (2026-12-21): data items from the review
- Sector names: checked, not merged. The three electricity labels are distinct İş Yatırım industries (generation 29,
  equipment and installation 18, distribution 6); merging them would change the source's classification, which the
  sector filter, sector medians and the sector-neutral factor rank use. Only spelling differs at the source
  ("İnşaat- Taahhüt", "Perakande - Ticaret"); left as published so saved screens and filters keep matching.
- AI analyses (`research/ai-analyses.py`): figures go to the model in Turkish format (975.710,7) with a rule to write
  them so; test in `tests/test_ai_refresh.py`. Existing texts change as each company is re-analysed (new period).
  The live analysis prompt in page.html already used Turkish formatting.
- Released 20261221-152254 (undo `bash research/rollback.sh 20261221-152254`); live smoke with axe passed.

### Round 14 (2026-12-21): keyboard pass, price block kept
- Keyboard (Playwright, Tab through the company file and the list at 1440 px): every stop has a visible focus ring
  and a name, except the chart library's focusable canvas holder, which had neither (an inline outline hid the
  ring). Now named ("THYAO fiyat grafiği; açıklaması grafiğin altında", role img) and the ring shows (prochart.js).
- "Fiyat, son 5 yıl" kept: on the published site it opens on today's 5-minute session bars from the delayed feed,
  draws the user's alert levels and has dollar and BIST 100 views, none of which the technical chart has. It only
  looked like a duplicate in a local build without live.json.
- Checked live: the market strip still has 4 series (the six added ones come with the Saturday price-history run;
  the change shipped after the last one). intraday/THYAO.json is 404 until the close run writes it.
- Released 20261221-200005 (sw v26); rollback `bash research/rollback.sh 20261221-200005`. The close run then wrote
  intraday/THYAO.json: live, 1G opens on 15-minute bars of today's session and 1sa/15dk are offered.
- The live smoke failed on its own "no intraday file" case once the file existed: the service worker fetched it, and
  a worker's fetch skips Playwright's page.route. The smoke pages now block service workers (as its other context
  already did); live smoke passed after that.
- Seen live, open: the 1G footer shows the intraday file's span (28.09–21.12) rather than the visible session, and
  the first time label on the left edge is clipped.

### Round 15 (2026-12-21): chart footer dates
- Chart line colour: no change needed. The chart already takes the theme's accent (`proColors` reads `--accent`,
  Carbon blue in both themes); the "amber accent" note dated from the earlier palette.
- The footer under the chart showed the span of the loaded series (1G read 28.09–21.12, the whole 60-day 15-minute
  file). It now shows the dates on screen and follows scrolling and zooming (`spanText`, prochart.js; one update per
  frame; one intraday session shows its first and last bar time). 1G keeps the previous session's last bars at the
  left edge, so it reads 18.12.2026 – 21.12.2026: what is drawn. Tests in prochart.test.cjs. sw v27.
- The clipped label at the left edge is the library's day tick ("21.12") drawn at the pane border; left as is.
- Released 20261221-203959 (sw v27); live smoke passed; footer checked live at 1440 and 390 px (Tümü, 1Y, 5G, 1G,
  wheel zoom), no page errors. Rollback `bash research/rollback.sh 20261221-203959`.

### Round 16 (2026-12-21/22): screen-reader pass
Checked with Chromium's accessibility tree (Playwright aria snapshots); NVDA / VoiceOver are not available here, so
wording on a real reader is still to be heard.
- Command palette: the result count is announced in a polite status line ("3 sonuç", "Eşleşme yok"); options are
  named with pauses ("THYAO, Türk Hava Yolları, Havayolları ve Hizm., Şirket") instead of one run-on string.
- Market map: the hidden note now says what the tiles show: how many companies rose, fell, were unchanged or have no
  change, and the five largest by market value with their change (`Heatmap.summary`, tested; missing stays "veri yok").
- Company heading: named by the code alone (it read "İzleme listesine ekle veya çıkar THYAO"); the star is a toggle
  named per company ("THYAO izleme listesinde", pressed or not), in the list too.
- Daily change: the ▲/▼ arrow is hidden from readers and a "+" / "−" is read instead.
- Research snapshot: a hidden "; " between items so a reader pauses (they ran together).
- Chart: the interval and indicator menus are named ("Tüm mum aralıkları", "Göstergeler, 1 açık"; the interval
  button says the current one, "Mum aralığı: Aylık mum").
- Tests: heatmap.test (summary), snapshot.test (pause markup), smoke (palette count). sw v28.
- Released 20261221-213044; live smoke passed; names re-read live. Rollback `bash research/rollback.sh 20261221-213044`.

### Next, in order
1. Hear the snapshot, palette and map on NVDA or VoiceOver (owner's device), adjust wording if needed.
2. After the Saturday price-history run: the six new benchmark series in the strip (intraday 1sa / 15dk verified live 21.12).
