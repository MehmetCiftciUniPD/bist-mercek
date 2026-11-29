# Site backlog

Worked by the `site-gelistir` skill, one item per round, top first.
`- [ ]` open · `- [~]` in progress · `- [x]` done (date).

## Sıradaki

- [ ] Apply the open findings of the first `tasarim-elestirmeni` review of the
      terminal redesign (see the newest HANDOVER entry).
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

- [x] Terminal redesign, weekly series dedupe, after-close change (2026-11-29)
