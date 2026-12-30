"""Checks shown on the stock file: how many pass and which do not."""
import pytest


@pytest.fixture(scope='module')
def dc(research):
    return research('data_checks')


def trust(score=100, reasons=(), **parts):
    return {'score': score, 'reasons': list(reasons), 'parts': {**dict.fromkeys(('completeness', 'freshness', 'crossSource', 'accounting'), 1.0), **parts}}


def test_all_pass(dc):
    assert dc.checks(trust(), 'tms29', {}, None, False, 0) == {'ok': 8, 'n': 8, 'r': []}
    assert dc.checks(None, 'tms29', {}, None, False, 0) is None


def test_each_known_problem_costs_one_and_is_named(dc):
    out = dc.checks(trust(88, ['KAP özetiyle karşılaştırılamadı'], crossSource=0.6), 'unknown', {'investUnknown': True}, 19724, False, 3)
    assert out['ok'] == 3 and len(out['r']) == 5 and 'bad' not in out
    assert any('02.01.2024' in x for x in out['r']) and any('3 tanesinde' in x for x in out['r'])


def test_unknown_volume_does_not_pass(dc):
    assert dc.checks(trust(), 'nominal', None, None, False, None)['ok'] == 7


def test_missing_series_counts_once(dc):
    assert dc.checks(trust(), 'nominal', {}, 19724, True, 0)['r'] == ['haftalık fiyat serisi yok']


def test_contradicted_table_is_marked(dc):
    assert dc.checks(trust(60, ['KAP ile farklı: net kâr'], crossSource=0.8), 'tms29', {}, None, False, 0)['bad'] == 1
    assert dc.checks(trust(80, ['x'], accounting=0.0), 'tms29', {}, None, False, 0)['bad'] == 1
