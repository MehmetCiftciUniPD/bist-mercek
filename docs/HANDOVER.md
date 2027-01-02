# Handover log

Newest entry first. Each agent adds an entry when it finishes a piece of work.

## 2027-01-02 (round, 18:21 UTC) · Claude Code · Capital processes that ended
- A notice that a bonus issue was withdrawn counted as a bonus decision: RYSAS, DURKN and REEDR stood in "Bedelsiz kararı", and the withdrawal itself appeared among the month's decisions.
  `market-events.ended` stores `ended` (withdrawn / refused by SPK / struck off) on 17 notices; `Timeline.standing` keeps the notices after the newest end; the calendar, the bonus
  candidates of `price-history.py` and the Telegram line follow it. A withdrawal is read from the subject line only, because a new decision names the one it replaces (ALKA, YKSLN).
- Checked and right: the rates of the 34 companies whose share count changed since July equal the change in İş Yatırım's daily capital. MIATK doubled its shares in a merger (13 November)
  without a capital notice; its 2026/9 equity already holds the merged company, so P/B is right. AYES is not in our universe.
- Open, small: after a rights issue or private placement later than the balance sheet (HEKTS, SKBNK, BUCIM) P/B sets the new shares against equity without the money raised (up to about 7%).

## 2027-01-02 (round, 15:21 UTC) · Claude Code · Funds at 3%: every founder's notice is read
- "Kurumsal fon %3+" stood still since 1 October: the collector knew one template (`Pay Kodu : … Oranı (%) : …`) of the first weeks and passed over all others, the falls below 3% among them.
  `fund_stakes.py` reads the sentences and tables of every founder (229 notices checked against their text), `market-events.py` keeps one record per notice and company, `mark()` gives the
  present list (`row.f3`): 22 -> 71 companies, 13 of the old ones gone (KATILIM moved its whole list to the capital on 30 November). `READER` in that file re-reads stored notices when raised.
- Unread is not "no change": a newer notice whose figures are only in an attached file (AZİMUT, DENİZ) ends the founder's older level. Levels under 5% from before 2026-09-11 do not count.
- The weekly card and the Telegram line name only real crossings of 3% upwards (`cross`), not every notice.
- Dividend columns said "the last 120 days"; the records run from late July 2026. Amounts of the ~33 payers equal Yahoo's.

## 2027-01-02 (round, 12:21 UTC) · Claude Code · Buyback share's description, equal Greenblatt places
- The list's "Geri alım / sermaye" column was described as the last 31 days' purchases; the figure is the share of capital the company holds or has bought in all, from its newest
  notice (GSDHO 15.6%, DAGI 14.7%). Described as that now. 118 companies' stated share was set against the form's own share count: where it is lower (MAGEN, ORGE) the company has sold shares.
- Greenblatt places (`scorecard.places`, scorecard@18): equal figures share the better place. 194 of 438 companies had a sum equal to another's and were ordered by file position (up to four
  places apart); nobody crosses the page's first-20% line.
- BIST's Saturday run matched the rehearsal: 605 weekly series, KONTR, KCAER and DMSAS corrected, PKART in, BJKAS two and a half years longer, TRHOL's false 100-fold week gone. The four shares whose
  risk measures differ from Yahoo's (SEKUR, BJKAS, SEKFK, TRHOL) differ because Yahoo leaves their capital increases unadjusted. KONTR, KUYAS, PAPIL 2026/9 still not in İş Yatırım's table.

## 2027-01-02 (round, 09:21 UTC) · Claude Code · Last year's growth on the company's own corrected base
- Yearly growth was compared with each company's own report (768 figures): 720 within 1%. Most of the rest are companies that changed last year's figure in the newest report (another
  classification, a merged or sold business): GUBRF's revenue showed -17% for +31%, CLEBI -5% for +44%, KUVVA +279% for -28%. `statement_basis.rebased` stores that figure (`h.b`),
  `Statements.growth` uses it for the newest pair of years only, and the company file says so. Stored columns stay as filed.
- Not taken: a comparative left without indexing (SNICA), a notice whose own column is not the stored one (TUKAS, KARSN: corrected later), a finance arm whose line was not read.
- Twelve-month sums do not mix definitions: the implied last quarter of 2025 is odd only where income is lumpy (REITs, holdings).
- ABD's Saturday run matched the rehearsal (836 Nasdaq companies, none of the five wrong ones back); 50 companies equal Yahoo in price, returns, range and dividends. BIST's risk
  measures (volatility, beta, drawdown, traded value) equal a recomputation at 41 of 45; the other four have capital increases Yahoo leaves unadjusted.

## 2027-01-02 (round, 06:21 UTC) · Claude Code · Daily bars reach the build; 52-week range from daily closes
- Fault: `data/smc` is not committed, and `publish-site.sh` brought the published files in only after `site.py` had run. Every run without a new Smart Money reading (the night duty, a
  hand release) therefore published one-year returns from the weekly series, a week old (off by 5.4 points on average, more than 5 points at 211 of 567 shares; SAFKR -56% for -48%)
  and no relative volume. The files now come in before the build, and the script warns when most returns are weekly.
- 52-week high and low: daily closes (`site.daily_range`) instead of weekly ones, which missed the turns inside a week at 44 of 45 shares checked. Checked against Yahoo's daily closes:
  44 of 45 equal; SEKFK differs because Yahoo leaves its capital increase unadjusted (the exchange's own year-to-date return agrees with ours).
- Anything `site.py` computes from a file that is not committed needs that file before the build.

## 2027-01-02 (round, 03:21 UTC) · Claude Code · Free cash flow yield over firm value (scorecard@17)
- Operating cash here is before interest and lease principal (26 of 34 notices sampled put interest under financing, 8 print no line), but the yield divided it by the owners' value
  alone. Net debt is now in the denominator (`statement_basis.cash_yield`): TKNSA 186% to 45%, KONTR 176% to 30%, THYAO 17% to 7%; three companies that are mostly net cash have none (`fcfWhy`).
- The DCF calculator already took net debt off: unchanged. Negative equity was checked in every ratio of the card (ten companies): none gives a false figure.
- ABD is not affected: US companies report interest paid inside operating cash.

## 2027-01-02 (round, 00:21 UTC) · Claude Code · P/E, P/B and depreciation checked against the statements
- The table's P/E was compared with ours at 213 companies: two differed. MAVI was our error (year-end January, `fiscal_shift` was only asked of late filers; asked of all, it adds MAVI alone).
  ULUSE is the table's (first of two notices of one day): ours is shown where they differ by more than 3%.
- P/B: no difference above 5%. Empty ones now say "eksi" (equity below zero, `pbWhy`) or are computed (ANELE 105).
- `depreciation_known(record, ebitda)`: the limit is now a tenth of EBITDA instead of half the line. CANTE, ODAS and EDATA lose FD/FAVÖK and net debt / EBITDA; SAFKR gets them back.

## 2027-01-02 (round, 21:21 UTC on 1 January) · Claude Code · EV/EBITDA is computed here (scorecard@15)
- İş Yatırım's EV/EBITDA equals (market value + net debt) / our EBITDA at 292 of 303 companies, so its formula is known: no outside owners. At the others it was wrong: 0.0 for SAMAT, a multiple for
  companies with a negative EBITDA (PRZMA 1.7, PSDTC 4.2), nothing above about 40; and we could not use it for companies without inflation accounting (THYAO, EREGL).
- `statement_basis.ev_ebitda`: industrial template only, outside owners at book value included, `usable_ev` floor, `evWhy` when empty (the page names it). 304 -> 380 companies have one; sector medians rise
  where the values above 40 were missing (Demir-Çelik 5.3 to 10.0). Holdings and brokers no longer show the table's.
- `depreciation_known`: a report with less than half the depreciation of an earlier one of the same year left the line out; EBITDA and net debt / EBITDA are then empty (eight companies).
- Checked and right: the table's market value for all 592 companies (MTRKS and SARKY: the bonus issue is in the balance sheet, not yet in the price).

## 2027-01-01 (round, 18:21 UTC) · Claude Code · A daily return of "1.0" after a close of 1.00 TL
- İş Yatırım's table prints exactly 1.0 as the daily and weekly return of a share whose earlier close was 1.00 TL (PEKGY 2026-12-18: +1.0, really -10%; AGROT, KZBGY, DERHL, OSTIM: 17 wrong figures in
  19 sessions). It went into the list, the day's losers and the breadth. `prices.unit_returns` measures every return that is exactly 1.0 on the share's official closes (`official_return`);
  one that cannot be read keeps the last run's figure for the same close, else stays empty.
- The table's windows, measured on 19 sessions: last close on or before 7 and 30 calendar days earlier, dividends counted. The columns said 5 and 21 sessions and nothing of dividends; corrected.
  On the day a dividend is paid the intraday chart's "previous close" is the close less the dividend: said there.
- Saturday's weekly price history rehearsed in a copy: 605 series, only KONTR, KCAER and DMSAS change before their bonus issues, each now equal to the official weekly move (KCAER 2024-11-29 +4.3%, was -9.8%).
  The December CPI rehearsed with a made-up figure: score cards do not move, the valuation tab goes to 12.2026.

## 2027-01-01 (round, 15:21 UTC) · Claude Code · "Since the start of the year" on 1 January
- Until the first close of a new year the year-to-date figures are last year's, under a label that names the new one. `Freshness.pastYear` (freshness.js) tells it; `nameYtd` in page.html then
  writes "2026 yılı" / "2026 getirisi" in the list, the company file, the sector table and the map. The figures do not change; the usual label returns with the first close.
- Checked, nothing wrong: 1.74 million daily candles (no high/low contradiction, no weekend bar, last close equals the official one where the day is the same, 9 missing sessions since 2024, all in 2024),
  the page on a simulated 4 January in the session and after it, XU100 against Yahoo's daily closes.

## 2027-01-01 (round, 12:21 UTC) · Claude Code · The turn of the year
- `spk-bulletins.py` read only "2026-…" bulletins from the 2026 page: nothing of 2027 would have come in. It now reads each year's page from the newest stored bulletin's year on
  (SPK makes a year's page with its first bulletin; until then the address answers 200 with a "not found" page).
- The intraday price chart took the newest session for "today" and measured it from its own close: every evening, weekend and holiday it said "Bugün" and +0.00%.
  `Freshness.sessionBase` (freshness.js): the date decides the word, and a finished session is measured from the official close before it (624 of 624 shares equal the official change).
- `close_run.py` no longer waits for a close on the national holidays. Checked and fine: holiday lists of both sites, the other readers' dates, CPI start, both pages with the clock on 1 and 4 January.

## 2027-01-01 (round, 09:21 UTC) · Claude Code · The year-end rehearsed
- A made-up 2026/12 report for 581 companies (half on KAP only, half also in the table, December CPI added) was run through `statement_basis.build`, the score card, the validation and the site build.
  Figures of every older period, modes, growth and twelve-month profits came out as they should. Found and fixed:
  - ALGYO and ICUGS (one standalone report a period since 2026) fell back to their consolidated years, because the scope came from the KAP summary of the newest period and that summary stops at 2026/9.
    `lone_scope()` reads it from the newest one-report period whose scope is known. ICUGS's standalone years count in back-tests from 2026-03-02 (its first known standalone-only report), before from 2026-10-30.
  - The "2026/9 resmî özet" box goes by itself when a newer period is in the table; `kap-summary.py` and `broker-summary.py` stay one-period scripts (the notices are read in full now) and need no 2026/12 version.
  - Health: an AI text on the report before counts for 14 days after the new one (some 48 texts a night, hundreds of reports within days).
- `quant.py` and `screens.py` were rehearsed too, with the reports dated inside the prices (the day of use comes from the registry's `notices`): same coverage, scores and lists rest on 2026/12. Not rehearsed: the AI texts. `history.py` PERIODS stays fixed; it is only run by hand for a new listing.

## 2027-01-01 (round, 06:21 UTC) · Claude Code · Banks and insurers from KAP too
- They report first (late January) and had no reader. `kap-statements.py` has three more templates (`LENDERS`); only a period the table lacks is read, so nothing changes today.
  Test: 2026/9 taken out of the table for the 16 lenders with a history and read back from their notices: the same lines, twelve-month profit, P/E and P/B (ISCTR files in thousands, so its last digit is rounded).
- ANSGR's first notice had another period under last year's heading (4.2 instead of 9.0 billion), corrected two hours later: for lenders the last notice counts. In May 2027 the 2026/3 months come from the 2027/3 notice's comparative.
- The night run of 04:03 UTC was the first with the new reader: fine, 40/40, and the factor ranks of KONTR, KUYAS and PAPIL follow their new reports.

## 2027-01-01 (round, 03:21 UTC) · Claude Code · A new report is used from KAP at once
- KONTR, KUYAS and PAPIL filed their nine months on 29 and 30 December; the site still showed June, because a period came in only with İş Yatırım's table (two to seven days later: BTCIM, ALVES, MAVI, KAYSE).
  KONTR's equity is -3.3 billion and its twelve-month loss 12.1 billion, not 3.0. In February and March this would have been hundreds of companies at a time.
- `kap-statements.py` reads such a period first (`ahead`), `statement_basis.build` uses it (`early`), with two refusals (METHODOLOGY). `history.json` is not touched: the table's column comes as before and then fills the lines KAP's form does not have.
- New line read from the notices: `shortInvestments` (equal to the table's in 14 of 14). The health count of current companies, the data checks and the "Mali tablolar" note follow.
- Checked: every other company's record is the same as before; 14 stored notices read again.

## 2027-01-01 (round, 00:21 UTC) · Claude Code · The list follows each company's own newest report
- The columns "2026/9 hasılat / net kâr" and the filter "2026/9 zararda" compared nine months for most, were empty for the 20 companies with a three- or six-month report, and would have stayed on September after the annual reports.
  They are the last twelve months now (`y12` in `data.json`, from `statement_basis.trailing`, the profit behind the P/E: no company disagrees). 289 companies in loss instead of 270, the same 289 whose P/E is empty for a loss.
  Profit is known for 589 companies (572 before). Banks and insurers have no revenue line, so that column stays empty for them.
- Yearly growth, five-year growth, "5 yıl üst üste kârlı", the profit bars and the six-year charts end at the company's own newest full year (`Statements.yearEnds`). Today that is 2025, and all 607 companies give the same figures as before.
  During the annual season two companies can show different years: the cell's title names them, and "Son dönem" is beside them. A test refuses a year in any column heading.
- Left: the "2026/9 resmî özet" box is the KAP summary file of that period (`kap-summary.py`), so its name is right until the file is replaced.

## 2027-01-01 (round, 21:21 UTC of 31 December) · Claude Code · The new year, rehearsed
- Both sites opened with the clock on 1, 4 and 5 January 2027: no error, the holiday is named. `evds.py` would have started the CPI in 2021 from today on ("this year - 6") and dropped 2020; it starts at a fixed 2020-01 now
  (no figure on the site used those months: 593 companies compared, no difference).
- Rehearsal of the 2026 annual reports in a scratch copy: 100 companies given a made-up 2026/12 column and a December CPI. Score card, valuation, screens and pages follow by themselves (97 cards moved to 2026/12 against 2025/12).
  One text did not: the note under the score card had its periods written in. It also misnamed 20 companies today (three- and six-month reports: BALSU, FENER, KONTR, MRGYO, TERA). `Statements.scoreBasis` takes them from the card.
- That release (20261231-212732) dropped `smc/KLRHO.json`: the publishing checkout's data/smc was an older day's without it, and `smc_merge.py` took a missing file for a rejected share. A share the summary has a reading of keeps its published file now;
  KLRHO's came back from the rollback branch.
- Still written in, true but ageing once the annual reports come (banks from late January): the list's columns and filter "2026/9 hasılat / net kâr / zararda" and the "2026/9 resmî özet" box (`page.html`, `columns.js`, `kap-summary.py`).

## 2026-12-31 (round, 18:21 UTC) · Claude Code · Closes when İş Yatırım cuts its page; a hasty smoke check
- The evening run got no closes: the table page was cut off three times between 16:56 and 17:01 UTC. The duty went back as intended, Smart Money kept the day's reading of 18:37. `prices.fetch` now tries twice more, after 4 and 8 minutes.
- The tests run of 15:28 UTC failed on "Escape did not return to the list in place": workspace.js puts the list back in place on the frame after a mode change, and the check scrolled before that frame. It waits for it now; the page was right.

## 2026-12-31 (round, 15:21 UTC) · Claude Code · The close run no longer depends on GitHub's schedule
- GitHub started none of the four triggers of `kapanis.yml` due before 15:21 UTC (and dropped analyses.yml's of 11:47 and 13:47). The run now also starts when `analyses.yml` or `tests` ends on main (`workflow_run`): on each of the
  last 18 weekdays one ended between 11:00 and 18:30 Istanbul, mostly the noon run at about 13:00. It waits in two jobs (to 16:00, then to 18:32 and for the closes), always reads main, and stops at once when the day is read.
- A release after 11:00 starts it too (the tests on main); that is no manual dispatch and spends no AI quota.

## 2026-12-31 (round, 12:21 UTC) · Claude Code · What followed each Smart Money sign
- `smc-study.py` read Yahoo's raw closes and its own copy of the break rule. It now reads the corrected prices (`price_checks`) and the site's own events: `smc.structure()`, split out of
  `smc.analyse()` without changing a reading (1,208 old and new readings equal) and checked for not reading later bars. New: BOS, CHoCH and sweeps apart, with q values (METHODOLOGY, table).
- Findings: the old result stands (breaks up trail the market the week after); no difference after sweeps; a turn down was followed by more weakness (−1.5% in 20 sessions, −2.3% since 2025).
  The two group texts of the filter panel say so. ABD's `smc-study.py` still has its own copy of the break rule and measures breaks only.

## 2026-12-31 (owner's request) · Claude Code · Flip Radar reviewed
- The arrows are right: 601 daily directions computed again from the published bars, no difference; dividends change none of them.
- `flip_radar.py` stopped on real prices (numpy numbers in `json.dumps`) and the publish script would have stopped with it. Fixed; a fault in this screen now only warns (`publish-site.sh`), and `site.py` writes the file without the trade history.
- The running session is no longer appended to the intraday columns: the delayed quotes miss 5-minute bars even in large shares, so 75 of 607 counted as current. They end at the last official session (603 of 607).
- The trades are tested against the average of all shares over the same days, not against zero (inflation alone passes that). Since 2022, 15,586 trades: 6.31 % net against 5.58 %, monthly t 1.58; since 2025, 0.70 % against 0.78 %.
  Released 20261231-103054 after a design review (wording, details on a phone, search falling back to all shares).
  The page says so in one sentence (`verdict`), and the per-share t and q use the same difference. The newest calculation wins over the carried one on the same day.

## 2026-12-31 · Codex · Flip Radar
- #/flip-radar is a separate screen with a single direction rule, EMA(52) at least as high as two bars ago. First 54 bars warm up. Search, multiples and KAP filings do not change the signal.
- research/flip_radar.py builds flip.json after the publication merges. No new network calls. Uses smc/ daily closes (last 1700), completed weeks, intraday/ with the chart's anchor times, and only complete delayed groups from live.json. Stale states are hollow and stay out of current counts.
- Daily closed-trade diagnostics require the five-year daily-prices.py cache. When missing, carry forward dated results from the previous publication. Next-session close, execution.py costs/limits, adjusted dividends, period split at 2025, NW(1) and BH across available tests. A dash is not a zero return.
- Run python -m pytest -q tests/test_flip_radar.py and node tests/frontend/flip-radar.test.cjs. For a local populated scan use published smc/, intraday/ and live.json in the build inputs.

## 2026-12-31 (owner's request) · Claude Code · Smart Money filters list the newest first
- The owner asked for the newest Smart Money breaks on top (2026-12-31). A filter of that group sorts by its event, newest first, and puts the event's column ("Son kırılım", or "Süpürme" for the two sweep
  filters) after the price in every view (`SmcFilters.event`, `usualSort()` in page.html). Clearing the filter brings the view's own order back; another order chosen by the reader stays and goes into the link. Same day: larger company first.
  Released 20261231-101858 (BIST) and 20261231-101858 (ABD), from the branch `release/smart-money-newest` so that the Flip Radar commit pushed meanwhile was not published unreviewed: Flip Radar followed with 20261231-103054.
  The age stands under the sign, also for a break the close fell back from ("3 seans önce, geri döndü"), so the order can be read; a sweep reads "▲ Dip" / "▼ Tepe". Saved screens keep the order.
  In the overview the "Fiyat yapısı" column gives way to it. ABD: the same on both lists. The smoke tests check the order for all sixteen filters.

## 2026-12-31 (round, 09:21 UTC) · Claude Code · Yahoo closes that are not the exchange's are replaced
- `price-scale.json` `z` (`price_checks.wrong_closes`): [day, official / Yahoo close, Yahoo's return, weekly return on a week's last session]. The factor is applied only while Yahoo still shows that return, so a close
  Yahoo repairs is not changed twice. Applied first of all: `righted()` in `repaired()` and `price_checks.main()`, `right_rows()` in `smc.py`, `right_weeks()` in `price-history.py`.
- Every share is measured now (625, before 457 with a changed scale); three (CITAS, LRSHO, LYDHO) have no official series. New listings are read by the daily run (up to 15).
- İş Yatırım's own errors are left out: days without a traded value (MNDTR, TEHOL, GRTHO) and the close less the next session's dividend (TOASO 2026-03-19, AKSGY 2026-04-17; found by dogrulayici).
- Not replaced: a day whose official move is beyond the limit, a day with a change of scale on one side, the newest day (nothing after it to confirm with), KGYO and DUNYH.
- Effect: 94 -> 25 stale moves in price-anomalies.json; INTEK whole again. No factor or screen changed its class; composite t 1.87 (1.84).

## 2026-12-31 (round, 06:21 UTC) · Claude Code · Flagged price series are put right instead of being cut
- `price_checks.clean(series)` replaces `trim(series, load_flags())` in every study; with dividends the order is `repaired()` → `dividends.adjust_all()` → `cut()`. `mended()` uses the official
  adjusted return `adj`; a move beyond the limit on the exchange too, and shares whose scale changes all the time (KGYO, DUNYH), are still cut. 'from' in price-anomalies.json: first day the repaired
  series agrees with İş Yatırım (RUZYE, KSTUR, INTEK: Yahoo frozen for weeks). `craw` stays Yahoo's close: traded value and `price-scale.json` are measured on it.
- `price-scale.json` also holds `x` (scale changes that are not the exchange's own, inside the limit: AKYHO 2024-08-28, FENER 2024-12-17, CONSE, ENTRA, VKGYO, GEDIK) and `y` (dividends whose share of the close is wrong: TUPRS
  2023-09-29 twice the real one, ULUFA eight times, MERIT). All 457 shares with a changed scale were measured again; the daily run goes on with 15 a day.
- Weekly: `bridge()` takes `adj` for real capital events too (`real_move`), still only when the official closes agree. 16 series lost their break (BUCIM, FENER, HEKTS, TSPOR, KATMR, IDGYO...); only RUZYE has one left.
- İş Yatırım not answering: the last run's `adj` and `from` stay (`keep_moves`, `keep_unread`), and the file says `partial` when under 90% of the flagged shares were compared.
- The composite factor's class went from Exploratory to In-sample tested (it passes before 2025, not after); its t is 1.84 (was 1.87).
- Effect: 614,552 → 671,224 share-days; panel 15,422 → 17,248 share-months. No conclusion changed: no screen passes q 0.05.
- The price check now reads the flagged shares' whole official series (81 requests, 2-3 minutes in the run).
- Open: ENTRA's daily chart and 1-year return follow with the next Smart Money run. NTHOL 2024-11-14: İş Yatırım's adjusted close steps by 11% without a reason found.
  SKYLP 2024-04: Yahoo's close was frozen at 152.0 for days, not flagged because the catch-up stayed inside the limit.

## 2026-12-31 (round, 03:21 UTC) · Claude Code · One-year return up to the newest official close
- It ended on the last weekly bar: SKBNK -50.1% beside -41.2% since the turn of the year. Now `site.year_return`: from the daily close on or before the same day a year
  ago (smc/<CODE>.json) to the newest official close. `market-latest.json` `marks` holds BIST 100, USD/TRY (İş Yatırım) and gold (Yahoo) of both days (`prices.session_marks`).
  Without daily bars of the newest session, without marks, or for a share off the Smart Money list, `performance` measures the weekly closes as before; `perf.from`/`to` tell which.
- Company page: `Returns.rows` (`site/static/returns.js`) takes the 1-year row from there, so list, summary and table say the same; 3 months, 3 and 5 years stay on
  the last full week, and the note names both dates.
- Checked for 40 shares against İş Yatırım's closes: 36 equal, the other 4 had a split and agree with its adjusted closes. Median distance to the year-to-date return 3.3 -> 0.9 points.

## 2026-12-31 (round, 00:21 UTC) · Claude Code · Rights issues Yahoo applied to a few days only
- Yahoo divides the closes from some days before a rights or bonus issue and leaves the older ones: a false drop of 13-25% on a day the exchange
  moved a few per cent. `price_checks.py` passed drops under 25% as two limit days (`stale`). Now each stale move is measured against İş Yatırım
  (`scale_change`, `price-checks@4`): 12 of 107 are `source_error` (SKBNK twice, IHLAS, GSRAY, CANTE, HDFGS, PEKGY, AKYHO, FORMT, INTEK, QNBFK, TRHOL).
  Checked moves also hold `adj`, the official adjusted return, and `scale`.
- Weekly series: `checked_bridge` tries weeks from 8% (`CONFIRM`), and a week again without its smaller scale error; every bridge must still agree with the
  official closes. SKBNK's week of 2026-10-23 is -18% (was -36%), IHLAS 2026-06-05 -4.5% (was -27%).
- Smart Money and daily chart: `price_checks.rescaled` puts the bars before a flagged move on the scale after it with `adj`, only while the bars still show
  that move and never for a share whose scale changes all the time (`daily_moves`: KGYO, DUNYH). Checked for 78 shares over five years against the official
  adjusted closes: no day of the last year is off by more than 5%; older differences are the dividends İş Yatırım's series takes out. Charts cut at such a
  day have their history back (KRTEK 112 bars -> 1,702). ABD's smc.py needs no change (same reading rules; other price source checks).
- `smc.py`: a second run of the same session keeps a reading whose bar Yahoo withdrew since (ONCSM, PRKME).
- Open: the daily series of quant/screens/studies are still cut at a flagged day (`trim`); `rescaled` could give them their history back.

## 2026-12-31 (round, 21:21 UTC on 30 Dec) · Claude Code · Capital notices by the form's own headings; one unreadable notice no longer ends the step
- The evening run lost all of `market-events.py` because KAP did not give one notice. `Opener`: such a notice is left out and asked again by the
  next run; after 429 or 25 failures nothing more is asked; a failed search costs its own kind only. `insiders.page_text` raises KAP's own error.
- Capital notices: `capital()` reads the headings of KAP's form, not the words. 86 private placements and HALKB's public offering (3) were shown as "Bedelli".
  Types now: bedelsiz, bedelli, tahsisli, halka arz, azaltım; `parts` when one notice holds several. Rates come from the form's total row
  (`bonusPct` was empty in 92 of 113). Reader version per kind (`READ`); all 280 stored notices were read again.
- `price-history.py`: several notices of one bonus found the same cliff, which would have been divided more than once (`divide_cliffs`).

## 2026-12-30 (round, 18:21 UTC) · Claude Code · Older corrected year-ends; the close slot is 16:20 UTC
- `REVISED_SINCE` is 2021/12: 121 more year-ends' other notices read, 22 corrections used (tables of past years, back-tests from the correction's own date;
  no score of today changed). The page names all corrected years in one sentence (`Statements.revised` returns {text, links}).
- `run_plan` close slot 16:40 → 16:20 UTC: the only trigger that evening came at 16:29 and found nothing due. İş Yatırım's table is new by 19:13 Istanbul.

## 2026-12-30 (evening) · Claude Code · Smart Money half an hour after the close
- Owner's request. New workflow `kapanis.yml` + `research/close_run.py`: triggered from 16:37 Istanbul on, waits until 18:32, reads the closes from
  Yahoo, checks 24 shares with İş Yatırım's per-share service, runs smc.py and intraday.py against them (`MERCEK_CLOSES`), tests, publishes.
- Why not İş Yatırım's table: at 19:08 it still held the day before. Yahoo's closing price equalled the official one in 522 of 522 shares.
- market-latest.json is not touched; the full close run writes it and reads Smart Money again. `smc.main` never goes back to an older session.
- It publishes through the same queue (`group: analyses`). On a half day (last trades before 18:00) it gives up; the full run covers it.

## 2026-12-30 (round, 15:21 UTC) · Claude Code · Year-ends a company filed again
- TUKAS filed 2025 twice (a loss of 564 million, four days later a profit of 512); the site kept to the first notice everywhere. Also IDGYO
  (P/E 4.8 where the corrected twelve months are a loss), ULUSE, HUBVC and, for 2024, DUNYH, YESIL, CASA, MMCAS, MRGYO, RYSAS.
- `kap-statements.py` keeps the first notice as it was and stores the others of the year-ends from 2024 on beside it (`later`; `seen`: read).
  `statement_basis.build` uses the last correction of the same scope for today's figures (`revised`), `as_known` the first filing, and
  `corrections` / `latest_rows` let quant.py and screens.py take the correction from the day after its own publication.
- A company that files the standalone report alone in its newest period (ALGYO, ICUGS) is compared with its standalone year.
- Another month under the same label is another period, not a correction (BALSU). Test for a wrong choice: the next year's report shows the
  year before in its comparative column.

## 2026-12-29 (round, 18:21 UTC): a slow or cut İş Yatırım answer no longer costs a step its result
- The close run lost two steps: `share-history.py` was stopped after 30 minutes with nothing written, `broker-reports.py` ended on
  `IncompleteRead` (also on 12-28). İş Yatırım sends slowly (its share list: 629 KB in 22 to 33 s from here). `urlopen(timeout=)` limits
  each wait for bytes, not the download, and `IncompleteRead` is not an OSError, so no retry saw it.
- `research/netread.py` `read_all(response, seconds)`: limit for the whole answer, cut answers as ConnectionError, gzip unpacked. Used by every
  İş Yatırım reader of the scheduled runs (prices, isyatirim, history, statement-update, share-history, broker-reports), which now ask for gzip (3 to 5 times smaller). Use it in new readers.
- `share-history.py` leaves downloads that do not end two minutes after its budget, writes what it has and says how many were not read.
  Analyst theses get 6 minutes in all, one try each; an unread one is asked for again the next day.
- Checked: three real runs against the slow source end in time and every stored share count is unchanged.

## 2026-12-29 · Claude Code · Short AI texts from computed findings (ai_facts.py)
- Owner's choice: three short paragraphs (Özet, Güçlü ve zayıf yanlar, Neye bakmalı), about ten figures in units a reader uses.
- The model no longer sees the statement table. `ai_facts.facts` gives it about ten finished sentences (amount, real change, margin, net
  debt, free cash flow, profit source); add a new finding there, never a table to the prompt. No prices or multiples: they go stale.
- `ai-analyses.problems` refuses a reply with other headings, more than 14 figures, any figure the findings do not hold (compared with its
  unit, rounding allowed) or a percentage said to move the other way. The reason is printed in the run's log.
- Same models as before (free Nemotron first). The first run with this prompt is the night of 29 to 30 December: read the log's
  "reddedildi" lines before loosening a check.

## 2026-12-29 · Claude Code · Missing return table, old AI texts, weekly changes in the strip
- 12:51: İş Yatırım's page came with prices and ratios but without its return table, and all weekly, monthly and year-to-date
  returns were overwritten with nothing. `prices.read_table` now reads such a page again (30 s, 90 s); if it stays short, `keep_returns` takes
  the previous file's figures only for the same close and an unchanged price, the rest stays `null`, the contract says `partial`
  (`coverage.withReturns`, `returnsKept`) and `health.returns_gap` marks the source as failing.
- `ai-analyses.py` `BASIS` is `kap-power@3` (net debt less short-term investments). `contradicts()` puts texts with the old net debt or a
  price more than 20% away first in the queue. Bump `BASIS` whenever a figure the texts quote changes its method, and add the reason to
  `AiText.status` (`site/static/aitext.js`; a test compares the two marks). Such texts are folded on the page with the reason.
- Market strip: the US 10-year yield has the day's change (`TVC:US10Y`, `bonds` scan, basis points from `change_abs`). Sınai has no daily
  source; in a mixed strip weekly cells stand last and carry "haftalık".

## 2026-12-29 · Claude Code · Smart money chart redrawn (smcchart.js)
- The Smart money tab's candle chart moved out of `page.html` into `site/static/smcchart.js` (test:
  `tests/frontend/smcchart.test.cjs`). It is drawn at the pane's own width (and redrawn on resize), so text stays 11 px;
  a 720-unit drawing scaled to a phone had put labels near 5 px. Under 560 px it shows the last six months.
- Order blocks are solid, fair value gaps hatched with a dashed edge (both were the same green before), each box named OB /
  FVG at its start, tested zones paler. Premium / discount shading starts at the first bar of the swing range smc.py
  measured (found from `range.hi` / `range.lo` in the bars), not at the left edge of the year. Liquidity is violet.
  Labels have a halo in the pane colour. No change to `smc.py` or the data.

## 2026-12-29 · Claude Code · KAP's general notices, trustees, valuation tab
- KAP renamed the subject "Özel Durum Açıklaması (Genel)" on 2026-12-22; looking the old title up gave an empty list and
  `insiders.py` skipped every such notice without a word (211 read late). `general_subjects()` takes both titles and a known id,
  and a run of 7 days or more without any of them fails. Never let an empty subject list mean "skip" or, in the query, "all".
- `insiders.search` halves the period when KAP returns 2,000 rows, its cap.
- `trustees.py` / `data/trustees.json`: court-appointed trustees from the companies' notices; `current()` lets the newest decide.
  `site.py` turns them into risk flags with their own `url` (level `kayyim`, or `tek` for the owner's trustee). The hand-compiled
  `risk-flags.json` had none of KONTR, ALVES, VRGYO, SMRVA, BRKVY. The look back starts in November 2025.
- Valuation: `Valuation.usesBook` sends the scorecard's financial companies to justified P/B, with real rates when they report under
  TMS 29. A base cash flow of zero or less gives no value; a value over 3x or under 1/3 of the price carries a warning.
- `riskTop(r)` repeats the strong marks at the top of the first tab; the sources stay in the Risk tab (`riskHtml`).
- `signOf(v, d)` in page.html: a figure that rounds to zero has no sign. Use it for any new signed percentage.

## 2026-12-23 · Claude Code · Review of the live price agent
- `applyLive` draws everything only for the first prices; later polls go through `patchRegister`, `patchTape`, `patchFileQuote`. Do not call
  `renderFile` from a poll: it disposes the chart and clears what the visitor typed.
- `quoteTime` gives the time of a quote (receive time minus 15 minutes, at most the session's end). `withBars` keeps the 5-minute bars of
  `live.json`. Half sessions come from `Freshness.halfDay`; extend `RELIGIOUS_HALF` yearly.
- `package.json` is `type: module`: in a Node test `require()` of a `site/static` file returns nothing, read the global it sets.

## 2026-12-22 · Claude Code · Review of the screener metrics and the bridged trim (A12)
- `smc/<CODE>.json` bars are the full daily history (up to 6,800 bars, from 1999), not 130 sessions: never take a windowed figure from
  them without cutting by date. `lo52` now comes from the weekly closes, beside `hi52`, with the same break guard.
- `price_checks.load_flags()` returns every flagged day of a share (a list), and `trim` starts the series at the last one that is not
  bridged. Checking the last flag alone lets older jumps back in; `test_no_flagged_break_is_left_in_the_trimmed_published_series` guards it.
- `return_on_capital(now, scale)`: the tax rate is the period's own. Adding the year-earlier nine months is not a trailing twelve months.

## 2026-12-21 · Claude Code · UI 2.0 Phase 4: research snapshot
- `snapshot.js` reads row fields only (`sc`, `q`, `perf`, `hi52`, `rep.first`, `ev_dividends`, `cb`, `br.isy`, `dc`);
  page.html computes sector medians once (`SNAP_MED`, `Snapshot.sectorMedians(rows)`) and inserts the block before
  `#proBox`. Add a figure there only when it is already computed elsewhere; never derive a score in the browser.

## 2026-12-21 · Claude Code · UI 2.0 Phase 4: Benim ekranım
- Saved screens (`screens.js`, key `mercek.screens`) are version 2 `{ v, keys, sector, cols, sort, dir, name }`;
  version 1 `{ name, keys }` entries stay readable. Add a new list setting to `snapshot` and `restore` together.

## 2026-12-21 · Claude Code · Chart marks: timing fix (dogrulayici review)
- Marks go on the first bar that could react: a KAP notice at or after 18:00, or on a weekend, counts from the next
  weekday (`MARK_CLOSE`, `markDay`). Weekly / monthly bars are matched by calendar period (`periodKey`, the same keys
  as `aggregate`), because weekly closes in `prices/` are stamped on the week's last session (Friday) while aggregated
  candles carry the first. Intraday bars: the bar holding the notice's minute.
- `research/site.py` `first_filings()` → `rep.first` [[Istanbul 'YYYY-MM-DDTHH:MM', year, period]]: first publication
  per period (re-filings and corrections are not new statements). `rep.recent` is unchanged for the feeds.
- T marks are "Kâr payı bildirimi" (proposal and approval are both notices), need `grossPerShare > 0`, corrections
  left out. B says "fiyatlar düzeltilmiş" only when the weekly series has no `brk` jump within 10 days of the split.

## 2026-12-21 · Claude Code · UI 2.0 Phase 4: chart event marks
- `chartMarks(r)` in page.html feeds `opts.marks` ([{ d, k: F|B|T, text }]); `prochart.js` registers `MERCEK_MARKS`
  once per library (WeakSet) and places marks with `placeMarks`. Colours come from `opts.colors()` through
  `extendData` and are refreshed in `theme()`.

## 2026-12-21 · Claude Code · UI 2.0 Phase 4: Veri ve yöntem
- `provHtml(r, h, lp)` in page.html passes facts to `Provenance.html`; add a row there when a new data block enters
  the company file (what, source, https url, date, limit). Rows without `source` are dropped by design.

## 2026-12-21 · Claude Code · UI 2.0 Phase 3: market map
- `heatmap.js` lays out; page.html `drawTmap()` draws `#tmBox` (absolute divs, `data-open` opens the company) and
  redraws on width change (ResizeObserver). Period clips live in `Heatmap.PERIODS`; wording in `TM_WHAT`.

## 2026-12-21 · Claude Code · UI 2.0 Phase 3: command palette
- `site/static/palette.js` ranks; page.html builds the items on every open (`palBuild`: commands, `#side [data-view]`
  sections, `Columns.PRESETS`, `SCREENS`, rows) and runs the chosen item's `run`. A new section, preset or filter
  shows up by itself. The global Escape handler ignores Escape while `#pal` is open.
- Column `pspk` (52-week price line) loads `prices/<code>.json` per row through `pskObserve` (called after each
  register chunk); `PSK` caches the SVG per code. Keep new per-row fetches behind the same observer.

## 2026-12-21 · Claude Code · UI 2.0 Phase 3: column views
- `site/static/columns.js` holds what each list column is (META), the presets and the narrow-screen order; the
  value getters and cells are `COLDEF` in page.html (one entry per column: sort value, cell, td class). Add a
  column in both. Genel bakış keeps the old classes (`GENEL_CLS`); other views use `Columns.prio`.
- `comparable(r, day)` takes a date string (YYYY-MM-DD), not an epoch day.

## 2026-12-21 · Claude Code · UI 2.0 Phase 2: market strip, layout shift
- `site/static/marketstrip.js` (test `tests/frontend/marketstrip.test.cjs`) renders `#mstrip` above the list from
  `benchmarks.json`: weekly closes only, change from the previous week (bp for `US10Y`), 26-week line, 'eski' after
  10 days, missing series named. Breadth counts every row: delayed change if any, else `r.rt`, else "Gözlem yok".
- `price-history.py` adds optional XU030, XBANK, XUSIN, BRENT (BZ=F), VIX, US10Y (^TNX) to `benchmarks.json`;
  `JUMP` sets a per-series week-on-week limit (VIX 4). Required stay XU100, USDTRY, GOLD.
- `#viewList[data-boot]` is `visibility:hidden` until `renderStrip()` has run (every path removes it: no rows, no
  module, data load failure). `#proBox.hold` keeps the chart's height while it loads; removed on mount, no series or
  no bars. Do not drop these without measuring CLS (both were the cause of 0.1–0.3).
- `.file.stuck` (IntersectionObserver on `.file-head`, `headSeen`) shows `.tabid` (`Workspace.idLine`) in the sticky tabs.

## 2026-12-21 · Claude Code · UI 2.0 Phase 1: workspace modes

- `site/static/workspace.js` owns the desktop layout state: body classes `ws-terminal` / `ws-screener` / `ws-focus`
  and `ws-rail`, the splitter (`#split`, CSS variable `--split` on `#desk`), and `mercek.ui.v1` in localStorage.
  page.html calls `WS.opened()` from `select()` and leaves Odak on Escape. Checklist: `docs/UI_UPGRADE_STATUS.md`.
- The list's columns now drop by the list's own width from 1180 px (`.register` is a size container from 1180 px;
  `.hide-m` only applies at 761–1179 px). Add a list column with a `cqN` class, not a viewport media query.
- Sidebar items carry `<svg class="vi"><use href="#i-..."/></svg><span class="lbl">…</span>`; the sprite is at the
  top of `.app`. The MADP link built by `site.py` follows the same markup.

## 2026-12-21 · Claude Code · Intraday chart intervals and drawing styles

- `research/intraday.py` writes `data/intraday/<CODE>.json` (`{date, h?, m?}`; `h` 60-minute bars for a year, `m`
  15-minute bars for 60 days; each series is column arrays `{t0, dt, o, h, l, c, v?, d}`: first bar epoch second,
  minutes since the previous bar, `d` the session it was checked against) and `intraday-summary.json`; analyses.yml
  runs it after each `smc.py` under `timeout 20m`. A series that fails its checks is filled from the published file
  by `intraday_merge.py`; the chart ignores a series more than a week behind the daily bars. Not committed (`.gitignore`). `publish-site.sh` merges published files with
  `intraday_merge.py`; `publish_guard.DIRS` includes `intraday` (BIST only; ABD has no such dir).
- Yahoo stamps hourly .IS bars at :30 (09:30 … 17:30) plus an 18:00 auction print for its latest session only
  (earlier days end at 17:30 / 17:45, so their last candle is not the official close); the 09:30 hourly bar holds trading
  from 10:00 but no volume. 15-minute bars start at 09:45 (auction, no volume). `prochart.groupIntra` relies on this.
- `prochart.IVS` rows are `[key, label, title, group, intraday source, block minutes, KLineChart period]`; `FAV` are the
  buttons on the bar. Drawings keep `style: {color, size, dashed}`; the last style is `mercek.cizimstil`.
- The edit bar's z-index must stay above KLineChart's pane separator (it was hidden under it at 15).

## 2026-12-21 · Claude Code · Chart indicators with usage notes; education page

- `site/static/indicators.js` holds every chart indicator: menu (`DEFS`: key, name, group, price pane or lower pane,
  builtin/custom, parameters, `needs` hl/v), formulas (`CALC`), figures, colours, reference levels and the Turkish
  usage notes (`HELP`). Add an indicator there, with a note and a test in `tests/frontend/indicators.test.cjs`; custom
  keys must not clash with KLineChart's built-in names (Williams %R is `WPR` for that reason).
- `prochart.js` reads `window.MercekInd` and falls back to its short built-in list when the file is absent.
  The stored choice is still `mercek.gostergeler`.
- `site/static/egitim.html` (education) renders the same notes; chart notes link to `egitim.html#g-<KEY>`. Its read
  marks are `mercek.egitim` (browser only). The market switcher now has four items on BIST, Kripto, ABD and Eğitim.
- Facts on the education page (session hours, limits, settlement, TMS 29, US rules, crypto regulation) are stated
  generally; update them when the rules change.

## 2026-12-21 · Claude Code · TradingView-style technical chart on the full daily history

- `research/smc.py` now stores the whole daily history (Yahoo `period1=0`) in smc/<CODE>.json; the Smart Money reading
  is computed on the last 366 days only (`YEAR`), so smc-summary and the list badges are unchanged. Readers of
  `bars` other than the chart: `smc_merge.last_bar` and `smc_due` (last bar only) and page.html's small price chart,
  which slices the last 130 bars. Do not move the analysis onto the full series without re-checking the zones.
- `site/static/prochart.js` mount API: `{code, bars (daily), line (weekly closes fallback), note, lineNote, start:
  {range, iv, scale}, colors, store, onChange}`; the old `{series}` form is still read. Drawings are one list per
  share (`mercek.cizim.<CODE>`), shared across intervals; the stored range/interval/scale is `mercek.pc`.
- Full screen moves the chart node to `<body>` (the page's moving ticker sits above any fixed box inside the layout)
  and puts it back on Escape or the button.

## 2026-12-21 · Claude Code · Carbon redesign, filter panel, charts open by themselves

Owner (2026-12-20/21): "daha profesyonel", "tasarımı değiştir, gerekirse GitHub reposu bul ve uygula", "çizimler ve
grafikler direkt gelsin, uzun süreli gözüksün", "gereksiz detayları kaldır, ayrı bir filtreleme kısmı, alt başlıklar,
yanına ne için kullanılabileceğini yaz", "kriptoya da uygula". This replaces the amber terminal palette of the
earlier redesign; the rest of the layout (ledger desk, sidebar, tape) stays.
- **Basis: IBM Carbon v11** (github.com/carbon-design-system/carbon, Apache 2.0). Token values from `@carbon/themes`
  11.88; rules in `docs/DESIGN_SYSTEM.md` section 7. Only `:root` tokens and a few component rules changed in
  `page.html`, `madp.css`, `kripto.css`; undo = revert those blocks.
- **Filters**: `site/static/filters.js` (+ `tests/frontend/filters.test.cjs`, in tests.yml, analyses.yml,
  release.sh). The sidebar is navigation only; `FILTER_GROUPS` titles are the panel's headings and must have a line
  in `GROUP_HELP`; a new screen needs a line in `HELP` (the test caps them at 110 characters). Literature screens
  split into three groups by `group`. The smoke test checks every filter's count against the list.
- **BIST chart**: `proMount` builds the KLineChart when `#proBox` scrolls into view; periods "5 yıl · haftalık"
  (prices/<CODE>.json closes, a line, drawings under `mercek.cizim.<CODE>.h`) and "6 ay · günlük mum" (smc bars,
  `mercek.cizim.<CODE>`); the whole series fits at first. The volume pane is off on the weekly line (no volume).
- **Kripto**: TradingView opens on daily candles over five years (`range: '60M'`, default interval `1d`); sections
  reordered (coin selector sticky, chart right under the market overview), long tables clipped with "Tümünü göster",
  method notes closed by default. Money uses `trn`/`mlr`/`mn` as on the BIST page.
- `daily-summary.py` prompt asks for Turkish number format and "ortanca" (the summary wrote "-0.13", "median").
- `sw.js` CACHE → `bilanco-v11`.

## 2026-12-21 · Claude Code · SMC catch-up also checks the published files

- data/smc/ is not committed: per-share SMC files reach the site only through the publish of the run that made
  them. 2026-12-18 20:04 UTC: smc.py read the 18th, the summary was committed, the gh-pages push timed out (fixed
  since with retries); later runs found the summary current, so the site kept the 17th's bars and zones under a
  list dated the 18th. `smc_due.py` now also reads a sample of 20 published files (live gh-pages tree) and is due
  when most end before the summary's date. If gh-pages cannot be read it checks the summary only, as before.

## 2026-12-20 · Claude Code · BIST: chart with drawing tools (KLineChart)

- Owner asked for the TradingView chart on BIST and ABD too. TradingView's free widget refuses Borsa İstanbul symbols
  ("This symbol isn't available here"; licensing): do not try to get around it. The stock file's Özet tab instead gets
  "Çizim araçları ve göstergelerle aç" under the price chart: `site/static/prochart.js` (test `prochart.test.cjs`)
  draws the smc/<CODE>.json daily bars (about 130 sessions, research/smc.py safeguards) with KLineChart 10.1.1
  (Apache 2.0, vendored as `site/static/klinecharts-10.1.1.js`, loaded only on click). 12 drawing tools, 10
  indicators; drawings per share in localStorage (`mercek.cizim.<CODE>`), indicators in `mercek.gostergeler`.
- The smoke test serves a synthetic smc/THYAO.json (a local build has no smc/ files) and draws a horizontal line.
- ABD got TradingView's widget in the company file (abd-mercek `site/static/tv.js`), on request only.

## 2026-12-20 · Claude Code · Kripto: TradingView chart with drawing tools

- Owner did not like the look of the Lightweight Charts chart and asked for drawing and chart tools. The live chart
  section now embeds TradingView's free Advanced Chart widget (`site/static/kripto.tv.js`, test
  `kripto-tv.test.cjs`). The page's own chart stays as the fallback when the widget is blocked (`?grafik=basit` forces
  it). Do not read data out of the widget; it is TradingView's frame. Keep its credit link. See docs/KRIPTO.md.
- CSS `display:flex` on `.filters` beats the `hidden` attribute: elements that toggle `hidden` need an explicit
  `[hidden]{display:none}` rule (the smoke test caught it).

## 2026-12-20 · Claude Code · Kripto: live candlestick chart

- Owner asked for a live chart "like TradingView". `site/static/kripto.chart.js` (tested in `kripto-chart.test.cjs`)
  draws the open coin's candles from Binance (kline stream, REST fallback), OKX and Gate (polled) with TradingView's
  open-source Lightweight Charts 5.3.0, vendored in `site/static/` with its Apache 2.0 licence. Nothing is read from
  TradingView itself (its data is not licensed for reuse); the page only links to the pair there. See docs/KRIPTO.md.
- Classic page scripts share one global scope: top-level `const` names in two scripts collide ("already declared")
  and the second script does not run. `kripto.chart.js` is wrapped in an IIFE; the chart test loads both together.

## 2026-12-20 · Claude Code · Kripto: live prices in the browser

- Owner asked for live crypto data. `site/static/kripto.live.js` (tested in `kripto-live.test.cjs`) connects the
  visitor's browser to Binance (stream, REST fallback), OKX and Gate (polled); KuCoin and Bybit have no CORS. Live
  prices are shown beside the daily analysis and never enter it (indicators stay on completed bars). See docs/KRIPTO.md.
- Browser timer functions must not be called as methods of another object ("Illegal invocation"): the module wraps
  them. The Node test uses fakes, so only the browser smoke catches that kind of bug.

## 2026-12-19 · Claude Code · Kripto: new coins and founders

- Owner asked for the founder content and new-coin discovery planned on the Kripto page. Two scripts, both on the night
  duty after `crypto.py` (one workflow step, 30 minutes, each keeps its previous file on failure):
  `research/crypto-new.py` → `data/crypto-new.json` and `research/crypto-founders.py` → `data/crypto-founders.json`
  (both committed; `site.py` strips their caches from the site copies). See docs/KRIPTO.md.
- New coins are a screening list with risk notes (young, low float, deep fall, thin volume, small cap), not a score or
  a signal. Stablecoins, wrapped, tokenized stocks, funds and treasuries are excluded by category, and coins pegged to
  1 USD by price. Do not add rankings or buy wording.
- Founder check rule 2 (2026-12-20): a seed name must share a sentence with a founding verb; the 250-character window
  passed backers and buyers. Use the article's own spelling ("Craig Steven Wright").
- Founders come only from Wikidata (CC0) and a hand-made seed (`research/crypto-founders-seed.json`) whose names must
  pass a check against the English Wikipedia article text. When editing the seed, use the founder names the article
  states; a name that fails the check is not published. CoinPaprika's free API was rejected: its licence is personal use.
- The page code is in `site/static/kripto.js` (pure helpers exported and tested in `kripto.test.cjs`); external links
  go through `safeUrl` (http/https only) and open with `noopener noreferrer nofollow`.

## 2026-12-17 · Claude Code · Kripto page (technical analysis)

- Owner asked for a third page: crypto, technical analysis first; founder content and new-coin discovery later.
  It lives in this repository as `kripto.html` (BIST and ABD menus link to it); it can move to its own repository later.
- `research/crypto.py` → `data/crypto.json` (committed) and `data/crypto/<SYM>.json` (gitignored, carried over on
  publish by `crypto_merge.py`, like MADP and SMC). Night duty only. Sources: CoinGecko, Binance public market data,
  Coinbase (check), alternative.me. No key.
- Indicators are computed in Python; `site/static/kripto.js` only draws them (Node test `kripto.test.cjs`, smoke
  `kripto-smoke.cjs`). Nothing here is a tested signal; do not add buy/sell wording without a backtest. See docs/KRIPTO.md.

## 2026-12-16 · Claude Code · MADP v4: every stock, both markets, pooled tests

- `madp.py --live` covers every BIST stock in the daily cache with at least 750 traded bars, plus the current S&P 500 and Nasdaq (≥ $1 bn) lists read from the public ABD Mercek site (`madp_market.us_universe`). A US ticker with the same code as a BIST stock is skipped (codes key the index and the detail files). `madp_panel.py` no longer has a CLI: `madp.py` calls `run()` once per market (top 150 BIST, top 300 US).
- The primary significance test is the pooled cross-stock test (`madp_engine.pooled`): Brier averaged over stocks per date, Newey–West max(5, 2h), BH across 2 markets × 5 horizons. Per-stock q and component rows are exploratory. Do not add primary hypotheses or tune settings on the 2025+ test; the ledger is the clean test.
- Storage: `data/madp.json` is a compact index and is committed. Per-stock detail `data/madp/<code>.json` is gitignored. `publish-site.sh` restores published detail files with `madp_merge.py` (same version, code still in the index; newer published dates win), as it does for SMC. `madp` is in the publish guard's directory list.
- Ledger `madp-ledger@2`: kinds `stock-BIST`, `stock-ABD`, `panel-BIST`, `panel-ABD`, monthly files, compact rows, with a `runs` table. A market is recorded only when its input is fresh. The ledger rules from v3 still apply (append only, never edit, restore from git). No v1 entries were ever written.
- The workflow step runs on night and close duties, `--jobs $(nproc)`, 45 minutes. A local run of about 1,600 stocks took 12 minutes on 4 cores.
- Safeguards from review: a live market below 90% of its last run's stock count keeps the previous results (so a partial download cannot shrink `madp/` past the publish guard). Detail files are staged and moved in after the index is written. `madp_merge.py` keeps only detail files whose version and date match the index. Primary BH always covers every market in the index. See docs/MADP.md, Version 4, Safeguards.

## 2026-12-16 · Claude Code · MADP v3: forecast ledger, base-anchored blend, pooled model

- The 2025+ evaluation was seen while MADP was developed, so it cannot validate it. The real test is the append-only ledger `data/madp-ledger/<kind>-YYYY-MM.json` (`research/madp_ledger.py`). Each scheduled run freezes the day's forecasts once, between the close of their date and the next session's close. It never backfills and never changes a frozen entry. Outcomes (y, r, x) are filled once, after 5 confirmation bars. Windows with a daily move of 40% or more, or dates that left the series, are void (y = −1) and are counted rather than dropped. `save` checks that the files on disk are only extended. Month files carry a running count, and months must be contiguous. A ledger with fewer entries than the last snapshot's `ledger.count` aborts the run (snapshot unchanged). Non-live runs carry that count forward. Never hand-edit, prune or regenerate these files. If they are lost, restore them from git history.
- `madp.py --live` writes kind `stock`, and `madp_panel.py` writes kind `panel`. Both are in the commit list of `analyses.yml` and are copied to `site/dist/madp-ledger/`. Known limit: if the data commit step fails, that day's entries are lost. Their window has closed by the next run, and the snapshot count on `main` does not reveal the gap. A failed `Değişiklikleri kaydet` step therefore means missing ledger days.
- The final blend (index 14, `madp@3`) weighs base, v1 and the KNN/DTW/GARCH/EGARCH group on matured log loss. Its 15% floor is always on base, and its losses are divided by h. v1 (index 9) is unchanged for comparison. These settings were chosen before looking at results, not tuned on 2025+. The page still reads `madp@2` until the first scheduled run.
- `research/madp_panel.py` → `data/madp-panel.json`: one multinomial logistic per horizon over the 150 most liquid BIST stocks each session, from the daily cache. Liquidity is the trailing 60-session median raw traded value. Refits every 126 sessions use only matured labels. C, TOP and the features were fixed before the first run; do not tune them on the reported test. The cache holds current listings only (survivorship), and this note is shown on the page. The quintile spread is a gross ranking diagnostic, not a backtest.
- First local run (cache of 2026-12-11, test 2025+): the panel beat trailing base rates at 1, 3 and 5 days (BH q 0.017 / 0.002 / 0.026 across five horizons), with Brier gains of about 0.004. It did not beat them at 10 or 20 days, and it is overconfident on "up" at 20 days. The spread is not significant. These are first-run numbers on a survivor universe; the ledger decides.

## 2026-12-16 · Codex · MADP v2

- The scheduled workflow runs madp.py --live on normal Mercek refreshes. Generated data/madp.json is served by site.py and links from the analysis menu and Indicator Lab. Per-symbol close date and delayed quote are distinct. See docs/MADP.md for the two-market data safeguards and v1 comparison.
- A release must test the actual snapshot as well as the offline fixture. Run MADP_LIVE=yes with tests/frontend/madp-smoke.cjs and a served site/dist.

## 2026-12-16 · Codex · Markov direction pilot

- See docs/MADP.md. Daily cache input, separate archived two-market study. Optional Indicator Lab link appears only with a generated data/madp.json. Keep the private app unchanged. The archival forecast is not a live signal.
- Test against base rates. First-order Markov did not beat them on average in this study. Compare against technical logistic before claiming any incremental value.

## 2026-12-09 · Claude Code · one disclaimer, menu groups

- "Bu sayfa bilgi amaçlıdır; yatırım tavsiyesi değildir." lives once, in the page footer (`#foot`, shown under every view). Do not add the sentence back to view notes; only the two AI boxes keep their own (generated text).
- The menu has two groups, Piyasa and Analiz; the weekly/broker report is in Piyasa. Avoid one-item groups.

## 2026-12-08 · Claude Code · QNB takas report, new design (takas@3)

- From 2026-12-08 the report has a spacer image and six tables, ARTAN and AZALAN side by side, Turkish numbers. `takas.py` reads each image as two halves, joins the summary split over two images and places the decimal point by the source's fixed format (OCR drops the comma). The 3- and 4-image layouts are read as before. Checked by eye on 12-08: 70/80 values, 0 wrong.
- If the layout changes again, health's `takas` check fails with 0 rows. Download that day's images, look at them, add a `LAYOUTS` entry and a test with that day's values.

## 2026-12-05 · Claude Code · 15-minute schedule removed (owner's choice)

- The owner chose option (b) of 2026-12-04: `analyses.yml` no longer has the `*/15 7-15 * * 1-5` schedule. GitHub fired 1–5 of its ~36 daily triggers, so it delivered almost nothing and crowded the other schedules. The four remaining schedules (02:23 nightly, 08:37 noon, 16:40 after close, Saturday 05:07) all run `live.py`, so delayed prices refresh a few times a day.
- The conditions that skipped work on the 15-minute runs are gone; broker reports run on every weekday run and buybacks always look back 35 days.
- The site no longer promises 15-minute updates: the stamp reads "Gecikmeli fiyatlar · son işlem … · günde birkaç kez yenilenir". Do not restore a high-frequency schedule without the owner; an external trigger (`repository_dispatch` from the scheduled task) was option (a) and was not chosen.

## 2026-12-03 · Claude Code · overnight rounds (owner asleep; both repos)

Durable decisions, so later agents do not undo them:
- **Price breaks.** Site numbers never span a confirmed unadjusted jump (`price_checks.weekly_break(s)`). Price files carry `brk` and `spl`. The portfolio ledger values past weeks at traded prices (`portfolio.js` `splitFactor`) and warns when bonus shares were not entered (`missingSplits`). Bonus shares are not added automatically, on purpose.
- **Data contract everywhere.** Code-keyed maps and files whose own `sources`/`asOf` mean something else use a sidecar `<name>.meta.json` (`contract.write_sidecar`/`meta`). `contract.py` and `tests/test_contract.py` are identical in both repos; keep them that way.
- **Research classes (§14)** on BIST screens, the indicator lab, ABD pairs and the ABD backtest: Exploratory / In-sample / Out-of-sample / Robustness tested / Insufficient data / Methodologically invalid. Holdout confirmations are BH-corrected among the chosen ones.
- **Initial payload.** Insider texts, Piotroski items (`co/<CODE>.json`) and the report feed (`reports.json`) are not in `data.json`. The list renders in chunks (`REG_GEN`), and `livePrice` is cached per row and per `live.json`. Bump `sw.js` `CACHE` whenever the layout changes.
- **Accessibility gate.** Both smoke tests run axe-core; serious or critical violations fail a release. Scrollable boxes become labelled regions automatically.
- **Owner keys.** `EVDS_API_KEY` (BIST: real returns, the CBRT funding factor; `research/evds.py`) and `SEC_USER_AGENT` (ABD: a secret, preferred over the variable). Never write either value anywhere; the code skips quietly without them.
- **Weeks.** ABD weekly series use `common.weekly`: an unfinished week keeps its last close's date, and lab returns use complete weeks only.

## 2026-11-29 · Claude Code · master plan, Milestone 1 start (feature branch)

Owner's master plan received: work on `feature/mercek-research-upgrade` in both
repos, no merge or publish without approval; the scheduled improvement task is
paused. Audit, architecture, plan and status are in `docs/AUDIT.md`,
`docs/ARCHITECTURE.md`, `docs/IMPLEMENTATION_PLAN.md`,
`docs/IMPLEMENTATION_STATUS.md`. Highlights: tests + CI, statement registry
from KAP, actual publication dates in backtests (estimate was too early for
473 company-periods), missing lines no longer zero, indicator coverage for all
130 files, `time` column and alert-only series in the indicator lab.

## 2026-11-29 · Claude Code · data audit 2 (dividends, buybacks, insiders)

Checked against the KAP notice pages and their PDF attachments.
- **Dividends (`market-events.py`)**: only 7 of 46 cash dividend decisions
  had an amount. KAP's table puts the payment label between ISIN and amount
  ("TREASTR00013 Peşin 2,1911471 219,11471", "1. Taksit", "TOPLAM"); the
  regex did not allow it. It also took the largest amount of any share group;
  now the traded group (not "İşlem Görmüyor") and, for instalments, the TOTAL
  row. `--reparse`: 46 of 46 now have an amount; 5 checked by hand (AKFGY
  0.0137, TGSAS 0.30, TBORG 9.52, ASTOR 2.19, PLTUR 1.2176 TL gross).
- **Buyback ratios: correct.** 5 notices (MCARD, ATATP, BORSK, GENTS,
  KOCMT): the stored ratio is the cumulative share of capital the company
  states.
- **Insider trades (`insider-trades.py`)**: buy/sell amounts were right (411
  of 411 notices equal the totals in their own text; none changed on
  reparse), but the share-after column was wrong in 197 of 748 PDF notices:
  pdftotext wraps the long nominal holdings onto the lines around the date
  line, which shifted the columns (EKSUN showed 15% after a buy at 74%). Rows
  are now read by position (first two numbers buy/sell, last four capital and
  vote shares before/after); dot-decimal percentages ("36.680") are handled.
  `--reparse` re-reads stored PDF notices.
- **Insider de-duplication (`site.py`; since 2026-12-29 `research/insider_rows.py`, where equal amounts by
  different people are separate trades: KAP lists 29% of KLRHO for each brother)**: members of a group acting together
  each file the same trade (KLRHO: three filings, identical amounts and
  shares before/after) and companies refile their insiders' trades; one is
  kept. The page got only the newest 10 trades, so the 30-day net was cut for
  8 busy companies (TKFEN 50 trades); now every trade of the last 45 days is
  sent (the box still lists 8).
- Also: chart note "değişim %-38" → "-%38"; tiny dividends show 4 decimals.
- Tests: views (all screen counts), lab, stock files TBORG/AKFGY/EKSUN/KLRHO,
  axe 0.

## 2026-11-29 · Claude Code · CI data commit fixed

- The 29 Nov nightly run (started 8 h late by GitHub at 10:41 UTC) collected
  and published fresh data but committed nothing: `git add <27 files>` fails
  as a whole when one path is missing, and `data/notify-state.json` does not
  exist until Telegram is set up; `2>/dev/null || true` hid it. The step now
  adds each existing file in a loop, and before pushing replays the data
  commit on the latest main (`pull --rebase -X theirs`), so a push by another
  agent during the run no longer loses it either. Dry run: 26 of 27 paths
  added, notify-state.json skipped. The lost commit is regenerated by the
  next run (Monday 02:23 UTC); the published site already has that data, so
  this round did not republish from the older checkout.
- The same run checked the new pieces in CI: indicator lab `--mode today`
  (109 indicators, 26 min on the runner) and the SMC keep-newer rule (no
  local SMC on Sunday, all 603 published files kept).

## 2026-11-29 · Claude Code · data audit 1 (three suspect screens)

Checked against KAP notice pages, borsapy (via the surucu MCP, split-adjusted)
and Yahoo daily closes.
- **Devre kesici 5+ (30 gün) = 221: correct.** Each KAP "Pay Bazında Devre
  Kesici" notice is one trigger on one share; no duplicates; 3 random notices
  match KAP. The market fell hard (XU100 −22% since 30 Aug, median share −35%
  in 60 sessions): 506 shares had at least one trigger in 30 days.
- **İndirim bölgesinde = 521 of 603: correct**, same fall: 562 shares sit in
  the lower half of their 60-day range. Ranges for HEKTS, REEDR, ALKIM match
  borsapy. Found instead: `data/smc/` is not committed, and a hand publish
  from a checkout with an old copy replaced the charts CI had published
  (bars ended 20 Nov). `publish-site.sh` now keeps, file by file, the
  published SMC file whose last bar is newer (as for live.json); SMC rebuilt.
- **1 yılda BIST 100'ü geçen: two bugs in `price-history.py`.**
  (1) Yahoo stamps a weekly bar with the first day of its week but the close
  is the week's last close; points are now dated with the last weekday of
  their week (Istanbul time), so "close on or before day X" never reads a
  later close (ARMGD's weeks run Wed–Tue: its 1-year start read a close 3 days
  later). (2) The KAP bonus-issue adjustment divided KLRHO's history by 1.8
  although Yahoo had already adjusted it (1-year −79% shown, −88% real). It is
  now applied only where Yahoo's daily closes show a one-day drop beyond the
  10% limit that matches the ratio (no series needs it today). After the fix
  563 of 564 one-year returns equal the daily-series figure exactly.
- Year-to-date figures come from İş Yatırım; KLRHO −94% checked against
  borsapy (170.14 → 10.09). `pct`/`pct100` and the compare table's drawdown
  printed "%-94"; now "-%94".
- Tests: views (all screen counts), lab, literature, stock file, axe 0.

## 2026-11-29 · Claude Code · indicator lab (NovaTrade / QuantDinger library)

- Owner asked to use https://github.com/MrRakun35/NovaTrade (a public copy of
  QuantDinger, Apache-2.0). Its 445 indicator scripts run on a pandas OHLCV
  frame and return buy/sell marks. 130 that emit buy marks, run on BIST data
  and use no file/network/process access are copied unchanged to
  `research/vendor/quantdinger/indicators/` with `LICENSE` and `NOTICE.md`
  (attribution; the QuantDinger name only as credit).
- `research/daily-prices.py` now also caches open/high/low (same Yahoo call).
- `research/signal-lab.py` → `data/signal-lab.json` (copied to
  `site/dist/signal-lab.json`; strong indicators with today's marks also in
  `meta.sig` → left-column filters `sig_<id>`). View "İndikatör lab"
  (`#/indikator-lab`), sortable table, today's marks, look-ahead list.
- Method: default parameters (display switches on only when the defaults give
  no buy mark); all visible buy series of an indicator, hidden series skipped.
  **Look-ahead test**: each indicator re-run on data cut at sampled mark bars
  and at 1–5 bars later; 15 indicators (zig-zag, order blocks, pivots…) only
  show their mark 5+ bars later or not at all, and are reported separately.
  Range Breakout draws its mark one bar early; it is measured from the bar
  after. Event study: 10/21-day return minus the liquid equal-weighted
  average, each mark clipped to ±50 points with the same clip applied to all
  liquid shares that day as the zero point (without that, 59 indicators
  looked significantly negative; with it, 26), monthly t-statistics.
- Result (Jul 2022–Nov 2026, 606 shares, 109 tradeable indicators): 2 with
  t ≥ 2 (two divergence counters, +0.35%/21 days, below the 3.4 multiple-test
  threshold); 26 significantly negative, among them AlphaTrend, Supertrend
  variants, Half Trend, Turtle, PMax: trend followers fire after a rise and
  BIST shows short-term reversal (same as the reversal factor).
- CI: full run weekly on the Saturday cron (~15 min on 4 cores), `--mode
  today` (full history, tradeable indicators only) on the other non-live
  runs; `--mode study` redoes the event study from `/tmp/mercek-signal-marks.pkl`.
  Health check `signals` added.
- Checked: Playwright at 1440/1024/390 (no sideways scroll, sort, "Listede
  göster" count = card count), axe 0 violations dark and light, no JS errors.

## 2026-11-29 · Claude Code · literature screens with BIST tests

- Owner pointed at alphakademi.com (45+ technical scan cards, no sources, no
  tests) and asked for literature-based screens. `research/screens.py` →
  `data/screens.json` (copied to `site/dist/screens.json`; memberships also in
  `meta.lit` for the left-column filters `lit_<id>`).
- 20 rules, each with author, year, title and the original finding:
  technical (George & Hwang 52-week high, Jegadeesh & Titman 12-1, Minervini,
  Brock-Lakonishok-LeBaron golden cross, Faber 200-day, Connors RSI(2),
  Donchian 20-day, Morales & Kacher pocket pivot, Gervais et al. high volume,
  Bollinger squeeze, Ang et al. low volatility), fundamental (Piotroski F,
  Greenblatt, Altman Z'', Beneish M with sales growth relative to the BIST
  median because of inflation, Novy-Marx gross profitability, Sloan accruals,
  Graham) and events (Ikenberry buyback + value, Lakonishok & Lee insiders;
  no test, one year of event data).
- BIST test: first trading day of each month from Jan 2023, liquid stocks
  (60-day traded value above the 30th percentile), hold 21 trading days,
  equal weight, vs the liquid universe and XU100; statements only after their
  publication dates. Uses the daily cache from `daily-prices.py` (same CI
  step; numpy installed there). Results Jan 2023–Oct 2026: 52-week high
  +3.2%/month t=3.3, Minervini +1.6% t=2.7, 200-day +0.7% t=2.7; RSI(2),
  pocket pivot and high-volume screens negative; value/quality screens flat.
  The page warns about multiple testing, survivorship and no costs.

## 2026-11-29 · Claude Code · IPO list fixed

- "Son 1 yılın halka arzları" showed 2 companies. Causes: (1) KAP events were
  collected for 120 days only; (2) "Halka Arz Sonuçları" notices are filed by
  the underwriting broker under its own code (TERA, INFO, A1CAP, TSKB, GEDIK),
  and the site used them as the IPO record, so brokers looked like IPOs and
  real IPOs were missing.
- Now: `market-events.py --kinds ipo,ipoResult --days 400` backfilled; the IPO
  record is the company's own "Payların İşlem Görmeye Başlaması" notice (40 in
  400 days; each matches the start of its price history within 5 days).
  First close after listing comes from `daily-prices.py` (`firstDay`,
  `firstClose` in liquidity.json), used only if within 10 days of the notice.
- `price-history.py` keeps series from 8 weeks (was 20): 13 recent IPOs had no
  price chart (604 series now).

## 2026-11-29 · Claude Code · design quick fixes (round 1)

- One signed percent format in Turkish order via `sPct(v, digits)`: "+%5,4",
  "-%23" (Turkish puts % before the number; the critic's "-23%" was not used).
- List: no "kapanış" under every price (time only while the session is live),
  "Yapı" → "Eğilim" with plain coloured ▲/▼, selected row marked by a 2px amber
  line instead of a fill, phone pulse strip fades at the right edge.
- Tested: every screen count vs table, all view links, axe 0 (dark, light,
  phone), no sideways scroll at 1440/1024/390.

## 2026-11-29 · Claude Code · terminal redesign

Owner asked for a tidier, terminal-like site (reference: a BIST terminal with
a left menu, index bar and ticker tape) that does not look AI-generated, with
data on the left.

Design plan (keep to it; `tasarim-elestirmeni` checks against it):
- Colour: dark default (`data-theme`, stored in `mercek.theme`), base #0f1620,
  panels #151e2a/#1b2633, lines #263445, text #dbe4ec, accent amber #e8a33d,
  up #3fb68b, down #ef5d68. Light theme keeps the same roles with a dark
  amber #8a5200 accent. Avoided on purpose: neutral #111 black, acid green,
  terracotta, gradients, shadows.
- Type: IBM Plex Sans for text, Plex Sans Condensed for headings, Plex Mono
  for figures only.
- Layout: grid shell `.app` = top bar (logo, weekly XU100/USD/gold, search,
  theme) / left column (menu groups, then every screen with its live count)
  / main / bottom tape (watchlist or 25 largest with prices, then 3 days of
  KAP events). Under 900 px the left column is a drawer (☰); the only motion
  is the tape, paused on hover and off with reduced motion.
- Copy: short, plain; no sales tone.

Technical fixes in the same pass:
- Yahoo's weekly charts add the last session as an extra point inside the
  current week; all 591 company series and the three benchmarks had a
  duplicate last week (weekly change showed 0%, quant windows shifted).
  `price-history.py` now keeps one point per week; existing files cleaned.
- After the close the delayed price equals the close, so the list showed 0%
  for every share; `livePrice` now falls back to the session's change (`rt`).
- `analyses.json` (~0.5 MB gzip) no longer blocks the first render.
- Register columns rebalanced for the narrower main area; phone list fits.
- Menu tab groups are separate labelled tablists; page has an h1. axe: 0.

## 2026-11-29 · Claude Code · Telegram notifications

- `research/notify.py`, step "Telegram bildirimleri" before the health check.
  Secrets `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`; variables
  `TELEGRAM_WATCHLIST` (codes) and optional `TELEGRAM_MARKET=1`. Owner's setup
  steps in `docs/TELEGRAM.md`. Without secrets the step is a no-op.
- Sent event ids are stored in `data/notify-state.json` as hashes salted with
  a value derived from the token, so the public repo does not reveal the
  watchlist; the first run only marks current events and sends a confirmation.
  Errors never print the API URL (it carries the token).
- İş Yatırım target-only moves under 5% with the same rating are not sent (the
  page flipped FROTO 149.43 → 146.36 → 149.43 within a day on 27 Nov).
- Site: "★ İzleme listesini kopyala" copies the watchlist as a comma list.

## 2026-11-29 · Claude Code · UI/UX pass, accessibility, review agents

- Name changed to "Mercek · BIST" (title, manifest, header text, meta
  description and Open Graph tags).
- Filters: six quick chips (`QUICK`) plus a collapsible "Tüm filtreler" with
  groups (`FILTER_GROUPS`); open state in `mercek.filtersOpen`, selected count
  in the summary. Add new screens to a group or they only appear if quick.
- Tabs: one line, horizontally scrollable, sticky. Row tags are small pills.
- Stock file: `.risk.soft` boxes fold to their title (`foldBoxes`), open set in
  `mercek.openBoxes` (default: Quant profili, Aracı kurum görüşleri). Red
  risk warnings stay open. Bold numbers inside boxes are inline again (only
  the first `<b>` of a box is a block title).
- Accessibility (axe-core 4.10, desktop light/dark and phone): 0 violations.
  `<main>` landmark, darker `--muted`/`--neg`, `--violet` token, visually
  hidden `.sr` header text, scrollable tables get `tabindex` and a label via a
  MutationObserver.
- Search folds Turkish letters (`fold`), views have links (`#/faktorler`,
  `#/haftalik`, ...; `VIEW_SLUG`) with back-button support, "/" focuses search.
- Header strip is a clickable market pulse (`renderPulse`): breadth, buybacks,
  insider buys, stop-loss ideas, takas, factor names, data health.
- `publish-site.sh` keeps the published `live.json` when it is newer than the
  local one (a hand publish on 28 Nov had replaced CI's prices with a 23 Nov copy).
- Five read-only review agents added from VoltAgent and wshobson collections
  (see docs/THIRD_PARTY_AGENTS.md).

## 2026-11-28 · Claude Code · quant: liquidity, sector-neutral, costs, ready lists

- `research/daily-prices.py`: 5 years of Yahoo daily close and volume for every
  code (4 threads, ~1 min). Full series go to `/tmp/mercek-daily.json.gz`
  (not committed, rebuilt each run, read by quant.py in the same step); only
  `data/liquidity.json` (ADV20/60 in mn TL, Amihud, zero-volume days) is
  committed. Series off İş Yatırım's close by >3% are dropped.
- `quant.py`: liquidity screen now uses 60-session ADV at each rebalance
  (market value fallback without the cache); new factors `compositeSN`
  (value and quality ranked within sectors of ≥5 names) and `reversal`;
  returns net of 0.2% per side on traded weight, and Q5 turnover. Result
  Dec 2022–Nov 2026: compositeSN Q5 +28.9%/yr net, spread t=2.61; reversal
  spread t=-2.8 (last month's losers keep losing). Eight factors were tested
  on the same data; the page says so.
- Site: Factors view shows net returns and turnover, ready top-10 lists per
  factor (liquid names) with "add to watchlist" and "open in Portföy Lab";
  filters "Sektör içi skor 80+ (likit)" and "Likit"; quant box shows ADV and
  Amihud; two Lab presets use liquid names.

## 2026-11-28 · Claude Code · quant: risk, factor scores, factor backtests

- `research/quant.py` → `data/quant.json` (site copies the backtest to
  `site/dist/quant.json`, fetched by the "Faktörler" view; per-share risk and
  scores go into `data.json` as `q`). Runs in the workflow on non-live runs.
- Risk: 1y/3y annualised volatility, beta and correlation to XU100, downside
  beta, 3y max drawdown, from weekly closes aligned to the XU100 grid.
- Factor scores (percentiles today): momentum 12-1, value (B/P, E/P), quality
  (ROE, cash-flow accruals), low volatility, size, composite of the first four.
- Backtest: quintiles every 4 weeks, equal weight, smallest 30% by market value
  dropped; statements used only after availability dates (annual 1 Apr, 9M
  15 Nov, 6M 1 Sep). Known biases are listed in the docstring and on the page
  (today's share count for past market value, survivorship, no costs). Over
  Dec 2022–Nov 2026 no factor spread is significant (t < 2); composite best.
- Complements Portföy Lab (another session, `pl*` functions): only a preset
  "Birleşik faktör skoru en yüksek 10" was added there.
- Site: "Faktörler" view, "Quant profili" box in the stock file, filters
  "Faktör skoru 80+" and "Düşük beta", compare rows for score, beta, volatility
  and drawdown.

## 2026-11-28 · Claude Code · Portföy Lab

- New view "Portföy Lab" (`site/page.html`, functions prefixed `pl`): in-browser
  portfolio optimisation on weekly returns. Methods: equal weight, minimum
  variance, maximum Sharpe, risk parity (Ledoit-Wolf covariance, projected
  gradient, weight cap). Efficient frontier, correlation grid, history against
  BIST 100, plain-language summary. TL or USD basis.
- `research/lab_data.py`, called from `site.py`, writes `site/dist/lab.json`:
  156 weekly returns per company from `price-history.json`, aligned by calendar
  week (series are weekly but on different weekdays), USD via USDTRY from
  `benchmarks.json`. Risk-free rates from FRED at build time: DGS3MO (USD) and
  IRSTCI01TRM156N (OECD Turkish interbank, monthly); empty if FRED is down, the
  page then asks for a rate. Nothing is committed to `data/`.
- Basket is stored in localStorage (`mercek.basket`); presets read the
  watchlist and the compare list.
- Pushed directly to main (43785b8) like the CI commits; published once by hand
  because the scheduled run had not picked it up yet.

## 2026-11-26 · Claude Code · institutional custody (OCR) and weekly foreign flows

- The owner asked about a Telegram "free depth" bot for takas data. Not used:
  a bot can only be queried from a user account (would need the owner's
  Telegram session in CI), and its data source is unknown and very likely
  redistributed licensed exchange data. Do not wire it in.
- `research/takas.py` → `data/takas.json`: QNB Invest "Kurumsal Takas
  Değişimleri" (Foreks, images only). Tesseract OCR with 7 preprocessing
  settings; a value is kept only if the period total agrees between the summary
  table and the period block, foreign + funds = total (±0.15 mn TL), and the
  minus-sign evidence across all cells (or the daily ARTAN/AZALAN section)
  settles the sign. Only listed codes count as rows (headings shifted rows once).
  Tested against hand-read values for 25 and 26 Nov 2026: 120/160 values
  accepted, 0 wrong. The first image is the prose summary and is not used.
- `research/foreign-flows.py` → `data/foreign-flows.json`: weekly TCMB foreign
  flows from Şeker Yatırım (layout text; its font drops the letter "i") and
  Bizim Menkul (reading-order text). Figures given by both must agree.
- Workflow installs tesseract-ocr; both run in the broker step. Health checks
  added for both files.

## 2026-11-26 · Claude Code · health check, broker scorecard, foreign ratios

- `research/health.py` → `data/health.json`: newest timestamp and record count
  of every data file against a limit (`CHECKS`). In the workflow it runs before
  the commit with `--issue`: opens/updates the GitHub issue "Veri sağlığı
  uyarısı" when a source is late or empty and closes it when all recover
  (workflow has `issues: write`). The site footer shows the same table.
- `research/broker-scorecard.py` → `data/broker-scorecard.json`: every idea
  with entry, target and stop (Paratic + Foreks) is kept for a year and judged
  on Yahoo daily high/low from its publication day: hedef / stop / belirsiz
  (both touched the same day, excluded from the hit rate) / süre (10 or 30
  trading days) / açık. A broker's own closing record (İş Yatırım ledger,
  Şeker list) overrides. Daily repeats of a running list count once.
- `research/foreign-ratios.py` → `data/foreign-ratios.json`: İş Yatırım's
  "Günlük Yabancı Oranları Tablosu" (via Foreks): current ratio of ~250 shares,
  day/week/month/YTD movers and 10-day rising/falling streaks with history.
  One snapshot per day, 120 days.
- `foreks-reports.py` gained `dated_ideas()` (Şeker: date, AL/SAT, target,
  stop, status) and `block_ideas()` (Kuveyt Türk: "(CODE)" then Kapanış /
  Hedef Fiyat / Zarar Durdur). Vakıf's server is unreachable from here.
- Site: "Yabancı payı" box and filter, "Kurum karnesi" and foreign movers in
  the weekly view, idea rows show the judged outcome, footer "Veri durumu".

## 2026-11-25 · Claude Code · Foreks brokerage reports

- The owner allowed using Foreks. Its forecast backend
  (web-forecast.foreks.com) answers 401 without a login, so it is still not
  used; deriving a token from the site's code would bypass access control.
- `research/foreks-reports.py` → `data/foreks-reports.json` reads only public,
  crawl-allowed files: `sitemap-post.xml` (~2 days of "ANALİZ- … (Kurum)"
  items) and `llms-analysis.txt`, then `news-content.foreks.com/<id>` for each
  item and its "Rapor İndir" file (news-files.foreks.com, the broker's site,
  or an S3 link used exactly as given). PDFs go through pdftotext:
  `tracked_ideas()` reads ledgers like İş Yatırım's "Kısa/Orta Vadeli İşlem
  Önerileri" (entry, target, stop, open/closed, result), `table_ideas()` reads
  tables whose header names a stop column (two-row headers split evenly), and
  `note_idea()` single-share notes ("Hedef fiyat: …", "Zarar-kes: …"). Pure
  pivot support/resistance tables are ignored. Share codes in titles come from
  tickers and unique issuer-name prefixes (`name_keys`, `COMMON` stoplist).
- Schedule: the broker step runs after the close, nightly and around noon
  (cron '37 8 * * 1-5', plus one live-price run in the 09 UTC hour as a fallback).
- Site: ideas merge with Paratic's (deduplicated per broker/code/date/entry;
  `via` names the source), closed ledger ideas show the broker's own result,
  the weekly view lists the 7-day report feed with broker and share filters,
  and the stock box links reports naming the share.

## 2026-11-25 · Claude Code · all brokers' targets and trade ideas

- `research/broker-calls.py` → `data/broker-calls.json`, from public news
  pages only (robots.txt allows them): CNBC-e's weekly target gallery
  (g40478; per share every broker's target and recommendation, and brokers'
  old → new target tables) and Paratic articles relaying brokers' technical
  lists (entry/reference, targets, stop, supports). Articles are found in
  Paratic's news sitemap, RSS and the two newest post sitemaps by address;
  `--url` adds one by hand. Broker names come from the heading before each
  table and are normalised in `canon()`.
- Foreks' forecast backend (web-forecast.foreks.com) holds the same data in a
  structured form, but it is a private API: the session's permission check
  refused calling it. Do not use it without the owner's explicit permission.
- Site: weekly view adds "Haftalık trade önerileri (stoplu)", support/resistance
  lists, all brokers' targets per share and target revisions; the stock box
  lists every broker's target and the short-term ideas. "Durum" compares the
  current price with the levels only (no intraday check).

## 2026-11-25 · Claude Code · weekly report and brokerage research

- `research/broker-reports.py` → `data/broker-reports.json`: İş Yatırım's
  covered list (recommendation, target, date, and the same 1 week / 1 month /
  3 months earlier from the 14-column table, groups in that order), its model
  portfolio, and Yahoo analyst consensus via yfinance (covered codes plus the
  150 largest). `--notes` reads analyst theses for recommendations newer than
  14 days. Revisions between runs go to `changes`. Workflow: after close and nightly.
- Site: "Haftalık · Kurum raporları" view (weekly market, sector medians,
  week's KAP flow, new/changed recommendations, model portfolio, sortable
  target table) and an "Aracı kurum görüşleri" box in the stock file.
  Yahoo mean targets above 3× price are shown as "şüpheli" (likely not
  adjusted for bonus issues) and excluded from sorting.
- Weekly returns come from İş Yatırım's `weekReturn` (row `wk`).

## 2026-11-24 · Claude Code · SPK bulletins, KAP events, screener, PWA

- `research/spk-bulletins.py` reads the 2026 SPK bulletin PDFs (pdftotext),
  the section "SUÇ DUYURUSU, İDARİ PARA CEZASI…", and records per share code:
  action type, number of persons (never names), ban length. Output
  `data/spk-actions.json`; bulletins already read are skipped. Workflow: Saturday
  and nightly runs.
- `research/market-events.py` collects from KAP search: share circuit breakers,
  SPK measure decisions, capital increases (bonus % read from text), dividends
  (gross per share from the form table; 0 → `nakit yok`), financial reports,
  first trading days and IPO results, and fund managers' 3% notices. Output
  `data/market-events.json`, events kept 400 days. `--reparse` re-reads stored
  capital and dividend notices; `--cache DIR` keeps pages.
- `research/price-history.py` now adjusts earlier prices for KAP bonus issues
  when the observed move matches 1/(1+pct/100) within 12% (field `adj`); other
  unexplained jumps still cut the series.
- Site: SPK/circuit-breaker risk box, "Şirket olayları" box, feed cards for
  these events, chips spk/cb/div/bonus/f3/ipo. Chips now combine (AND) and can
  be saved (`mercek.screens` in localStorage). PWA: `site/static/` manifest,
  icons and a network-first `sw.js`.
- Limits: IPO lock-up dates are not in KAP's structured data; most dividend
  notices are zero-cash decisions; only one bonus adjustment matched so far.

## 2026-11-24 · Claude Code · insiders, feed, sectors, compare, daily summary

- `research/insider-trades.py` writes `data/insider-trades.json` from every
  "Pay Alım Satım Bildirimi": company-filed notices (table read from the page)
  and insiders' own MKK notices (filed as "KAMUYU AYDINLATMA PLATFORMU"; the
  details are in a PDF attachment downloaded from KAP's file endpoint and read
  with `pdftotext`, installed in the workflow). Fund managers' notices are left
  out. A parent's trades in another listed company go to that company
  (`targets`). The site removes trades reported twice (insider + company).
- `buybacks.py` now opens every buyback notice once and also reads the
  programme ceiling ("azami ... adet"); the site shows usage only where a
  company's ratios rise over time (cumulative), otherwise it warns that the
  ratio may be daily.
- `research/daily-summary.py` writes `data/daily-summary.json`: breadth, top
  movers, buybacks, fund purchases, insider net buyers/sellers, CHoCH events,
  plus a free-model comment when OPENROUTER_API_KEY is set.
- Site: new views "Akış" (summary, 7-day events, price since fund purchases and
  buyback starts), "Sektörler" (medians per sector) and "Karşılaştır" (up to 3
  issuers, metrics table and rebased price chart; stored in the visitor's
  browser). New filter "Patron net alımı (30 gün)".

## 2026-11-24 · Claude Code · fund holdings and buyback candidates

- `research/fund-holdings.py` reads Fonoloji's public "SPK tasfiye" page into
  `data/fund-holdings.json`: for the ~40 largest positions, the liquidating
  funds' estimated lots, share of capital and size against the free float
  (from the funds' Aug-Oct 2026 reports). Fonoloji's /api/ is disallowed in
  its robots.txt and is not used; smaller positions are not on the page.
- The site marks "Olası fon geri alımı adayı" when a company has no purchase
  notice yet and either the funds held >= 2% of capital or >= 20% of the free
  float, or it is on the prosecutor's press lists without a Fonoloji figure.
- `insiders.py` now keeps only notices with a fund link, treats tender-offer
  notices as statements, and records `targets` when a parent buys another
  listed company's shares (IZMDC -> IZENR, TRALT -> TRENJ). Web research on
  2026-11-24 found no fund purchase beyond those on KAP; Endeks24's roundup of
  the eight 12 November purchases matches ours.

## 2026-11-23 · Claude Code · off-exchange purchases from liquidating funds

- `research/insiders.py` writes `data/fund-transfers.json`: notices where the
  company or a controlling shareholder bought shares outside the exchange from
  funds SPK put into liquidation (Sept 2026), plus company statements about
  those funds. It opens every "Pay Alım Satım Bildirimi" and buyback notice and
  the general material-event notices whose summary mentions funds, and keeps
  those whose text mentions an off-exchange trade or a liquidation.
  `kind` is `purchase` or `statement`; price, amount and share of capital are
  read from the text and stay null when absent; a missing amount is filled
  with price x shares from the same notice and flagged `amountCalc`. `checked`
  lists notices already opened. All general material-event notices are
  opened (not only those whose summary names a fund), and TMSF sales count. The KAP site menu contains "Tasfiye Olmuş Fonlar", so text
  before "Gönderim Tarihi" is ignored. Since 2026-09-09: 20 purchases by 17 companies, 79 statements.
- Runs daily with `--days 7` in the workflow (not in the 15-minute job).
- GitHub's scheduled runs start 45-60 minutes late in this repository and the
  15-minute schedule did not fire at all in its first hour; the owner plans to
  move delayed prices to a Cloudflare Worker later.

## 2026-11-23 · Claude Code · buybacks, benchmarks, watchlist

- `research/buybacks.py` keeps share buyback disclosures in
  `data/buybacks.json`. With the owner's permission it uses KAP's disclosure
  search (the endpoint behind KAP's own "Bildirim Sorgu" page; subject OID
  4028328d6233239a01629b43e4694fae), 7 days back in the 15-minute job and 35
  days otherwise; history starts 2026-10-23. For the three newest notices per
  company it opens the public notice page and reads the cumulative share of
  capital bought back from the text (95 of 117 companies; the rest have no
  figure in the text and stay null). Companies missing from
  `kap-universe.json` (e.g. new listings such as AYES) are skipped.
- `research/price-history.py` also writes `data/benchmarks.json` (BIST 100,
  USD/TRY, gold in USD, weekly). The site shows one-year returns in TL, dollars
  and against BIST 100, a 3m/1y/3y/5y comparison table, and chart views in
  dollars or relative to BIST 100.
- The watchlist and price alarms live in the visitor's browser (localStorage);
  alarms fire only while the page is open, checked on each delayed-price load.

## 2026-11-23 · Claude Code · delayed prices and Smart Money

- TradingView's official embed widgets refuse BIST symbols ("only available on
  TradingView"), and pulling its data into the site would breach its terms, so
  delayed prices come from Yahoo Finance (about 15 minutes behind, the same
  delay TradingView's free data has).
- `research/live.py` writes `data/live.json` (not committed): every price must
  be in TL and within ±11% of the last official close. The workflow fetches it
  every 15 minutes during the session and publishes the site without a commit.
  Market cap and multiples stay at the official close.
- `research/smc.py` reads one year of daily bars and writes `data/smc/<code>.json`
  (not committed; carried over from the published site between daily runs) and
  `data/smc-summary.json`. Definitions follow LuxAlgo's open "Smart Money
  Concepts": swing points (10 bars each side), BOS/CHoCH on closes, order
  blocks, fair value gaps (>= 0.3 x ATR14), equal highs/lows, premium/discount.
  Same safeguards as the price history (last close must match within 3%; daily
  moves beyond ±25% cut the series). Runs after each close.
- In November 2026, 551 of 601 issuers read as bearish structure; 583 had a
  negative 60-day return, so this reflects the market, not a bug.

## 2026-11-23 · Claude Code · price history

- `research/price-history.py` collects five years of weekly closes from Yahoo
  Finance into `data/price-history.json` (589 issuers); the site shows them as
  a chart in each company file, loaded per issuer from `prices/<code>.json`.
- Safeguards: bars after the market snapshot date are dropped; the last close
  must match `market-latest.json` within 3% (it matches exactly for all kept
  series); a weekly move beyond x2.5 or x0.4 is treated as an unadjusted split
  and the series starts after it (17 issuers, `cut` holds the date). Nothing is
  rescaled. Rejected issuers and reasons are in `price-history-gaps.json`
  (DUNYH and FLAP: Yahoo's price disagrees with İş Yatırım).
- The workflow refreshes it on Saturdays. The daily price step was confirmed
  working on GitHub (main has daily "Update prices" commits).

## 2026-11-11 · Claude Code · daily prices

- `research/prices.py` refreshes prices and multiples for all issuers in one
  request into `data/market-latest.json`; the public site and the scorecard
  prefer it. The dated `market-2026-11-09.json` is unchanged for Mercek.
- The workflow now also runs on weekdays at 16:40 UTC (after the Istanbul
  close) for prices, scorecard and site; analyses run only in the 02:23 job.
- Not verified: whether GitHub's runners can reach the İş Yatırım page. If
  they cannot, the step fails softly and the previous prices stay.
- The `surucu` MCP (borsa-mcp) is connected in Claude sessions and is useful
  for spot checks; bulk pulls through it cost assistant usage.

## 2026-11-11 · Claude Code · 2026/9 basis and risk flags

- The scorecard now uses 2026/9 against 2025/9 (537 issuers); 54 issuers
  without both columns fall back to 2025 against 2024. Nine-month flows are
  multiplied by 12/9 where they meet a balance or market value. Piotroski
  compares the two nine-month periods directly.
- `research/history.py` also collects 2025/9. Existing values were unchanged.
- `data/risk-flags.json` lists shares named in the 2026 fund investigation,
  from press reports only, in three levels: `spk` (SPK decision reported),
  `savcilik` (in both press lists of the prosecutor's request) and `tek` (one
  list only or conflicting codes). The site's "Yüksek risk" filter covers the
  first two levels plus Yakın İzleme Pazarı. Update the file by hand from
  dated sources; never add a share without a source.
- The site's list columns show 2026/9 revenue and net income.

## 2026-11-11 · Claude Code · fundamental scorecard

- `research/scorecard.py` writes `data/scorecard.json`; the public site shows
  it in a "Temel analiz skor kartı" tab, with an F-Skor column and two filters.
- Templates: industrial 453, holding/GYO 113, financial 17, bank 10. Piotroski,
  Altman Z'', Greenblatt and net debt/EBITDA are computed for industrials only.
- Adaptations to the published methods: ratios use same-year year-end balances
  (statements are as published per year under TMS 29); Altman's retained
  earnings is prior-year earnings + period earnings + restricted reserves;
  the equity-issue signal reads the cash-flow line for paid capital increases;
  Beneish is not computed because its sales growth index is not comparable.
- `research/history.py` now also collects receivables, inventories, PP&E,
  reserves, prior-year and period earnings, marketing and admin expenses and
  capital increases. Existing values were unchanged by the reprocess.
- Verification: ASELS's F-Score inputs and Z'' were recomputed independently
  and matched. Coefficients and thresholds come from secondary sources; the
  research report lists what could not be checked against the original papers.
- Not done: the Mercek Next.js app does not show the scorecard yet.

## 2026-11-10 · Claude Code · public static site

- **Public site:** https://mehmetciftciunipd.github.io/bist-mercek/ is served by
  GitHub Pages from the `gh-pages` branch. It is a separate static page
  (`site/page.html`), not the Mercek Next.js app, and needs no server or key.
- **Rebuild and publish:** `bash research/publish-site.sh` (runs
  `research/site.py`, then force-pushes `site/dist` to `gh-pages`).
- **AI analyses:** `research/ai-analyses.py` pre-generates Turkish analyses with
  a free OpenRouter model into `data/ai-analyses.json`; the site shows them as
  stored text. The key is read from `OPENROUTER_API_KEY` and is not in the
  repo. The free tier allows 50 requests a day, so coverage grows by market
  cap, a few dozen companies per run. Replies that are short or cut off are
  rejected. Free models misread wide tables; keep the per-period prompt layout.
- **Not done:** `claude/history-ai-analysis` is still not merged into `main`.

## 2026-11-10 · Claude Code · branch `claude/history-ai-analysis`

Not merged to `main` and not published to Sites.

### What changed

- **KAP coverage.** `data/kap-summary-2026-09.json` went from 186 to 555 issuers;
  the earlier run had stopped on download errors. The 186 existing records are
  unchanged. 572 codes now have a 2026/9 record. 35 issuers have no 2026/09
  column on KAP (`data/kap-summary-gaps.json`).
- **History.** New `research/history.py` writes `data/history.json`: 593 of 607
  issuers, year-end 2020-2025 plus 2026/6 and 2026/9, million TL, from
  İş Yatırım company cards. 550 issuers have five or more year-ends. The 14
  misses are in `data/history-gaps.json`. Values are as published in each
  period's own report, not restated under TMS 29. Interim income and cash-flow
  figures are cumulative.
- **Warnings.** 12 issuers (AGYO, AVGYO, EKGYO, HLGYO, KRDMD, KZBGY, OZGYO,
  PSGYO, QUICK, RYGYO, SNGYO, TRGYO) differ from KAP by more than 0.5% in
  2026/9 and carry a `warnings` array. Which source is right is unresolved.
- **UI.** New "Geçmiş" tab in the company drawer (`app/History.tsx`,
  `lib/history-fields.ts`, `lib/history.ts`, `/api/history`). `app/page.tsx`
  has three small edits only.
- **AI analysis.** "Yapay zekâ analizi" button (`app/Analysis.tsx`,
  `lib/analysis.ts`, `/api/analysis`). Default provider is OpenRouter with
  model `openrouter/free`; Kimi is not free there. Any OpenAI-compatible
  provider works through `AI_BASE_URL` and `AI_MODEL`.

### Verified

- `npx tsc --noEmit` and `npm run build` pass. `python research/validate.py` passes.
- Geçmiş tab checked in a browser with real data.
- `/api/analysis` checked end to end against a local fake provider only.

### Not done or not verified

- No real AI provider was called; no key was available.
- How to define the `AI_API_KEY` secret on Sites is unknown. Until it is set,
  the button shows "Yapay zekâ anahtarı tanımlı değil".
- `npm run lint` fails with 42 problems, all in files that predate this branch.
- `/api/records` returns 500 in local dev; this predates the branch and was
  not investigated.
- `data/kap-summary-2026-09.json` grew from 316 KB to 948 KB and is in the
  client bundle through `lib/research-snapshot.ts`.

### To publish

1. Merge `claude/history-ai-analysis` into `main` after the checks above.
2. Set `AI_API_KEY` as a server secret on Sites.
3. Publish, then open a company, the Geçmiş tab and the analysis button.

## 2026-11-30 — AGENTS.md rewritten for the active architecture (master prompt §16)

- `AGENTS.md` now leads with the public static site (what to edit, build, tests, `release.sh` /
  `rollback.sh`, publish safeguards, generated files). The private Next.js app is kept as section 2
  with the same rules as before (do not move or delete; keys only from the server environment).
- Removed: the stale "Next milestone" list, now in `docs/IMPLEMENTATION_STATUS.md`; the claim that
  publishing needs approval (the owner allowed reversible releases on 2026-11-30); the `kap-summary`
  / `history.py` how-to, which is now in `docs/DATA_SOURCES.md`.
- The previous text is in git history (`git show HEAD~1:AGENTS.md`).

## 2026-12-04: dividends in the daily backtests
- `screens.py`, `signal-lab.py` and `quant.py` load the daily cache through
  `dividends.adjust_all(price_checks.on_market_days(...))`, then `price_checks.trim`. Prices (c, o, h, l)
  are total-return; `craw` is the traded close. Use `craw` for anything priced in money at a date
  (traded value, liquidity, capacity, market cap); use `c` for returns and technical levels.
- BIST 100 stays a price index; pages state that comparisons with it are optimistic.

## 2026-12-22: colour (owner's requests, same day)
- "yükselme düşme yeşil veya kırmızıyla … çok fazla gri ton oluyor", then "çok canlı olmuş … karanlık moda uygun olsun".
  Result on both sites, Kripto, Eğitim and the Markov page: dark #0e131b / #151c27 / #1b2431 / #232e3e, ink #dfe5ee, rise #5ab58a, fall
  #de8086, accent #82a9dd, every text pair at least 4.9:1. Do not go back to saturated greens and reds (#3ddc84, #ff6b74).
- Green and red mean the direction over the period drawn, always with a sign or arrow. Market map tiles use their own fills
  (`--tm-u`, `--tm-d`; strength is the square root of the clipped change). The technical chart takes the page's colours (`proColors`).
- Older palettes further down (#0f1620, up #3fb68b) are history.

## 2026-12-22: statements as filed and in one purchasing power
- Read statements through `statement_basis.load()`, never `history.json` directly: İş Yatırım's year-end columns
  are inflated (METHODOLOGY §1). `values` are as filed; multiply by `k` before comparing two periods; `k` null
  means not comparable. Backtests use `statement_basis.as_known()`.
- `data/kap-statements.json` is written only by `kap-statements.py` (append-only). It was seeded by running that
  script in a session because the first pass is about 2,300 notices; the workflow adds up to 80 a run.
- `history.json` keeps İş Yatırım's columns unchanged (the private app reads it).
- AI texts written before this carry no `basis`; the page says so, and `ai-analyses.py` rewrites them after
  companies with a new period.
- FRED drops requests whose User-Agent looks like a browser; send Python's own.

## 2026-12-23: Kripto and Eğitim got the UI 2.0 parts that fit them
- Shared pieces for the small pages: `palette.box.js` + `palette.css` (dialog; needs `palette.js`), `provenance.js`. A new page
  mounts the palette with its own item list; do not copy the dialog code again.
- A figure that changes while the pointer moves needs a fixed width when a button follows it: the button moved between press
  and release and the click was lost (`.chip [data-chg]`).
- No snapshot on Kripto: "Teknik özet" already is one.

## 2026-12-23: an exchange's candle columns are never taken on trust
- KuCoin sends open, close, high, low; Gate sends quote volume, close, high, low, open. Both were misread for five days and the
  unit test repeated the mistake, because its rows were invented. Test a new source with a real row, and pass its bars through
  `crypto.check_bars`. `crypto.verify` compares every exchange's open, high, low and
  close with daily candles built from CoinGecko's 4-hour ones each night. The 7- and 30-day changes do not show a one-day shift
  (median difference 1.9% read rightly, 2.0% shifted), contrary to what this note first said.

## 2026-12-24: share counts and prices must be on the same split scale
- A dated share count (İş Yatırım SERMAYE) times a split-adjusted close is not a market value: `Shares.value` now applies the
  ratios after the day. Before, companies that later gave a bonus issue looked cheap and small in the past: look-ahead in every
  value and size test (value t 1.84 -> 1.16, composite 2.48 -> 2.10, magic formula +0.43% -> -0.03% a month). The old unit test
  had encoded the mistake. When changing this, compare with HG_KAPANIS x SERMAYE from `isyatirim.fetch`.
- Yahoo's split record can be wrong while its closes are right (TNZTP 763,587:1 for 1.707): `daily-prices.checked_splits`.
- Later that day: `price-scale.py` measures traded close / Yahoo close per day (`data/price-scale.json`), because Yahoo also
  divides by rights issues it does not record. `Shares` uses it before `splits.json`, and quant takes market value from the
  daily close. Days more than 5% off: 2.7% -> 0.05% (what is left is İş Yatırım recording a bonus a session early). Value t is
  1.09, composite 2.07, magic formula +0.01%. The multiplier belongs to Yahoo's daily closes only: pass `scale=None` otherwise.
- CNBC-e's target list was removed at the owner's request (HTTP 403 since 17 December, last list 10 November).

## 2026-12-28: critic's round over the existing pages (Vercel Web Interface Guidelines as the checklist)
- The figure beside a code is the period of its card: `codeBtnsAll(list, of)`; the weekly report passes the week's change.
  The movers and breadth on Akış come from the listed rows (`r.rt`), not from the summary's facts (those count share classes).
- `hi52`/`lo52` are weekly closes plus the latest official close (`site.year_range`): 90 companies stood below their own range.
- TradingView's widget switches to weekly candles when `range` is longer than 12M, whatever `interval` says.
- Numbers go through `nf` (minus is U+2212, so never put its output in a number input), `sPct`/`pct` (fixed decimals), `PX` (prices).
- ABD: use `put(el, …)`, never `replaceChildren` with a part that may be null (the browser prints "null").
- One theme choice for all pages: localStorage `mercek.theme`.

## 2026-12-28: list rows are lazy and the address holds the view
- Never read the company list from the DOM: `REG_LIST` is the shown order, `rowOf(code)` builds the row if needed.
- The reader's tab choice goes through `pickTab(k)`; a new list setting belongs in `syncUrl` and `readUrl`. Nothing personal
  goes into the address. A filter id in a link that no longer exists is reported with a toast.
- The service worker keys page visits without the query, so each filter combination is not a new cached copy.
- `overflow-anchor: none` on the spacer row is needed: the browser otherwise holds on to it and the list runs to its end.

## 2026-12-30: days ahead come only from what KAP states
- Report deadlines are KAP's filing windows (`report-dates.json`), dividend and rights days are the notice form's own date fields. Never derive a coming date from last year's; last year's day is
  shown as last year's. With three dates in a dividend row the ex-date is firm only when the general assembly has decided.
- The newest notice of a dividend stands. "New since your last visit" compares notice identities, not times: a notice is collected hours after it is published.
- `calendar.js` is the same file in both repositories.
