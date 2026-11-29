# Site backlog

Worked by the `site-gelistir` skill, one item per round, top first.
`- [ ]` open · `- [~]` in progress · `- [x]` done (date).

## Sıradaki

- [~] (2026-11-29 15:20) Data correctness audit 2 (owner found the IPO list wrong): for every
      other left-column screen and every stock-file box, check 5 sample
      companies against an independent public source (KAP notice page, İş
      Yatırım, Yahoo) and the definition in the code: dividend amounts,
      buyback ratios, insider net (company vs insider filings). Fix the code,
      not the numbers; log what was checked.
- [ ] Indicator lab, next: per-indicator chart of monthly excess; show the
      look-ahead verdict and today's marks in the stock file ("Bugün işaret
      veren indikatörler"); test the contrarian reading of the 26 negative
      indicators out of sample (2025–2026 only) before showing it as a rule;
      costs (0.4% round trip) on the 21-day figure.
- [ ] Literature screens, next: more rules with daily OHLC (store high/low in
      the daily cache): ADX trend, Darvas box, NR7/inside day, gap-and-go;
      Mohanram G-score; dividend yield (Dogs). For each screen show a small
      chart of cumulative excess return by month on its card, and a "net of
      0.2% costs" figure.
- [x] (2026-11-29) Design review 1, quick fixes:
      phone pulse strip shows a cut half item: show 3 items on phones or fade
      the edge; drop the repeated "kapanış" under every list price (show the
      time only for live prices, header "Fiyat"); one percent format everywhere
      ("-23%", not "%-23"); selected list row = 2px amber left line, not an
      amber fill (it competes with the menu); "Yapı" column → "Eğilim" with
      plain ▲/▼ coloured text instead of filled pills.
- [ ] Design review 1, naming and copy: one name per concept (Eğilim, Geri
      alım, Portföy Lab); move "Haftalık rapor" into the Analiz group (a
      one-item group wastes space); top bar: "Haftalık" label before the
      figures and a space after ▲/▼; shorten long screen labels so counts stay
      aligned; notes max 70ch, one shared "yatırım tavsiyesi değildir" footer
      instead of three; AI summary headings in sentence case, model id only in
      a title attribute; stock file price note to one line.
- [ ] Design review 1, views: factors chart y axis at round values
      (50/100/200/400) and spacing under the description; Portföy Lab empty
      state in one sentence, Turkish decimal comma in inputs, aligned labels;
      weekly report: keep units with numbers (&nbsp;), equal card heights,
      "127 yükselen, 471 düşen"; sectors: hide empty "Günlük" and "Günün en
      iyileri" columns, sector names as plain links; stock file: quant risk
      figures as a label/value grid, sentence-case labels instead of ALL CAPS,
      "Karşılaştır" and "← Listeye dön" on one line on phones; tablet 1024:
      hide one more list column so nothing is cut; dark theme: lighter
      --bad text on pills and lighter menu counts (≥4.5:1).
- [ ] Stock file as tabs that fit the terminal: Özet (price, key figures,
      quant profile), Olaylar (KAP boxes), Kurumlar (broker views, ideas,
      takas), Mali tablolar, Skor kartı, Smart money. Today the boxes stack.
- [ ] Daily price chart in the stock file: `daily-prices.py` writes
      `site/dist/daily/<code>.json` (last 2 years, close and volume, compact)
      at publish time; chart with volume bars and the user's alarm levels.
- [ ] Split `data.json` (3.9 MB, 1.1 MB gzip): keep list fields in the first
      load, move per-company history (`h`), score card (`sc`) and long event
      lists into `site/dist/co/<code>.json` fetched when a file opens.
- [ ] "Canlı KAP" view: last 2 days of all collected KAP events in one
      time-ordered table with type filters (buyback, insider, fund, dividend,
      capital, report, circuit breaker, SPK).
- [ ] Phone: bottom navigation bar (Hisseler, Akış, Haftalık, Faktörler,
      Menü) instead of only the drawer.
- [ ] Keyboard: ↑/↓ moves through the list, Enter opens, Esc closes; show the
      shortcuts in a small "?" panel.
- [ ] Sectors view as a heat map (sector × day/week/month median change).
- [ ] Watchlist view with each stock's latest events and prices on one screen.
- [ ] Copy review: run `ux-microcopy-reviewer` over `site/page.html` and fix
      inconsistent names and long notes.

## Bekleyen (sahibinden onay gerekiyor)

- Cloudflare Worker for 15-minute delayed prices.
- Telegram: code ready (`docs/TELEGRAM.md`); needs the owner's bot token and
  chat id as GitHub secrets.

## Bitti

- [x] CI data commit: skip missing files (notify-state.json made every `git add` fail), rebase before push (2026-11-29)
- [x] Data audit 1: circuit breakers and discount zone verified; weekly bars no longer read a later close, bonus double adjustment (KLRHO) removed, stale SMC charts on hand publishes, negative percent format (2026-11-29)
- [x] İndikatör lab: 130 QuantDinger indicators (NovaTrade), look-ahead test, BIST event study, today's marks (2026-11-29)
- [x] Literature screens (20 rules, sources, BIST monthly tests) as a view and left-column filters (2026-11-29)
- [x] IPO list: company listing notices, 400-day backfill, first-day close; short price series kept (2026-11-29)
- [x] Terminal redesign, weekly series dedupe, after-close change (2026-11-29)
- [x] Phone views no longer scroll sideways (absolute `.sr` helpers were positioned against the page) (2026-11-29)
