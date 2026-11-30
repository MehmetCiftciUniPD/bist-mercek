"""Statements are usable only after their actual KAP publication (look-ahead defect, fixed 2026-11-29).

The calendar estimate (annual reports usable from 1 April) was earlier than the
actual publication for 473 of 4,221 company-periods with a known date, by 38
days at the median; 2023 annual reports (first TMS 29 year, extended deadline)
account for 358 of them.
"""
from datetime import date, datetime

import point_in_time as pit


def test_estimate_calendar():
    assert pit.estimate('2025/12') == date(2026, 4, 1)
    assert pit.estimate('2026/9') == date(2026, 11, 15)


def test_actual_publication_is_usable_from_next_day():
    av = pit.Availability(pubs={'AAA': {'2023/12': datetime(2024, 5, 10, 18, 30)}})
    assert av('AAA', '2023/12') == date(2024, 5, 11)          # not 1 April 2024
    assert av.summary()['actualAfterEstimate'] == 1


def test_same_day_publication_cannot_be_traded_that_day():
    av = pit.Availability(pubs={'AAA': {'2026/9': datetime(2026, 11, 4, 8, 0)}})
    assert av('AAA', '2026/9') == date(2026, 11, 5)


def test_missing_registry_entry_falls_back_and_is_counted():
    av = pit.Availability(pubs={})
    assert av('BBB', '2021/6') == date(2021, 9, 1)
    assert av.summary()['estimated'] == 1 and av.summary()['actual'] == 0


def test_publications_share_dates_across_share_classes(tmp_path):
    import json
    reg = tmp_path / 'r.json'; uni = tmp_path / 'u.json'
    reg.write_text(json.dumps({'notices': {
        '1': {'codes': ['KRDMD'], 'published': '2026-11-10T18:00', 'period': '2026/9'},
        '2': {'codes': ['KRDMD'], 'published': '2026-11-20T18:00', 'period': '2026/9'}}}))
    uni.write_text(json.dumps({'companies': [{'codes': ['KRDMA', 'KRDMB', 'KRDMD']}]}))
    pubs = pit.publications(reg, uni)
    assert pubs['KRDMA']['2026/9'] == datetime(2026, 11, 10, 18, 0)   # first publication, any share class


def test_shares_point_in_time_with_bonus_after_period_end(tmp_path):
    import json
    sh = tmp_path / 's.json'; sp = tmp_path / 'p.json'
    sh.write_text(json.dumps({'companies': {'AAA': {'2026/6': 100.0, '2026/9': 250.0}}}))
    # 100% bonus on 2026-08-15 (day 20680), i.e. between the June period end and the September report
    sp.write_text(json.dumps({'companies': {'AAA': [[20680, 2.0]]}}))
    av = pit.Availability(pubs={'AAA': {'2026/6': datetime(2026, 8, 5, 18), '2026/9': datetime(2026, 11, 4, 8)}})
    s = pit.Shares(av, sh, sp)
    assert s.value('AAA', date(2026, 9, 1)) == 200.0     # June count x bonus after June: 100 x 2
    assert s.value('AAA', date(2026, 11, 10)) == 250.0   # September report includes the bonus and a rights issue (+50)
    assert s.value('AAA', date(2026, 7, 1)) is None      # nothing usable yet
    assert s.summary()['fallbackCurrent'] == 1
