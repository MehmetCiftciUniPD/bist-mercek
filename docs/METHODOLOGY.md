# Methodology

How the numbers on Mercek BIST (and, where noted, ABD Mercek) are made. Each section names
the script that implements it; the script's docstring is the detailed reference. Data files
and sources are listed in `DATA_SOURCES.md` and `DATA_SCHEMA.md` (generated).

Ground rules everywhere: a missing input stays `null` and produces no ratio, score or
signal; nothing is estimated silently; results that use estimates say how many.

## 1. Financial statements

- **Source order.** KAP outranks İş Yatırım wherever both exist (`kap-summary.py`, `history.py`).
- **Publication time.** `statement-registry.py` records the first KAP "Finansal Rapor" notice
  of every company and period (since September 2021). A statement is usable from the **day
  after** its first publication (`point_in_time.py`), whatever the hour, because a signal
  computed from closing prices cannot trade on news released during or after that close.
  Before the registry starts, a calendar estimate is used and counted.
- **New periods and restatements.** `statement-update.py` appends newly published periods and
  never overwrites a stored value: a TMS 29 restatement or comparative is kept as a separate
  version (`statement_store.py`).
- **Inflation (TMS 29): figures as filed, then one purchasing power** (`statement_basis.py`, 2026-12-22).
  - İş Yatırım's table is not as filed. For every Seri XI No:29 issuer, whether it restates or not, the 2025/12
    column is the filed figure × CPI(2026/9) / CPI(2025/12) = 1.2432 and the 2024/12 column × 1.3089. The
    income and cash-flow lines of 2025/9 are the comparatives of the 2026/9 report (× 1.2973 for restating
    companies) next to a balance sheet as filed. 2023/12 and 2022/12 are the comparatives of the following
    year's report. Checked on 498 companies' own KAP notices: total assets and equity match in all of them,
    29 lines each, after dividing by the factor.
  - **A period KAP has and the table does not** (2027-01-01) is used from the notice at once (`ahead_of_table`; the table follows two to
    seven days later). It waits when the notice contradicts itself (another parent's profit in the balance sheet, assets 20 times the last
    report's or a twentieth) or when only the separate report of a consolidating company is out. A line left empty in the notice
    counts as zero only where the report before it has zero (capital increase 833 of 833 stored periods). P/E and P/B then come from
    these figures, because the source's rest on the report before.
    Banks, participation banks and insurers file other templates: read since 2027-01-01 only for such a period (or for the year-ago months an
    interim report needs), in the scope of the stored table and from the last notice, because a correction comes the same evening
    (ANSGR 2026/9). Against the table: all 17 listed lenders' lines, twelve-month profit, P/E and P/B of 2026/9 are equal.
  - `kap-statements.py` reads the full statements from KAP's notices (append-only, `kap-statements.json`); a
    filed figure from there always wins. Without one, the table's known factor is divided out.
  - `mode` per company: `tms29` (restates), `nominal` (does not: 34 industrial issuers such as THYAO and EREGL, and all banks
    and insurers) or `unknown`. It is read from the comparatives in the company's own year-end notices: three of seven lines moved by exactly the CPI prove a
    restatement, three unmoved and none moved the opposite (`own_comparatives`); then total assets in the 2025/12 notice (or the
    2026/9 one for a new listing), never assumed. Issuers with another financial
    year: the notice prints the end date above its balance sheet (`end`, `stated_shifts`: clubs May, KAYSE April, MERKO and BALSU June,
    BORSK, MARTI and MRGYO March), and every conversion uses those real months; where no date was read, the factor in their own reports
    names the month (`fiscal_shift`). A company that moved its year-end (BALSU, December to June) has 18 months between two labels: the
    newer report's comparative stands for the year before (`changed_year`, `yearMoved`), older years are not compared, and a back-test
    keeps the filing of the time. For issuers without a readable notice the mode is `unknown` and there is no year-on-year growth. A new listing without a year-end notice is
    judged by two interim reports of one year (`interim_pair`): the last year-end beside them grows by the CPI or stands still.
    Where it does not restate, the table's own rescaling is judged too (`nominal_years`: the report's comparative for the last
    year, retained earnings for the one before); where it restates, the years before the last one get no k.
  - `k` per period carries a figure to the newest period's money (CPI: TCMB EVDS, `tr-macro.json`). Growth
    columns, the six-year charts, trailing profit and the AI texts use value × k; for nominal
    companies k = 1 and growth includes inflation, which the page says. Restating companies' statements
    before the first restated report (2021/12 and earlier) have no comparable purchasing power and get no k.
  - Backtests (`as_known`) use the figures of the original reports. Where a year-end exists only as
    a later report's comparative (2022/12 of restating companies whose notice is not read yet), the period is left out, and
    2021/12 balance sheets restated to 2023 money are not used.
- **Share classes and unconsolidated tables.** İş Yatırım's KRDMD table is class D's part (0.684) of the
  company; its tables of ten REITs come from the unconsolidated notice. The KAP statement replaces
  the whole table for them, never line by line. An issuer's market value is the sum of its listed classes, and is
  left empty when a class has no quote.
- **P/E and P/B.** İş Yatırım's, except where its table is not the company's (above), where it inflated last year's
  profit of a company that does not restate (THYAO 3.2 instead of 4.0) or where it leaves a small trailing
  profit blank: then market value / trailing profit from the statements here, marked "hesap". For restating
  companies the two agree within 0.5% (179 companies). An empty P/E with a trailing loss says "zarar".
  The table's P/E also gives way where it differs from ours by more than 3% (ULUSE: it counts the first of two notices of one day). An empty P/B says "eksi" when the
  parent's equity is below zero, and is computed here when the table leaves it out (ANELE 105).
- **Growth of the last financial year.** Where the company's newest year-end report gives last year's revenue or profit more than 1% away from what it first filed (in one
  purchasing power), growth is against the report's own figure (`statement_basis.rebased`, `h.b`): both years then follow one definition. The columns stay as first filed.
- **Year-ends.** `fiscal_shift` is asked of every company that restates, not only of those that file late: MAVI's year ends in January (its own factor 1.3065 is January to
  January), which the December CPI missed by 0.2–2% a year; its trailing profit was 3.7% too high.
- **Validation.** `validate-sources.py` compares KAP and İş Yatırım line by line and gives each
  company a data-confidence score of 0–100: completeness 25, freshness 25, agreement between
  sources 30, accounting checks 20. A score is capped at 60 when KAP contradicts the stored figure.
  The page no longer shows that score (543 of 593 stood at 100): since 2026-12-30 it says how many of eight checks pass
  and names the others (`data_checks.py`): the four above, plus known inflation basis, short-term investments read,
  prices whole, and a trade on each of the last 60 sessions. A check that could not be made does not pass.
- **Scorecard basis.** `scorecard.py` uses the newest annual or trailing basis per company and
  never a basis more than 12 months older than the newest period. Since 2026-12-27 income and cash flow beside a nine-month balance sheet are the
  last twelve months (`scorecard.twelve_months`: year-end + this interim - last year's, in today's money), as in the P/E; nine months times 12/9
  only without a comparable interim of last year (`stretched`, said on the page). Piotroski still compares nine months with nine months.

Net debt is borrowings less cash and short-term financial investments (`statement_basis.liquid`, scorecard@14, 2026-12-29): İş Yatırım's
line 1AB holds deposits over three months, bonds and funds (THYAO 229 billion TL beside 85 of cash; net debt / EBITDA 6.07 to 4.57). The same sum leaves
enterprise value (Greenblatt, screens), invested capital (ROIC, `tangible_capital`), the DCF and the "Net nakitte" filter. Long-term financial investments
stay out. Where the line is not known (another
financial year; or the table covers another scope than the KAP report, so its figure is not taken: seven real-estate trusts such as RYGYO), cash alone is used and the card says so (`investUnknown`).

ROIC (`scorecard.return_on_capital`, industrial template only): EBIT of the last twelve months × (1 − tax) ÷
(equity + net debt as above). Tax is the same period's (pretax − net income) / pretax, zero for a negative rate; after a loss or
with a rate above 100% it is the statutory 25%, and the page says so. Net income here is the group's, before the outside owners' part, which is not tax.

Return on equity (score card, statements tab, valuation form, factor model) is the parent's net income over the parent's equity
(`statement_basis.owners_equity`), as P/B already was. For banks and insurers the parent's equity is total equity less
İş Yatırım's minority line (`history.py`; equal to Yahoo's figure in 23 of 23 periods of six banks). A table without that line has no ratio
where more than 10% of the profit goes to outside owners. Enterprise value (Greenblatt, screens) and the DCF count the outside owners of
subsidiaries at book value (`outside_owners`): EBIT, cash flow and debt are the whole group's. EV/EBITDA (industrial template only;
`statement_basis.ev_ebitda`, scorecard@15, 2027-01-02) is (market value of every class + outside owners at book value + net debt) / EBITDA of the last twelve months, under the same
`usable_ev` floor. Until then it was İş Yatırım's: the same sum without the outside owners at 292 of 303 companies, wrong at others (0.0 for SAMAT, a multiple for companies
with a negative EBITDA) and empty above about 40, which pulled the sector medians down. Depreciation is cumulative
within a year; where a later report shows less than an earlier one and the difference is more than a tenth of EBITDA (`depreciation_known`, the tenth is an assumption; CANTE,
ODAS, SAMAT, BRKO and others) EBITDA is unknown and neither ratio is given.
Operating profit in every ratio (EBITDA, ROIC, Altman, Greenblatt, the screens) is gross profit less marketing, administration and R&D
(`statement_basis.core_operating`) since 2026-12-27; the official line "esas faaliyet kârı" also counts exchange differences and the interest in
trade credit ("other operating income and expense"). Retailers that pay suppliers late look better on it (EBEBK 3.7 against 1.1 billion). The source's EV/EBITDA rests on the former: median distance 2% against 16%. The statements
tab shows both lines.
P/B is the source's; it rounds to one decimal, so the exact ratio stands where it rounds to the same (two decimals below 1).
Factor scores (quant@14): banks and insurers (UFRS layout) report without inflation accounting by decision of their regulators, so from the 2023 year-end their return on equity and earnings yield are ranked among themselves (`quant.apart`); book value over price stays in one list.
Revenue is the commercial line plus the finance arm's line (`statement_basis.total_revenue`), as gross profit and costs cover both; a period whose finance line is unknown has no revenue. KAP's one-page summary shows the commercial line only.
Return on assets, accruals, Piotroski and Beneish use the group's net income (`group_income`), as assets and cash flow are the group's.
EBIT / EV and the Greenblatt rank need an enterprise value of at least a quarter of the owners' value (`usable_ev`, an assumption); below that
the company is mostly net cash and the ratio jumps with every price move. Greenblatt's return on capital (`tangible_capital`, one definition
for the score card and the screen since 2026-12-27) needs capital of at least 1% of total assets (an assumption): ESCOM showed 43,499% on
2.9 of 4,674 million TL and was first of 448.
Free cash flow is cash from operations plus net capital expenditure (`statement_basis.free_cash`), before lease principal. Until 2026-12-27 the
source's line 4CB was shown, which adds all investing flows (deposits, funds, shares). Of 34 nine-month
notices of 2026 read for it, 26 put interest paid under financing (MGROS a part of it under operations) and 8 print no such line; none has it under operations alone. Lease
principal is financing too. This cash belongs to lenders and owners together; the yield (`cash_yield`, scorecard@17) divides the last twelve months (year-end + this
year's interim - last year's, each in today's money) by market value plus the outside owners' book value plus net debt, under the
`usable_ev` floor. Until 2027-01-02 net debt was left out and indebted companies looked cheap (TKNSA 186%, now 45%). Without a comparable
interim of last year the newest full year is used, or the interim stretched to a year (`stretched`); the page names the period. Where disposals exceed purchases there is no yield (`assetSales`): only the net is published.
A KAP notice whose stated currency unit contradicts its figures is corrected against İş Yatırım's total assets (`correct_units`, five notices).

**Year-ends filed again.** When a company files a year-end a second time (all stored year-ends, 2021 on), today's ratios use the last correction of the same scope
(consolidated or standalone); the page names the notice. Back-tests use the first filing until the day after the correction was published. A company
whose newest report exists in the standalone scope alone is compared with its standalone year. Checked on 2026-12-30 for 2024: the next report's comparative column
shows the later notice's figures, not the first's (CASA, DUNYH, MMCAS, MRSHL, TUKAS, YESIL); MRGYO and RYSAS restated them once more. For 2021-2023
(22 corrections) the next report never supports the first notice alone, and supports nearly every line of the later one for ADGYO, TEHOL, TRCAS, DARDL and YESIL.

## 2. Point in time

- **Shares outstanding, daily counts.** For 626 shares İş Yatırım's daily paid-in capital (`steps`) gives the count in
  force on the day; `point_in_time.Shares` puts it on the scale of the split-adjusted close. The scale is measured
  (`price-scale.py`: İş Yatırım's traded close / Yahoo's close, as change points), because Yahoo also divides by rights issues
  it does not record; shares whose count and splits never changed in five years, and splits after the last measured day,
  use the recorded ratios. `quant.py` takes market value from the daily close, and from the weekly one only without it
  (`quant.weekly_ratios`). Checked on 457 shares: days with market value more than 5% off the traded close x count were
  39% without ratios (17-23 December 2026), 2.7% with the recorded ones, 0.05% measured. Independent check: 8,141 market
  values stored from 7 to 23 December agree within 5% except DUNYH, whose Yahoo price is frozen.
- **Rights issues Yahoo applies late or in part.** A daily move above the price limit is compared with İş Yatırım. When the traded close / Yahoo's close
  changes across it although the share count does not, Yahoo changed its scale there: weekly closes before it are multiplied by
  (1 + Yahoo's move) / (1 + official move), kept only when the official adjusted closes agree within 3 points; the daily bars of the chart and of the
  Smart Money reading use the official adjusted return. The factor test and screens start such a share's daily series after that day.
- **Traded price of a past week (portfolio lab).** `price_checks.traded_scale` gives the weekly closes the same measured
  factor, on the scale of the day the file was fetched and with the bridges undone. Against İş Yatırım's closes on 89,646
  weeks of 457 shares, 4.4% were more than 3% off with the recorded splits (127 shares), 0.08% with the measured factor.
- **Shares outstanding, statement counts (without a daily series).** `share-history.py` reads paid-in capital (1 TL nominal per share) per
  period; `point_in_time.Shares` scales it by Yahoo split and bonus-issue ratios after the
  period end and checks it against today's share count (within 2%). Market value at a past
  date = that date's close × that date's shares. Bonus timing: when two consecutive statements have
  the same paid-in capital and a split is dated between them, one is on the wrong side of the split:
  the earlier one already holds the bonus (registered before the ex-date: LINK 2025/12, 41:1 on
  2026-03-16) or the later one does not yet (AZTEK 2025/12, 10:1 on 2025-12-01). The next statement,
  or today's count after the last one, decides, and that row is corrected by the ratio (23 companies,
  `shares.corrected`). A stored count still more than twice a later one on the same scale is not used
  and the caller falls back to today's count (counted in `fallbackCurrent`; `shares.inconsistent`, 6
  companies): Yahoo lists a 763,587:1 split for TNZTP that it never applied to the closes, which made
  TNZTP's past market cap 7.6 × 10^5 too high and the largest company in every size ranking. Remaining
  falls of up to 1.6× are left (AYGAZ and PAMEL are real capital decreases; ESEN, NATEN, AGESA and MAGEN
  2021/12 differ from Yahoo's ratio by 1.3–1.6×).
- **Index membership (ABD).** `abd-mercek/research/membership.py` reconstructs the S&P 500 of
  every date. It uses today's members with their addition dates and Wikipedia's dated changes
  table (CC BY-SA, last revision that has it), plus the names removed after that revision.
  Ticker renames are not departures. Backtests use the members of each month end. Departed
  names are included where Yahoo still has prices for a month in which they were members; the
  others are listed, including failed companies. A Yahoo series that starts after the company's
  removal belongs to another security under a reused symbol and is not used.
- **Price series checks** (`price_checks.py`). A daily move beyond the ±10% limit is a
  multi-day move after a trading gap (kept), a likely stale close below ±25% (kept, recorded), or
  a recorded split day, capital event or unexplained jump of ±25% or more (flagged). A change of
  Yahoo's scale that stays inside the limit is found from the traded close (`price-scale.json` `x`) and flagged too.
  Every flagged move is looked up in İş Yatırım's adjusted closes. When the real move was within the limit, the closes
  before it are multiplied by (1 + Yahoo's move) / (1 + the real move); otherwise the share starts at that day. A
  repaired series is used only from the day it agrees with the exchange's adjusted closes (within 5%, four days in a
  row). A Yahoo close that is not the exchange's
  although the scale did not change (`price-scale.json` `z`, `wrong_closes`) is replaced by the exchange's first: on twelve days of 2022-2025 Yahoo
  has an earlier price of the session as the close of up to 409 shares (2023-01-05: BIST 100 -7.4% on both sources, Yahoo's shares
  -3.7%). 1,805 closes of 520 shares; daily returns more than 3 points off the exchange's fell from 1,231 to 30 of 666,000 (five of them the exchange table's own errors), weekly ones more than
  1 point off from 405 to 26 of 91,000. Dividends are taken after the repair; where Yahoo's dividend is not the exchange's share of the close (TUPRS
  2023-09-29 and ULUFA, not divided with a later split) the exchange's share is used. Checked on 2026-12-31 over 624 shares and five
  years: total-return series more than 3% off the exchange's fell from 87 to 10. Before that date every flagged
  share was cut at its last flag, which kept 8-9% of the daily observations out of the screens, factors, indicator
  lab, event study and portfolio lab.
  The site's weekly series are checked too (`price_checks.weekly_break`): a flagged daily move that
  shows in the weekly series as a same-sign move of at least 20% is a break, unless it can be put right the same
  way and then agrees with the exchange (16 more series on 2026-12-31). The one-year return
  (from the close a year before to the newest official close, dividends not included),
  52-week high, return table, strategy builder and comparison chart never use a window across it;
  the stock file marks the week and says why.
- **Universe (BIST).** All shares listed today. Shares delisted earlier are missing
  (survivorship bias), and every lab page says so.

## 3. Execution and costs

`execution.py`, shared by screens, the indicator lab and factor tests:

- A signal from a session's close is filled at the **next** session's close (`ENTRY_LAG = 1`).
- Cost per side: low 0.10%, base 0.20%, high 0.40%. A round trip costs twice that. A monthly
  rebalance costs 2 × side × turnover.
- Capacity: the equal-weight portfolio size at which the least liquid holding would trade 10% of
  its 60-day average daily value at the decision date.
- Price limits and halts (2026-12-03): a close at least 9.5% above the previous close and at the
  day's high is a limit-up close, usually with an unfilled buy queue; a buy there is rejected, and so
  is a buy on a session the share did not trade (never filled at an earlier, stale close). A sell at
  a limit-down close (or on a halt) waits, however long, for the first close off the limit; when the
  data end first, the position is marked at its last close and counted as unsold. It is never dropped:
  an earlier version dropped sells still locked after 10 sessions, which removed the worst losses
  (−44% to −81%; dogrulayici review). Screens and the indicator lab apply both rules to every trade and to their benchmark; the
  factor test applies both rules to the shares that enter or leave a quintile (holdings carried over
  are only trimmed or topped up to equal weight, and those trims are not checked against the limits),
  and each quintile is a long-only portfolio, so no short sale is assumed. Rejected buys and delayed
  sells are reported. On the 2026-12-01 cache 3.0% of share-days closed limit-up and 1.4% limit-down;
  rejected buys were 0.4–8% per screen and 3.9% of new factor holdings. In the factor test (quant@6,
  2026-12-04) a holding that leaves its quintile is sold at the next session's close, or, at a
  lower-limit close or a halt, at the first close off the limit; the difference to that session's
  price is booked in the period that starts at the rebalance (`quant.exit_return`; the proceeds are
  taken as reinvested at the rebalance price; a wait can cross the next rebalance, 10 of 38,789 sells,
  booked one period early). 1.0% of those sells waited, none was unsold; the
  reversal factor's Q1 (last month's losers) fell most, +29.3% → +27.5% a year, and no class changed.
  The factor test's universe benchmark keeps every share. Since quant@7 a share is ranked on
  information up to the rebalance only: one with no fill within 7 days after a rebalance (a long halt,
  a delisting) is valued at the close a sell placed there gets (`quant.executor` `mark`: first close off
  the lower limit, or the last close when the data end), so a holding is never dropped because of a
  later halt. A held share without a fill at the rebalance stays if it is still ranked in, carried at that
  mark; if it leaves, its sell has ratio 1 and counts as delayed. New shares still need a trade at the
  fill session. No such case in the 2026-12-04 cache: results unchanged.
- Dividends (`research/dividends.py`, screens@6, signal-lab@7, quant@5): the daily cache carries Yahoo's cash
  dividend events (gross amount per share on the ex-date, split-adjusted scale). Every price before an
  ex-date (close, open, high, low) is multiplied by 1 − amount / previous close, so a holding return
  includes the dividends paid during it and a ratio of two earlier prices never changes when a later
  dividend is added (no look-ahead). Limit locks are judged on these adjusted prices, so an ex-date drop
  is measured from the dividend-adjusted base price, as Borsa İstanbul sets the limits. Traded value,
  liquidity cuts, capacity and the market cap behind valuation screens use the raw close (`craw`).
  An event is skipped and counted when its amount is half the previous close or more, or when a dividend
  of 5% or more would turn the ex-date into a gain above 11% (a limit-up close can reach +10.01%) (mis-scaled amount or stale close); on the
  2026-12-04 cache 1,106 of 1,108 events in 308 shares were applied. Checked against the 48 KAP dividend
  notices since 2026-07-27: 30 agree within 2% once later splits are applied to the KAP amount, 4 are
  instalments (Yahoo lists each payment) and 14 have no Yahoo event (ex-date still ahead, or missing at
  Yahoo: that return is understated, with no look-ahead). Eight ex-dates turn into exact upper-limit
  closes on the adjusted base (e.g. DOAS 2022-11-14), which confirms the date alignment. Dividends are gross:
  withholding tax is not deducted. BIST 100 (Yahoo `XU100.IS`) is a price index, and Borsa
  İstanbul's return index (XU100_CFNNTLTL) has no free history (Yahoo has only today's quote, İş
  Yatırım's chart service does not carry it, doviz.com's history needs a hidden access token, not used).
  The benchmark is therefore an estimate (`dividends.index_yield`, screens and factor test): on each
  ex-date XU100 is multiplied by 1 + the dividend yield of the 100 largest shares, weighted by market
  cap (ranked on the first session of each month with point-in-time share counts, drifting with the
  traded close until the session before). XU100 itself uses free-float weights and quarterly members,
  so this matches the level of the index's dividend yield, not its exact timing; full market cap gives
  low-float shares without dividends more weight (QNBTR, about 9% in March 2026), so recent years are
  if anything understated. The candidates are today's listed shares. The factor test applies the
  dividends up to each weekly close (the bar is dated on its last session). Estimate by year:
  2022 4.1%, 2023 3.0%, 2024 2.7%, 2025 2.4%; check: over the year to 2026-12-03 the estimate is
  +1.73%, while Borsa İstanbul's return index rose 1.6 points more than XU100 (+0.26% vs −1.35%,
  doviz.com's public page; its weekly change equals XU100's, +1.35%). Betas use the price index, like
  the weekly share prices. The comparison against the equal-weight universe needs no estimate. The weekly
  closes (price-history.json) used for factor signals and the browser tools are not dividend-adjusted.
  Technical levels in screens and the indicator lab (52-week high, moving averages, Donchian, RSI) are
  computed on the adjusted prices, so after a dividend a share can be within 5% of its adjusted 52-week
  high while further below the traded high.
- The browser strategy builder (`site/static/strategy.js`) uses weekly closes with the same
  rule: a signal at a week's close fills at the next week's close.

Weekly series start at the last flagged jump that is not bridged (`price_checks.trim`): a week in which only Yahoo's scale was wrong, and
which was corrected with İş Yatırım's official return, does not cut a share's history; any other flagged move does. Daily series are not
bridged and start at the last flag. The 52-week high and low are daily closes up to
the newest official one (`site.daily_range`, 2027-01-02); weekly closes of the last 365 days where a share has no daily bars of that session. Both are left out across a break.

## 4. Statistical inference

`stats.py`:

- **Newey-West t** (Bartlett kernel) for means of overlapping or autocorrelated returns. The lag
  covers the overlap, for example a 21-day holding period sampled monthly.
- **Benjamini–Hochberg q-values** across every test in a family, counted after duplicates are
  removed. A result is called significant at q ≤ 0.05.
- **Chronological holdout.** Results are shown before 2025 and from 2025. A rule chosen by
  looking at the first part is tested only by the second.
- **Raw and clipped.** Extreme returns are clipped against a null baseline, so clipping cannot
  create an effect. Raw, net-of-cost and clipped figures are shown side by side.

## 5. Studies

- **Indicator lab** (`signal-lab.py`).
  - Look-ahead test: on 6 liquid shares × 16 bars, each indicator is re-run on data ending at
    that bar and 1–5 bars later. An indicator whose marks appear late or change (causal < 0.9
    or delay > 3 bars) is reported as looking ahead and kept out of rankings.
  - Full prefix test (`signal-lab@5`): every indicator that earns a class above exploratory is re-run on
    every prefix of the last 700 days of the 8 most liquid shares. It passes when at least 90% of its
    marks appear within the delay the event study uses and at most 10% of the marks seen on the last bar
    of a prefix are gone in the full run (repainting). One that fails is methodologically invalid and
    leaves the rankings; the BH families are not recomputed, which keeps the other q-values conservative.
    Checked on known look-ahead indicators: delays up to 20 days and up to 80% vanished marks are caught.
  - Tradeable indicators are measured from the bar where the mark could first be seen. The 10-
    and 21-day excess return over the equal-weighted return of liquid shares is shown with
    NW t, BH q, net of costs and per holdout half.
- **Literature screens** (`screens.py`). 27 screens, among them the 52-week high, 12-1
  momentum, Minervini trend template, 200-day average, RSI(2), Donchian breakout, NR7,
  Wilder's ADX (daily high/low, which `dividends.adjust` scales like the close; a locked or
  untraded day has no range), the Darvas box breakout (`darvas_break`: top at a 52-week daily
  high not exceeded for 3 days, bottom at the lowest low since, not undercut for 3 days; a close
  above the top within the last 5 sessions and still above it; built from bars up to the day;
  the three-day confirmation is the common reading of Darvas 1960, a practitioner book), low volatility, Piotroski F, Greenblatt's magic formula, O'Higgins' Dogs (the 10 highest trailing dividend yields among the
  30 largest liquid shares; dividends from their ex-dates, only those `dividends.adjust` applied), low beta (`beta_series`: Frazzini
  and Pedersen's estimate, 3-day correlation times the ratio of daily volatilities, over 252 days instead of the paper's five years
  for the correlation, against the equal-weighted mean of all shares; long side only), cash capital increases above 1% of assets in the last annual cash flow (`issue`,
  Loughran and Ritter 1995; an avoidance list), Altman Z, Beneish M, gross
  profitability, accruals, Graham, buybacks and insider buys. Holdings, property and investment trusts
  get no Piotroski, Greenblatt, Altman, Beneish, gross profitability or accrual test (`OPERATING_TESTS`): their revenue is
  mostly value gains, and the score card leaves them out too. Each is re-tested on BIST with point-in-time statements and share
  counts, next-session fills, three cost scenarios, capacity, both halves and BH q.
- **Factors** (`quant.py`). Risk metrics (weekly closes) and factor scores. Today's scores end on the newest daily close:
  it replaces or follows the last weekly bar, after the weekly closes are put on the daily split scale (`to_latest_close`;
  no score when two recent weeks do not give one scale). `asOf` is that session, `weeklyAsOf` the last weekly bar. Quintile portfolios use the
  statements available at each date and next-session fills; periods without fills are skipped,
  never filled with zero. Since quant@13 the test runs on all four 4-week schedules (first rebalance in week 1, 2, 3 or 4): the
  price window moves a week every Saturday, so the single schedule used before was a different one each week. Table figures are
  means over the schedules, the curves show one whose calendar weeks stay fixed, and the Q5-Q1 spread is tested on the periods of
  all four in order of time. They overlap by up to three weeks; `stats.overlap_t` counts that overlap in full (trapezoid kernel).
  On pure chance it calls 7.1% significant at the 5% level (one schedule: 6.7%), so borderline q values are slightly optimistic.
- **Event study** (`event-study.py`). Market-adjusted abnormal return = the stock's return minus
  the equal-weighted market return. Day 0 is the announcement's session if it was published
  before 18:00, otherwise the next session.
  - Windows: [−20, −1], [0, +1], [+2, +21] and [+2, +61]. A window with a missing day is
    dropped, never zero-filled.
  - Inference uses calendar cohorts (weeks for short windows, months otherwise) with NW t and
    BH q.
  - Reaction quintiles use the **previous** period's breakpoints, so the group is known at day +1.
- **Panel regression** (`panel.py`). Stock-month panel (liquid 70%, final closes, flagged series
  trimmed). Next month's return is regressed on month-end characteristics, each z-scored within the
  month: 12-1 momentum, closeness to the 52-week high, MAX, abnormal volume and last month's return.
  The main model has month fixed effects (a cross-sectional reading) and standard errors clustered
  by firm and month (Cameron, Gelbach & Miller 2011); it is also run before and from 2025.
  Adding firm fixed effects is shown only as a check: with regressors built from a share's own past
  returns it is biased (dynamic panel). Result on 2026-12-01: only the 52-week-high proximity is
  significant, +0.93%/month per SD, t 2.50, and positive in both halves.
- **ABD backtests** (`abd-mercek/research/backtest.py`). Monthly price-only rules on each date's
  S&P 500 members. The same rules on today's members are kept as a comparison, showing how much
  survivorship and look-ahead flatter them.
- **ABD pairs** (`abd-mercek/research/pairs.py`).
  - Engle–Granger cointegration with MacKinnon p-values on a formation window.
  - BH q over all pairs tested.
  - Re-tested out of sample; pairs that fail are labelled exploratory.

## 6. Valuation (stock file)

`site/static/valuation.js`, every input editable:

- **DCF in real terms.** Real free cash flow (as filed × CPI from that year-end to the newest month), a real discount rate
  and real growth, so a nominal rate is never mixed with real cash flows. The terminal value's
  share of the total is shown.
- **Which model.** Banks, insurers, brokers, leasing and asset management companies are valued on equity (justified P/B), whatever
  format they report in: their cash is largely their customers'. Return on equity is that of the last twelve months; the rates are
  real for a company that restates for inflation and nominal for one that does not.
- **No value** from a base cash flow of zero or less. A result over three times the price, or under a third, carries a warning and
  what the three-year mean cash flow would give.
- **Reverse DCF.** The explicit-period growth that makes the value equal to today's price
  (bisection, other inputs fixed).
- **Sensitivity** table across discount rates and terminal growth rates.
- **New listings' last year (scorecard@12):** İş Yatırım replaces their 2025/12 balance sheet with the comparative of the newest report but leaves income and cash flow in the prospectus's money (March or June 2026). Where the year's profit in the balance sheet and in the income statement differ by exactly that CPI change, `statement_basis.lift_year` brings the income and cash lines to the balance sheet's money, and the last twelve months use the report's own year-ago column. The source's P/E and EV/EBITDA, which add the two moneys up, are not used. Without that proof nothing is changed. The F-score of these companies compares the two year-ends, because no balance sheet of September 2025 exists.
- **Return on equity after inflation (banks, insurers; scorecard@11):** (last twelve months' profit − (CPI ratio − 1) × equity a year before) / equity now. An approximation of the monetary loss: all equity is taken as monetary, so property and shares that rose with prices and dividends paid make it too low, new capital too high. None without the year-earlier balance sheet or when the profit is stretched from nine months.
- **Banks:** justified P/B = (ROE − g) / (r − g) with nominal inputs. There is no value when
  ROE ≤ g (growth that destroys value).
- **Holdings, REITs (GYO) and investment trusts:** no DCF, because consolidated cash flow with
  subsidiaries' debt gives no meaningful equity value. The page explains why instead.
- No target price is shown when a required input is missing.

## 6b. Portfolio lab: out of sample

The optimiser's weights in the main table are fitted on the same three years they are scored on
(in sample, optimistic). `site/static/walkforward.js` refits every method every 4 weeks on the
previous 52 weeks only. Each refit uses the same Ledoit-Wolf covariance and half-shrunk mean, with
a faster optimiser. The weights are held for 4 weeks while they drift with prices, and each
rebalance pays 0.2% per unit of turnover (buys plus sells). The first rebalance week moves with every new week
of data and changes the result (2026-12-26, ten large shares in TL: maximum-Sharpe 0.61, one week
later 0.41), so all four schedules are run, scored on the weeks they share, and averaged; the lowest
and highest Sharpe are shown. The table reports out-of-sample annual return,
volatility, Sharpe, maximum drawdown and turnover. About two years of out-of-sample weeks are too
few to rank the methods reliably, and the page says so.

## 7. Scenarios (portfolio lab)

`site/static/scenario.js`: OLS with an intercept, run in the browser.
- **Inputs.** The chosen mix's weekly returns (TL or USD) are regressed on the same weeks' changes in five factors:
  - BIST 100 return and USD/TRY change (Yahoo);
  - Brent return, VIX point change and US 10-year yield point change (FRED DCOILBRENTEU, VIXCLS, DGS10, built into `lab.json` by `lab_data.py`).
  Changes, not levels, so trending series do not create spurious regressions.
- **Estimate.** A scenario's estimated move is the slopes times the shocks, applied as a one-week move; the intercept (drift) is left out. The 95% band is for the mean response. The residual volatility shows how far a single week can deviate.
- **Stability.** The model detail shows each coefficient's t and its value in the first and second half of the sample, so instability is visible (e.g. the US 10-year coefficient).
- **Sectors.** Equal-weighted sector baskets (at least 5 shares) are estimated the same way.
- **Missing data.** A factor with fewer than 52 observations (e.g. FRED unreachable at build time) is left out, not zero-filled.
- **Over the following weeks** (`research/macro-lp.py`, local projections, Jordà 2005). For each shock and h = 0..8 weeks, BIST 100's cumulative log return from the shock week to h weeks later (in TL and in dollars) is regressed on the shock. The controls are the same week's other shocks and two lags of the shock and of the return. Errors are Newey-West with h+1 lags; missing weeks are dropped. About five years of weekly data (Yahoo weekly closes; FRED). Result on 2026-12-03: a +1% USD/TRY week passes into BIST 100 in TL only partly in the same week (+0.3%) and about fully within eight weeks (+1.2%); a +5 point VIX week is followed by −2.7% after four weeks. The USD/TRY shock is not exogenous to same-week BIST news, so that response is not causal.
- **Interpretation.** This describes past co-movement, not a forecast or a causal effect. A CBRT funding-cost factor (EVDS `TP.APIFON4`, weekly point change) is added when the site has an EVDS key (`research/evds.py`); there is no inflation shock, because CPI is monthly and published with a lag.

## 8. What is not modelled

- Taxes: withholding tax on dividends and capital gains tax. The weekly series (charts, strategy builder,
  event study) are split-adjusted but not dividend-adjusted; the daily backtests include gross dividends (§3).
- Interest on cash: in the strategy builder, time out of the market earns nothing.
- Intraday prices and borrow costs for short positions; partial fills at a limit price (a buy at a
  limit-up close is treated as not filled at all).
- Survivorship bias for shares delisted from BIST.

These limits are stated on the pages they affect.

## 9. Prices and the live price agent

Official closes come from İş Yatırım (`market-latest.json`, `data.json` `px`) and are what every ratio,
market value and score uses. The page also shows a **delayed price** (`live.json`, built by `live.py` from
Yahoo Finance) and, more recently, asks the source itself:

- **Live price agent** (`site/static/live-agent.js`): the page sends one POST to TradingView's public
  scanner (`scanner.tradingview.com/turkey/scan`) with every listed share and XU100, and reads back the
  last price and change. One request covers the whole list; the page polls every 20 s while a session can
  be live and the tab is visible (9:45–18:15 Istanbul on weekdays), otherwise every 3 minutes. A failed or
  malformed answer keeps the previous state and falls back to `live.json`, and a fresh agent state is not
  overwritten by an older `live.json`.
- **What "anlık" means here**: the free BIST data is **at least 15 minutes delayed** (the source says so:
  `update_mode` `delayed_streaming_900`; İş Yatırım's own pages carry the same notice). The agent shortens
  the delay's tail — the CI-scheduled `live.json` could be hours old — it does not make the exchange
  real-time. Real-time BIST needs a Borsa İstanbul licence (or a broker/TradingView paid feed); the page
  says "gecikmeli" wherever it shows such a price.
- **Sanity checks, same as `live.py`**: a quote is kept only when it is inside BIST's daily limit band
  (±10%, checked loosely at ±11%) of the last official close; anything else is dropped. A share without an
  official close to compare against is kept as is. Missing prices are left empty, never zero.
- **Time stamp**: TradingView's `time` is the session bar time (09:00), not the last trade, so the time shown is
  worked out (`quoteTime`): 15 minutes before the quote was received, never after the session's end (18:10; 12:40
  on a half day). It is the latest moment the price can stand for, not the time of a trade. An alarm fires only on a
  price whose time is after the alarm was set.
- **On the page** a poll changes prices in place (list cells, ticker, the open file's price); the open file is
  rebuilt only when its price turns from a close into a delayed price or back. The 5-minute bars of `live.json`
  stay with the agent's prices.
- **Market strip and top bar** now show the DAY's change for every instrument the scanner carries (BIST 100,
  BIST 30, Banka, USD/TRY, EUR/TRY, Altın, Brent, VIX: `change` = percent against the previous close, on the
  turkey/forex/cfd scans) — three more POSTs per poll, same origin allowance. Instruments the scanner does not
  carry (Sınai endeksi, ABD 10 yıllık getirisi) keep the weekly change from `benchmarks.json`; the strip's note
  and each cell's title say which basis is shown. The sparkline is still the last 26 weekly closes, the value is
  the day's quote when there is one. Brent is TradingView's UKOIL, gold is TVC:GOLD, VIX is TVC:VIX.

## AI company texts (`ai-analyses.py`, `ai_facts.py`)
Written by a free language model from about ten findings computed here: the newest period against the same period a year earlier, both in
the newest period's money where the company restates (TMS 29), otherwise nominal and said so. No percentage is given through zero or
between periods of unknown purchasing power. Every figure of the reply must be one of the findings (same unit, rounding allowed); a reply
with another figure, or with a percentage in the wrong direction, is not used. The comments themselves are not verified.

A text is also refused for a statement the findings do not support (`ai_facts.unfounded`): real figures called nominal or their growth put down to inflation, a financing
cost named as a cause, FAVÖK, "x kat arttı" for "x katına çıktı", a change of a share given for today only, letters outside the Turkish alphabet. The checks read wording, not
meaning: other wrong interpretations can remain. `ai-analyses.py --check` (offline, also at the start of every run) applies the checks to the stored texts and writes `faults`;
the page folds such a text with the fault named and it is rewritten early.

## Smart money filters (list)

The first reading of a session (about 18:45 Istanbul) is made against Yahoo's closing prices, checked with İş Yatırım on a sample; the evening run repeats it
against İş Yatırım's table.

`smc.py` writes one line per share (`smc-summary.json`); `site/static/smcfilters.js` turns it into eight filters for each direction. A break or a sweep is
new for five sessions, the last close included. A new break must still hold: the last close stands beyond the broken level. A sweep is a bar that trades beyond
the last unbroken swing low (high) and closes back inside, as long as no later close breaks that level. "In the zone" means the last close lies inside
an order block that has not been broken, or a fair value gap that has not been filled. Everything is as of the last close, not the delayed price.

Measured on 2026-12-31 (`smc-study.py`, which reads the events from `smc.structure()`, the site's own code; corrected daily prices since 2021-12, liquid shares, bought at
the next close, excess over the mean of all liquid shares, before costs, today's listed companies only; q: Benjamini-Hochberg over the 18 tests):

| Event | n | 5 sessions | 20 sessions | 5 sessions before / from 2025 | q (5) | q (20) |
|---|---|---|---|---|---|---|
| BOS up | 2,718 | −0.54% | −0.52% | −1.14% / +0.02% | 0.003 | 0.26 |
| CHoCH up | 2,539 | −0.73% | −0.60% | −0.88% / −0.59% | <0.001 | 0.07 |
| Sweep of a low | 4,438 | −0.11% | +0.06% | −0.36% / +0.05% | 0.26 | 0.84 |
| BOS down | 3,169 | −0.17% | −0.10% | −0.17% / −0.18% | 0.03 | 0.43 |
| CHoCH down | 3,220 | −0.76% | −1.48% | −0.51% / −0.95% | <0.001 | <0.001 |
| Sweep of a high | 5,383 | +0.20% | +0.42% | +0.05% / +0.33% | 0.57 | 0.07 |

Every sweep counts, also a later one of the same level, as in the filter. Random share-days: −0.04% and +0.11%. A new break up is therefore not a buying signal by itself, a sweep says nothing about the next weeks, and a turn down (CHoCH) was followed by further
weakness (−2.29% over 20 sessions since 2025). The panel says so. The order-block, gap and half-of-the-range filters are states, not events, and are not measured.

## Funds at 3% (`fund_stakes.py`, filter "Kurumsal fon %3+")

Since 2026-09-11 (SPK decision 54/1614) a fund founder tells KAP when its funds together reach 3% of a company or fall below it, on the free float for
funds traded on TEFAS and on the capital for the others. `market-events.py` reads the level, its direction and what it is a share of from each notice;
every founder words it in its own way. A company is in the filter when the newest notice of at least one founder leaves its funds at 3% or more. A notice without a
readable level (the figures are in an attached file) ends the founder's older level instead of leaving it to stand. A level under 5% from before 2026-09-11 does
not count, because a fall was not told then. The share of the capital is never shown as one of the free float; where the notice does not say, the page says only "payı".
