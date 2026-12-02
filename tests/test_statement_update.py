"""Automatic statement updates keep what was known before (point in time)."""
import copy

import pytest


@pytest.fixture(scope='module')
def su(research):
    return research('statement-update')


def history():
    return {'companies': {
        'AAA': {'group': 'XI_29', 'periods': ['2025/9', '2025/12', '2026/6'],
                'values': {'assets': [100.0, 120.0, 130.0], 'netIncome': [5.0, 8.0, 4.0]}},
        'CLUB': {'group': 'XI_29', 'periods': ['2025/12'], 'values': {'assets': [50.0]}},
        'GAP': {'group': 'XI_29', 'periods': ['2026/6'], 'values': {'assets': [10.0]}}}}


REG = {'companies': {
    'AAA': {'status': 'pending', 'kapLatest': '2026/9', 'periods': {'2026/9': ['2026-11-16T18:25', '1', 1]}},
    'CLUB': {'status': 'pending', 'kapLatest': '2026/3', 'offCalendar': True, 'periods': {}},
    'GAP': {'status': 'pending', 'kapLatest': '2026/9', 'periods': {}},
    'CUR': {'status': 'current', 'kapLatest': '2026/9', 'periods': {}}}}


def fake_fetch(code, group, periods):
    if code == 'GAP':
        return {}, 'h', 'u'
    cols = {'2026/9': ({'assets': 160.0, 'netIncome': 9.0, 'revenue': 300.0}, {}),
            '2025/9': ({'assets': 100.0, 'netIncome': 5.0}, {}),
            '2026/6': ({'assets': 130.0, 'netIncome': 4.0}, {})}
    return cols, 'hash', 'https://example.invalid'


def test_pending_period_is_appended_without_touching_old_values(su):
    h = history()
    entries = su.update(h, REG, fake_fetch, '2026-11-30T15:00')
    a = h['companies']['AAA']
    assert a['periods'] == ['2025/9', '2025/12', '2026/6', '2026/9']
    assert a['values']['assets'] == [100.0, 120.0, 130.0, 160.0]
    assert a['values']['revenue'] == [None, None, None, 300.0]      # new field: older periods stay unknown
    assert {e['code']: e['result'] for e in entries} == {'AAA': 'added', 'CLUB': 'skipped', 'GAP': 'skipped'}
    assert next(e for e in entries if e['code'] == 'CLUB')['offCalendar'] is True   # tried, flagged; source lacks 2026/3
    assert h['companies']['CLUB']['periods'] == ['2025/12']


def test_restated_older_value_is_versioned_not_overwritten(su):
    h = history()

    def restating(code, group, periods):
        cols, d, u = fake_fetch(code, group, periods)
        cols['2025/9'] = ({'assets': 110.0, 'netIncome': 5.0}, {})   # source now shows a restated 2025/9
        return cols, d, u
    su.update(h, REG, restating, 'now')
    a = h['companies']['AAA']
    assert a['values']['assets'][0] == 100.0
    assert a['versions'] == [{'period': '2025/9', 'field': 'assets', 'stored': 100.0, 'new': 110.0, 'seen': 'now',
                              'source': 'https://example.invalid', 'reason': 'restated'}]
    assert a['comparatives']['2026/9']['period'] == '2025/9'


def test_common_factor_is_labelled_tms29(su):
    entries = su.classify([{'stored': 61.158, 'new': 79.341}, {'stored': -2.598, 'new': -3.37}])
    assert {e['reason'] for e in entries} == {'tms29'} and entries[0]['factor'] == pytest.approx(1.2973, abs=1e-3)


def test_rerun_adds_nothing_twice(su):
    h = history()
    su.update(h, REG, fake_fetch, 'now')
    before = copy.deepcopy(h)
    reg = copy.deepcopy(REG); reg['companies']['AAA']['status'] = 'current'
    su.update(h, reg, fake_fetch, 'later')
    assert h == before


def test_failed_download_changes_nothing(su):
    h = history(); before = copy.deepcopy(h)

    def broken(*a):
        raise OSError('down')
    entries = su.update(h, REG, broken, 'now')
    assert h == before and entries[0]['result'] == 'failed'


def test_full_rerun_merge_keeps_stored_values_and_added_periods(research):
    store = research('statement_store')
    old = {'periods': ['2025/12', '2026/9'], 'values': {'assets': [120.0, 160.0]}, 'group': 'XI_29'}
    fresh = {'periods': ['2025/12', '2026/6'], 'values': {'assets': [150.0, 140.0]}, 'group': 'XI_29', 'source': 's'}
    n = store.merge_record(old, fresh, 'now', 's')
    assert old['periods'] == ['2025/12', '2026/6', '2026/9']
    assert old['values']['assets'] == [120.0, 140.0, 160.0]   # 2025/12 kept as stored, 2026/6 added, 2026/9 kept
    assert n == 1 and old['versions'][0]['new'] == 150.0


def test_history_envelope_is_valid_and_dates_the_newest_period():
    import contract
    import statement_store as ss
    h = {'companies': {'A': {'periods': ['2025/12', '2026/9'], 'versions': [{}]}, 'B': {'periods': ['2026/6']}}}
    m = ss.history_envelope(h)
    assert contract.check(m) == [] and m['asOf'] == '2026-09-30'
    assert m['coverage'] == {'companies': 2, 'periods': 3, 'versions': 1}
    assert m['validationStatus'] == 'not_validated'


def test_added_periods_record_where_and_when_they_were_read(su, research):
    h = history()
    su.update(h, REG, fake_fetch, '2026-11-30T15:00')
    assert h['companies']['AAA']['provenance'] == {'2026/9': {
        'source': 'https://example.invalid', 'retrieved': '2026-11-30T15:00', 'documentHash': 'hash', 'kapPublished': '2026-11-16T18:25'}}
    assert 'provenance' not in h['companies']['GAP']            # nothing added, nothing recorded
    store = research('statement_store')
    old = {'periods': ['2025/12'], 'values': {'assets': [120.0]}, 'group': 'XI_29'}
    store.merge_record(old, {'periods': ['2025/12', '2026/6'], 'values': {'assets': [120.0, 140.0]}, 'group': 'XI_29', 'source': 's'}, 'now', 's')
    assert old['provenance'] == {'2026/6': {'source': 's', 'retrieved': 'now'}}   # unknown hash left out, not null
