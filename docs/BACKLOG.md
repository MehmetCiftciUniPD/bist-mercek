# Site backlog

Worked by the `site-gelistir` skill, one item per round, top first.
`- [ ]` open · `- [~]` in progress · `- [x]` done (date).

## Sıradaki

- [x] (2026-12-23) Market strip and top bar: daily change (günlük) instead of the weekly one wherever the scanner has
      a quote (XU100, XU030, XBANK, USD/TRY, EUR/TRY, altın, Brent (TVC:UKOIL), VIX); Sınai and ABD 10Y stay weekly
      and say so. Cell titles and the strip note state the basis and the source; sparkline unchanged (26 weeks).
- [x] (2026-12-23) Live price agent, review: quotes were stamped with the receive moment, every poll (20 s) rebuilt the open
      company file and restarted the ticker, and the 5-minute day chart vanished; fixed, `live-update.cjs` in the smoke test.
- [x] (2026-12-23) Live price agent (`site/static/live-agent.js`, test `live-agent.test.cjs`): the page POSTs one
      request to TradingView's scanner for every share + XU100, polls every 20 s in session / 3 min out of it,
      checks each quote against the ±10% limit band like `live.py`, falls back to `live.json`, and the stamp and
      "Veri ve yöntem" say the source and the ~15 min delay (free BIST data is never real-time). Same-day quotes
      are stamped at receive time; other days keep the bar day. METHODOLOGY §9.

Audit of the live sites and published data, 2026-12-22 (owner: "eksikleri belirle"), in order:

- [x] (2026-12-22) A1 Statements, KRDMD: İş Yatırım's company card carries only the D class's share of the company (780.2 of
      1,140 mn shares = 0.6844; every 2026/9 item is x0.684 of KAP). The file shows them as the company's figures, and
      the market value covers class D only. Ratios are unaffected. `validate-sources.py` words the cause wrongly.
- [x] (2026-12-22) A2 Statements, 10 REITs (AGYO, AVGYO, EKGYO, HLGYO, KZBGY, OZGYO, PSGYO, RYGYO, SNGYO, TRGYO) and QUICK: the tables
      and scores use İş Yatırım values that differ from KAP (EKGYO 9-month net income 4,285 against 2,869 mn TL on KAP's
      own notice 1694500). Likely unconsolidated tables: every differing REIT files consolidated, all 29
      unconsolidated filers agree; not proven. KAP outranks İş Yatırım (AGENTS.md): no ratio from the wrong basis.
- [x] (2026-12-22) A3 FRED inputs come back empty in CI: lab.json `rf` is null (Portföy Lab falls back to a 0% rate) and macro-lp has
      1 shock instead of 4. `lab_data.fred` swallows the error and health has no check for it.
- [x] (2026-12-22) A4 P/E blank without a reason: 272 of 302 checked companies have a trailing loss (say "zarar"); 30 have a small
      trailing profit that İş Yatırım leaves blank.
- [x] (2026-12-22) A11 Inflation columns: İş Yatırım's 2025/12 and 2024/12 columns are inflated for every issuer (x1.2432, x1.3089) and
      were shown and compared as filed: growth 2025 about 24 points too high (DOAS +29% instead of +3.7%), DCF inflated twice, prior-year ROA and
      asset turnover of the F-score too high. Fixed with `statement_basis.py` and `kap-statements.py` (METHODOLOGY §1).
- [x] (2026-12-22) A5 Ten companies lost their one-year figures to a Yahoo bad print (`source_error`: CVKMD, DITAS, FENER, KENT, KRTEK,
      MANAS, MARTI, MRGYO, SEKFK, USAK; 51 in five years). Bridged in price-history.py with the official move of the day
      (`price_checks.bridge`), kept only when İş Yatırım's adjusted closes around it agree; the rest stay marked breaks.
- [x] (2026-12-22) A12 Backtests (quant, lab): a bridged week no longer cuts a share's history (`price_checks.trim`). Reviewed and
      corrected in the 18:21 UTC round: the first version looked at the last flag only and let two unbridged jumps back in
      (FENER 2024-12-13 -60%, HEKTS 2022-10-14 +32%); now every flag counts, with a test on the published series. Before / after on
      the same inputs: 125,353 → 132,173 weeks; Q5-Q1 spread a year (t): composite 28.8% (2.15) → 31.0% (2.32), sector-neutral 35.1%
      (2.84) → 35.7% (2.93), momentum 10.2% (1.15) → 10.7% (1.19), value 21.8% (1.89) → 21.2% (1.85), quality 8.0% (0.82) → 8.4%
      (0.86), low volatility 13.8% (0.94) → 13.1% (0.87). No conclusion changes.
- [x] (2026-12-23) Screener fields with no data: relative volume (last session ÷ mean of the 20 before, from `smc/<CODE>.json`),
      52-week low (corrected 2026-12-22: it was the minimum of all daily bars since 1999, ASELS 0.02 TL; now the lowest weekly
      close of the 52 weeks `hi52` uses), ROIC (NOPAT / invested
      capital: equity + interest-bearing debt − cash; tax from the period's own pretax and net income (corrected 2026-12-22), the
      statutory 25% where unreadable and flagged `roicTax`) and free cash flow yield as list columns
      (`research/site.py` `daily_metrics`, `research/scorecard.py` `return_on_capital`; tests `test_site_daily_metrics.py`,
      `test_scorecard_roic.py`; columns `lo52`, `rv20`, `roic`, `dc`).
- [x] (2026-12-23) Chart: BIST 100 comparison line on the price scale (`prochart.relativeLine`, indicator `BENCH` in
      `indicators.js`); weekly closes rebased to the first bar in view, missing/stale days left null. Test `prochart.test.cjs`.
- [x] (2026-12-23) Company file: 52-week range (low–high) in the quote header; "Zaman tüneli" tab merges KAP notices, insider
      trades, buybacks, statements and broker views into one dated list (`site/static/timeline.js`, test `timeline.test.cjs`).
- [x] (2026-12-23) 2027 religious holidays (Ramazan 9-11 Mar, Kurban 16-19 May, Diyanet) and 2029 NYSE closures (ICE
      calendar of 2026-12-22) added to `freshness.js` and ABD `NYSE_CLOSED`; tests in `freshness.test.cjs`.
- [x] (2026-12-23) ABD UI 2.0: research snapshot (`site/static/snapshot.js`, test) and "Veri ve yöntem" fold
      (`site/static/provenance.js`) at the top/end of Özet, as on BIST.
- [x] (2026-12-22) A6 List at 1440 px in Terminal mode: the Eğilim column is cut (553 px table in a 527 px pane).
- [x] (2026-12-22) A7 ABD on a phone: 37 px of the 680 px main menu is visible, so nine of the ten sections look absent.
- [x] (2026-12-22) A8 `risk-flags.json` (fund investigation list) is hand-made and dated 2026-11-11; health check `riskflags` (60 days) and the compile date in the file.
- [x] (2026-12-23) A9 ABD and Kripto/Eğitim have not received UI 2.0 (panels, palette, snapshot, comparison). Done 2026-12-22: same palette and typeface on every page, ABD phone menu. Done 2026-12-23: ABD research snapshot and "Veri ve yöntem" fold in Özet Done 2026-12-23 (second part): ABD command palette (Ctrl+K) and Karşılaştır tab (up to 5 companies). Third part: Kripto comparison (up to 4 coins), "Veri ve yöntem" and Ctrl+K; Eğitim Ctrl+K (KRIPTO.md, HANDOVER 2026-12-23).
- [x] (2026-12-23) A9b ABD panels (also: the menu cut its last two sections at 1600 and 1920 px), found in review 2026-12-22: levels carry a plus sign in the snapshot ("ROIC +%96,8", "Günlük VaR +%2,50", VaR is a
      loss); `earnings[0].avgMove` does not exist, so that figure never shows; sector medians there mix S&P 500 and Nasdaq while
      "Kısaca" uses the list's own; Karşılaştır paints net cash (negative net debt/EBITDA) red; the palette's "Klavye kısayolları"
      does nothing and Karşılaştır is missing from it; `sw.js` still `abd-mercek-v3`; no smoke check opens the palette or Karşılaştır.
- [x] (2026-12-22) A10 The audit table in UI_UPGRADE_STATUS.md still says "Eksik" for finished items.

- [x] (2026-12-09) Indicator lab: per-indicator chart of monthly excess (cards; data from the next full run).
- [x] (2026-12-08) Indicator lab: today's marks with the look-ahead verdict in
      the stock file (Quant tab); contrarian reading tested out of sample
      (2025–2026, does not persist); net of 0.4% round trip on the 21-day figure.
- [x] (2026-12-13) Next BIST run: health `flows` back within 14 days (week 12-04 added) and `signalstudy` ok.
- [x] (2026-12-13, run of 05:23) Next BIST run: the daily İndikatör lab step should
      run the full study (outdated() true) and publish `execution` and `fullCausality`; then
      check 2026-12-19's weekly run (step green).
- [x] (2026-12-27: the exchange's table of 22 December agrees with the dates in the file, day by day) Freshness: add the 2027 religious holidays (Ramazan and Kurban Bayramı) to
      `freshness.js` once Borsa İstanbul publishes its 2027 holiday notice; extend
      ABD `NYSE_CLOSED` each year (2028 added 2026-12-13; 2029 once NYSE
      publishes it, usually in December).
- [x] (2026-12-11) Literature screens: Darvas box breakout (Darvas 1960;
      three-day confirmation of top and bottom, the common reading of the
      book; `screens.darvas_break`, screens@7).
- [x] (2026-12-27, yfinance 1.9.0: 503 of 503 and 824 of 852 newest quarters have it) ABD (2026-12-13): Yahoo stopped sending diluted EPS and diluted average
      shares about 2026-12-03; new periods have them null. Check whether Yahoo
      restores them; otherwise SEC Company Facts once `SEC_USER_AGENT` is set
      (before the February 2027 annual reports).
- [x] (2026-12-23, `prices.missing_session`) ABD (2026-12-14): a close run that succeeds while Yahoo has not yet posted
      the session's bar marks the duty with a stale close. Consider unmarking when
      `prices.json` asOf is older than the last NYSE session (failure case done:
      ABD 20261214-212301).
- [x] (2026-12-23) Literature screens: low beta (Frazzini, Pedersen 2014) and cash
      capital increases (Loughran, Ritter 1995), screens@8. Neither holds on BIST: NW t
      0.52 and 0.28 over 46 months, both change sign between the halves.
- [x] Past market value: rights issues Yahoo adjusts for without a record (2026-12-24, `price-scale.py`).
- [x] Factor scores on the newest daily close instead of Saturday's weekly bar (2026-12-24, `quant.to_latest_close`).
- [x] Traded value: Yahoo's volume is scaled like its closes, rights issues included. Close x volume is 99-101% of
      İş Yatırım's traded value in every period of FRIGO, HUNER, KRONT, VAKFN, ONCSM and BIMAS (2026-12-24).
- [ ] Literature screens, next: gap-and-go only with a citable source; Mohanram
      G-score blocked (2026-12-09): the statements carry marketingExpense
      (sales, marketing and distribution together) but no R&D line, so the
      score's R&D and advertising inputs are missing.
- [x] (2026-12-09) Literature screens: dividend yield (Dogs, O'Higgins 1991).
- [x] (2026-12-09) Literature screens: NR7 (Crabel 1990) and ADX (Wilder 1978)
      on daily high/low; per-card cumulative chart and net-of-cost figure were
      already there.
- [x] (2026-11-29) Design review 1, quick fixes:
      phone pulse strip shows a cut half item: show 3 items on phones or fade
      the edge; drop the repeated "kapanış" under every list price (show the
      time only for live prices, header "Fiyat"); one percent format everywhere
      ("-23%", not "%-23"); selected list row = 2px amber left line, not an
      amber fill (it competes with the menu); "Yapı" column → "Eğilim" with
      plain ▲/▼ coloured text instead of filled pills.
- [x] (2026-12-09) Design review 1, naming and copy, part 1: one shared
      "yatırım tavsiyesi değildir" footer (13 repeats in notes removed; the AI
      boxes keep theirs); AI model id only in a title attribute; the weekly
      report joins the Piyasa menu group (the one-item group is gone); buyback
      box titled "Geri alım" like the rest of the site.
- [x] (2026-12-09) Design review 1, naming and copy, part 2: the one screen
      label that wrapped is shorter ("Geri alım, zirveden %30+ aşağı"); notes
      max 70ch; AI headings shown in the prompt's sentence case (older outputs
      had title case); stock file price note on one line on desktop.
- [x] (2026-12-09) Design review 1, views, part 1: factors chart y axis at
      round log values (…/50/100/200/400); weekly and feed breadth as
      "127 yükselen, 471 düşen"; sectors: the day's columns ("Günlük",
      "Günün en iyileri") hidden when no sector has a delayed price, and the
      view now re-renders when live.json arrives (it stayed empty when opened
      directly); sector names as plain links.
- [x] (2026-12-09) Design review 1, views, part 2: the list fits its box at
      every width from 761 to 1699 px (medium columns hidden from 761, not
      1180; "2026/9 net kâr" hidden too; company cell wraps at 1180–1399);
      phone stock file: "← Listeye dön" and "Karşılaştır" on one row above the
      name. Dark-theme contrast already met 4.5:1 (counts 5.7, losses 5.9).
- [x] (2026-12-10) List at ≥1700 px: columns drop by priority as the list box
      narrows (container query on `.register`, only from 1700 px): market cap,
      F/K and PD/DD, 1 yıl ($), sector, F-Skor, funds, buyback, 2026/9
      figures, then the sparkline and last period. Fits at 1700–3200 px.
- [x] (2026-12-10) Design review 1, views, part 3: quant risk figures as a
      label/value grid; sentence-case labels (the quote, tile and filter labels
      were uppercased by CSS); Portföy Lab risk-free rate and scenario shocks
      take and show a decimal comma; amounts keep their unit on the same line
      (no-break space in the money helpers). Already met: the lab's empty state
      is one sentence, cards in a row share a height (grid).
- [x] (seen 2026-12-10; built in an earlier round) Stock file as tabs that fit the terminal: Özet (price, key figures,
      quant profile), Olaylar (KAP boxes), Kurumlar (broker views, ideas,
      takas), Mali tablolar, Skor kartı, Smart money. Today the boxes stack.
- [x] (2026-12-10) Daily price chart in the stock file: the price box has a
      Haftalık / Günlük switch. Günlük draws the last 130 sessions from the
      published `smc/<code>.json` bars (no new pipeline; the publish guard
      already keeps the newer SMC files), names the last bar's date, and draws
      the user's alarm levels (both views, TL only) as dashed lines.
- [x] (2026-12-11) Volume bars on the daily chart: `smc.py` keeps Yahoo's
      daily volume (shares) as `bars.v`; missing stays null, and the session
      bar whose close came from Yahoo's meta has none (may be partial). The
      chart draws them in the bottom fifth; the tooltip adds the day's volume.
- [~] Deferred (2026-12-11): two years of daily bars. BIST commits `data/`
      to main, so ~600 files of 500 bars rewritten every run would add several
      MB of history a day; needs a publish-time file (not committed) with the
      keep-newer rule, i.e. a change to `publish-site.sh` and its guard.
- [x] (2026-12-10) Split `data.json`: the list already kept only seven
      statement lines (`h`, LIST_FIELDS) and windowed event lists; now the full
      score card (`sc`) moves to `co/<code>.json` too and the list keeps the
      figures it reads (`site.list_card`). 1.75 MB → 1.47 MB (gzip 460 → 382 KB).
      The Skor kartı and Değerleme tabs show "Yükleniyor…" until the file
      arrives, and the AI analysis waits for it.
- [x] (2026-12-10) "Canlı KAP": the Akış view's notice table (it had buybacks,
      fund purchases and insider trades) now also lists dividends, capital,
      financial reports and SPK (bulletins and KAP measures), ordered by notice
      time, with Son 2 gün / Son 7 gün and type buttons with counts. Circuit
      breakers have their own button only (not notices; one last day per share).
      On phones each notice is a two-line card.
- [x] (2026-12-10) Phone: bottom navigation bar (Hisseler, Akış, Haftalık,
      Faktörler, Menü) below 900 px, under the ticker tape; an open stock file
      stops above it, so Hisseler closes the file; Menü opens the drawer (also
      ☰, Escape closes both).
- [x] (2026-12-10) Keyboard: ↑/↓ and Home/End move through the list (↓ from
      the search box enters it, ↑ from the first row returns), Enter opens, Esc
      closes and puts focus back on the company's row; "?" (key or top-bar
      button, desktop only) opens a shortcuts dialog.
- [x] (2026-12-11) Sectors view as a heat map: sector × Gün, Hafta, Ay, Yılbaşı,
      1 yıl $ medians, tinted by size over a fixed span per column, sortable by
      header; the sector table stays below.
- [x] (2026-12-11) Watchlist view (İzleme listem, `#/izleme`): one card per
      starred share with price and day change (delayed in a session, else the
      close), week/month/YTD, its alarms and the last 30 days' collected
      notices (runs of one kind on one row); sortable by latest notice, day
      change or code.
- [x] (2026-12-11) Copy review (`ux-microcopy-reviewer`): the watchlist
      filter is "★ İzlediklerim" (the tab keeps "İzleme listem"); KAP and SPK
      links carry an accessible name ("KAP bildirimi (yeni sekmede)"); alarm
      delete button named; code inputs show an example; shorter Akış note.
- [x] (2026-12-11) Copy review follow-ups: "İndikatör Lab" spelled like
      "Portföy Lab"; the makro scenario note shortened (same caveats). Kept on
      purpose: filter names that say more than the feed's type names ("Patron
      net alımı (30 gün)" is a net-buy rule, "Fondan borsa dışı alım" the
      off-exchange purchase), the "Karşılaştır" toggle (aria-pressed), and the
      Portföy Lab and İndikatör Lab notes, already short for what they carry.

## Bekleyen (sahibinden onay gerekiyor)

- Cloudflare Worker for 15-minute delayed prices.
- Telegram: code ready (`docs/TELEGRAM.md`); needs the owner's bot token and
  chat id as GitHub secrets.

## Bitti

- [x] Data audit 2: dividend amounts (7 → 46 of 46), insider share-after columns (197 fixed), group and company duplicate filings, 30-day insider net no longer cut at 10 trades; buyback ratios verified (2026-11-29)
- [x] CI data commit: skip missing files (notify-state.json made every `git add` fail), rebase before push (2026-11-29)
- [x] Data audit 1: circuit breakers and discount zone verified; weekly bars no longer read a later close, bonus double adjustment (KLRHO) removed, stale SMC charts on hand publishes, negative percent format (2026-11-29)
- [x] İndikatör lab: 130 QuantDinger indicators (NovaTrade), look-ahead test, BIST event study, today's marks (2026-11-29)
- [x] Literature screens (20 rules, sources, BIST monthly tests) as a view and left-column filters (2026-11-29)
- [x] IPO list: company listing notices, 400-day backfill, first-day close; short price series kept (2026-11-29)
- [x] Terminal redesign, weekly series dedupe, after-close change (2026-11-29)
- [x] Phone views no longer scroll sideways (absolute `.sr` helpers were positioned against the page) (2026-11-29)
