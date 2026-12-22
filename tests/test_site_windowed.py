"""First-load split of time-windowed records (B10): the list keeps the window, the stock file keeps all."""
from datetime import date

import pytest


@pytest.fixture(scope='module')
def site(research):
    return research('site')


TODAY = date(2026, 12, 5)


def test_old_buybacks_and_trades_move_to_the_stock_file(site):
    bb = [{'d': '2026-12-04T19:08', 's': 'a'}, {'d': '2026-11-01T10:00', 's': 'b'}, {'d': '2026-10-01T10:00', 's': 'c'}]
    ins = [{'date': '2026-11-20', 'buy': 1, 'text': 't1'}, {'date': '2026-09-01', 'buy': 2, 'text': 't2'}]
    row, detail = {'bb': bb, 'ins': ins}, {}
    site.split_windowed(row, detail, TODAY)
    assert detail['bb'] == bb and detail['ins'] == ins                      # full lists, texts included
    assert [x['s'] for x in row['bb']] == ['a', 'b']                        # 2026-11-01 is within 35 days
    assert row['ins'] == [{'date': '2026-11-20', 'buy': 1}]                 # in window, text dropped


def test_every_record_inside_the_page_windows_stays(site):
    # recentBuyback looks back 31 days and insiderNet 30 from the page clock, never before the build.
    bb = [{'d': '2026-11-04T09:00'}, {'d': '2026-10-31T09:00'}, {'d': '2026-10-30T23:59'}]
    row, detail = {'bb': bb}, {}
    site.split_windowed(row, detail, TODAY)
    assert row['bb'] == bb[:2]          # 35-day margin: 2026-10-31 stays, 10-30 moves


def test_texts_leave_but_every_fund_and_spk_record_stays(site):
    ft = [{'kind': 'purchase', 'date': '2025-01-01T10:00', 'price': 3.0, 'text': 'x'}]
    spk = [{'date': '2024-01-01', 'type': 'işlem yasağı', 'text': 'y'}]
    row, detail = {'ft': ft, 'spk': spk}, {}
    site.split_windowed(row, detail, TODAY)
    assert row['ft'] == [{'kind': 'purchase', 'date': '2025-01-01T10:00', 'price': 3.0}]
    assert row['spk'] == [{'date': '2024-01-01', 'type': 'işlem yasağı'}]
    assert detail == {'ft': ft, 'spk': spk}


def test_recent_lists_without_texts_are_left_alone(site):
    row, detail = {'bb': [{'d': '2026-12-01T10:00'}], 'ins': [], 'ft': None}, {}
    site.split_windowed(row, detail, TODAY)
    assert detail == {} and row == {'bb': [{'d': '2026-12-01T10:00'}], 'ins': [], 'ft': None}


def test_last_split_is_the_latest_real_share_change(site):
    # 20137 = 2025-02-17; 20400 = 2025-11-07. A ratio of 1 (or none) is no share change.
    assert site.last_split([[20137, 5.0], [20400, 1.0], [20300, 0.5]]) == '2025-07-31'
    assert site.last_split([[20400, 1.0]]) is None and site.last_split(None) is None


def test_list_card_keeps_only_what_the_list_reads(site):
    card = {'t': 'industrial', 'year': '2026/9', 'f': {'n': 9, 'score': 7, 'items': [{'k': 'roa'}]},
            'z': {'z': 2.9, 'zone': 'safe', 'parts': [1, 2]}, 'lev': {'ratio': 1.2, 'netDebt': 5}, 'magic': {'yield': 0.1},
            'dupont': {'roe': 0.2, 'margin': 0.1}, 'val': {'pe': 9}, 'equityAssets': 0.6, 'netDebtEquity': 0.4,
            'roic': 0.15, 'roicTax': 'statutory', 'fcfYield': 0.07}
    assert site.list_card(card) == {'f': {'n': 9, 'score': 7}, 'z': {'z': 2.9, 'zone': 'safe'}, 'lev': {'ratio': 1.2},
                                    'dupont': {'roe': 0.2}, 'equityAssets': 0.6, 'netDebtEquity': 0.4,
                                    'roic': 0.15, 'fcfYield': 0.07}
    assert site.list_card({'t': 'bank', 'bank': {'roe': 0.18, 'roa': 0.01}}) == {'bank': {'roe': 0.18}}
    assert site.list_card({'t': 'holding', 'dupont': None, 'equityAssets': 0.75, 'netDebtEquity': 0.01, 'val': {'pb': 0.3}}) == {'equityAssets': 0.75, 'netDebtEquity': 0.01}
    assert site.list_card({'reason': 'geçmiş yok'}) == {}
