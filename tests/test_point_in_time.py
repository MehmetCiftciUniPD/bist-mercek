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


def test_shares_bonus_timing_is_corrected_and_inconsistent_counts_are_not_used(tmp_path):
    """TNZTP: Yahoo reports a 763,587:1 split it never applied to the closes (past market cap 7.6 x 10^5 too high);
    LINK: a 41:1 bonus already in the 2025/12 capital before its ex-date; AZTEK: a 10:1 split on 2025-12-01 not yet
    in the 2025/12 capital (2026-12-04)."""
    import json
    sh = tmp_path / 's.json'; sp = tmp_path / 'p.json'
    sh.write_text(json.dumps({'companies': {
        'BAD': {'2023/12': 128.0, '2025/9': 400.0},
        'BON': {'2025/9': 10.0, '2025/12': 410.0, '2026/6': 410.0},
        'LAG': {'2025/9': 100.0, '2025/12': 100.0, '2026/6': 1000.0},
        'OK': {'2023/12': 100.0, '2025/9': 300.0}}}))
    sp.write_text(json.dumps({'companies': {'BAD': [[20153, 763587.0]],          # 2025-03-06
                                            'BON': [[20528, 41.0]],              # 2026-03-16
                                            'LAG': [[20423, 10.0]],              # 2025-12-01
                                            'OK': [[20153, 2.0]]}}))             # bonus plus a rights issue
    av = pit.Availability(pubs={c: {'2023/12': datetime(2024, 3, 1), '2025/9': datetime(2025, 11, 1),
                                    '2025/12': datetime(2026, 3, 1), '2026/6': datetime(2026, 8, 1)} for c in ('BAD', 'BON', 'LAG', 'OK')})
    s = pit.Shares(av, sh, sp)
    assert s.value('BAD', date(2024, 6, 1)) is None                 # 128 x 763,587 > 2 x 400: not used
    assert s.value('BAD', date(2025, 12, 1)) == 400.0
    assert s.value('BON', date(2025, 12, 1)) == 410.0               # 10 x 41
    assert abs(s.value('BON', date(2026, 4, 1)) - 410.0) < 1e-9     # 410 already holds the 41:1 bonus
    assert s.value('BON', date(2026, 9, 1)) == 410.0
    assert s.value('LAG', date(2025, 12, 1)) == 1000.0              # 100 x 10 (split after September)
    assert s.value('LAG', date(2026, 4, 1)) == 1000.0               # 2025/12 does not hold the split yet: x 10
    assert s.value('OK', date(2024, 6, 1)) == 200.0                 # 100 x 2 < 300: a rights issue followed
    summary = s.summary()
    assert summary['inconsistent'] == {'BAD': ['2023/12']}
    assert summary['corrected'] == {'BON': {'2025/12': round(1 / 41, 4)}, 'LAG': {'2025/12': 10.0}}


def test_wrong_split_ratio_is_scaled_to_the_next_statement(tmp_path):
    """ESEN: Yahoo reports 5.77:1 on 2023-11-29 but the paid-in capital went 64 -> 260 (4.06:1), so the
    2022 count carried by the Yahoo ratio is 42% too high. The capital increase was the bonus: the earlier
    row is scaled to the next one instead of being dropped."""
    import json
    sh = tmp_path / 's.json'; sp = tmp_path / 'p.json'
    sh.write_text(json.dumps({'companies': {'AAA': {'2021/12': 64.0, '2022/12': 64.0, '2023/12': 260.0, '2025/9': 260.0}}}))
    sp.write_text(json.dumps({'companies': {'AAA': [[19660, 5.773207]]}}))      # 2023-11-29
    av = pit.Availability(pubs={c: {'2021/12': datetime(2022, 3, 1), '2022/12': datetime(2023, 3, 1),
                                    '2023/12': datetime(2024, 3, 1), '2025/9': datetime(2025, 11, 1)} for c in ('AAA',)})
    s = pit.Shares(av, sh, sp)
    assert s.value('AAA', date(2023, 6, 1)) == 260.0            # 64 x 4.06, not 64 x 5.77
    assert s.value('AAA', date(2024, 6, 1)) == 260.0
    assert s.summary()['inconsistent'] == {}


def test_daily_share_count_steps_take_precedence(tmp_path):
    """İş Yatırım's daily SERMAYE change points give the count in force; the statement periods are not consulted. A
    split Yahoo does not list left its closes undivided, so nothing is applied (POLHO 2025-09-16, 3.77 bn -> 758.5 mn)."""
    import json
    sh = tmp_path / 's.json'; sp = tmp_path / 'p.json'
    sh.write_text(json.dumps({'companies': {'AAA': {'2024/12': 100.0}},
                              'steps': {'AAA': [[19000, 3774776170.0], [20347, 758500000.0]]}}))   # 2025-09-16
    sp.write_text(json.dumps({'companies': {}}))
    s = pit.Shares(pit.Availability(pubs={}), sh, sp, unit=1e6)
    assert s.value('AAA', date(2025, 9, 10)) == 3774.77617
    assert s.value('AAA', date(2025, 9, 16)) == 758.5
    assert s.value('AAA', date(2020, 1, 1)) is None            # before the first known count
    assert s.summary()['steps'] == 1 and s.summary()['rejected'] == []


def test_steps_are_on_the_scale_of_the_split_adjusted_price(tmp_path):
    """ONCSM 2026-12-10, 13:1: the close before it is divided by 13, so the count before it is multiplied by 13. Until
    2026-12-23 it was not, and the past market value was 1/13 of the real one: look-ahead in every value and size test."""
    import json
    sh = tmp_path / 's.json'; sp = tmp_path / 'p.json'
    ex = 20797                                                 # 2026-12-10
    sh.write_text(json.dumps({'companies': {}, 'steps': {'AAA': [[19361, 23.85e6], [ex, 310.05e6]],
                                                         'EARLY': [[19361, 100e6], [ex - 1, 200e6]],
                                                         'RIGHTS': [[19361, 100e6], [ex - 1, 150e6]]}}))
    sp.write_text(json.dumps({'companies': {'AAA': [[ex, 13.0]], 'EARLY': [[ex, 2.0]]}}))
    s = pit.Shares(pit.Availability(pubs={}), sh, sp, unit=1e6)
    raw_before, raw_after = 91.0, 7.0                          # the same value on both sides of the issue
    for day, close in ((ex - 1, raw_before / 13), (ex, raw_after)):
        assert abs(close * s.value('AAA', day) - 91.0 * 23.85) < 1e-6
    assert s.value('EARLY', ex - 2) == s.value('EARLY', ex - 1) == s.value('EARLY', ex) == 200.0   # recorded a session early
    assert s.value('RIGHTS', ex - 2) == 100.0 and s.value('RIGHTS', ex - 1) == 150.0               # new money, no split
