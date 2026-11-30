"""Cross-source validation and data confidence."""
import pytest


@pytest.fixture(scope='module')
def vs(research):
    return research('validate-sources')


def company(values, group='XI_29', period='2026/9'):
    return {'group': group, 'periods': [period], 'values': {k: [v] for k, v in values.items()}}


FULL = {'assets': 100.0, 'currentAssets': 40.0, 'currentLiabilities': 30.0, 'noncurrentLiabilities': 20.0,
        'equity': 50.0, 'revenue': 80.0, 'netIncome': 5.0, 'ocf': 7.0}


def test_agreement_within_tolerance(vs):
    out = vs.compare_sources(dict(FULL, assets=100.3), FULL)
    assert out['assets']['result'] == 'agree'
    out = vs.compare_sources(dict(FULL, assets=150.0), FULL)
    assert out['assets']['result'] == 'differ'


def test_missing_values_are_not_agreement(vs):
    out = vs.compare_sources({'assets': 100.0}, {'equity': 50.0})
    assert out['assets']['result'] == 'missing_secondary' and out['equity']['result'] == 'missing_primary'


def test_balance_identity(vs):
    assert vs.accounting(FULL)[0] == 'ok'
    assert vs.accounting(dict(FULL, equity=60.0))[0] == 'fail'
    assert vs.accounting({'assets': 1.0})[0] == 'untestable'
    assert vs.accounting(dict(FULL, revenue=float('nan')))[0] == 'invalid'


def test_full_agreement_and_current_is_100(vs):
    cross = vs.compare_sources(FULL, FULL)
    assert vs.confidence(company(FULL), {'status': 'current'}, cross, ('ok', None))['score'] == 100


def test_contradicted_core_figure_caps_score(vs):
    cross = vs.compare_sources(dict(FULL, netIncome=-5.0), FULL)
    assert vs.confidence(company(FULL), {'status': 'current'}, cross, ('ok', None))['score'] <= 60


def test_bank_template_not_penalised_for_industrial_fields(vs):
    bank = company({'assets': 100.0, 'equity': 10.0, 'netIncome': 1.0}, group='UFRS_K')
    c = vs.confidence(bank, {'status': 'current'}, None, ('untestable', 'x'))
    assert c['parts']['completeness'] == 1 and c['parts']['accounting'] == 1
