"""Insider de-duplication (confirmed defects, fixed 2026-11-29)."""
import pytest


@pytest.fixture(scope='module')
def site(research):
    return research('site')


def trade(who, buy, start, end, date='2026-09-16'):
    return {'date': date, 'buy': buy, 'sell': 0.0, 'startPct': start, 'endPct': end, 'who': who}


def test_group_members_filing_the_same_trade_count_once(site):
    # KLRHO: three family members each filed the group's 5.8m purchase.
    rows = [trade(n, 5_800_000.0, 26.33, 26.69) for n in ('ÜMİT', 'VAHİT', 'NAHİT')]
    assert len(site.dedupe_insider_trades(rows)) == 1


def test_different_people_with_different_holdings_stay_separate(site):
    rows = [trade('A', 1000.0, 10.0, 10.1), trade('B', 1000.0, 5.0, 5.1)]
    assert len(site.dedupe_insider_trades(rows)) == 2


def test_company_refiling_is_dropped_even_with_other_share_after(site):
    # KRSTL: company wrote 7.27%, the insider 7.24% for the same trade.
    rows = [dict(trade('', 1_913_634.0, None, 7.27, '2026-11-25')), trade('KRİSTAL', 1_913_634.0, 7.0, 7.24, '2026-11-25')]
    out = site.dedupe_insider_trades(rows)
    assert len(out) == 1 and out[0]['who'] == 'KRİSTAL'


def test_company_only_filing_is_kept(site):
    assert len(site.dedupe_insider_trades([trade('', 500.0, None, 3.0)])) == 1
