"""Shared data contract (contract.py): helper rules and the datasets that already carry it."""
import json
from pathlib import Path

import pytest

import contract

DATA = Path(__file__).resolve().parents[1] / 'data'
# Outputs whose producers write the contract keys.
FILES = {'bist': ['event-study', 'screens', 'quant', 'signal-lab', 'validation-report', 'data-confidence', 'health'],
         'abd': ['backtest', 'pairs', 'membership', 'health']}


def good(**kw):
    base = dict(as_of='2026-11-27', sources=['KAP'], coverage={'companies': 10}, validation='passed',
                methodology='x@1', limitations=['a'])
    base.update(kw)
    return contract.envelope('BIST', **base)


def test_envelope_is_valid_and_complete():
    doc = good()
    assert contract.check(doc) == []
    assert set(contract.REQUIRED) <= set(doc)


@pytest.mark.parametrize('bad', [dict(validation='ok'), dict(methodology='x'), dict(sources=[]),
                                 dict(coverage={}), dict(as_of='27.11.2026'), dict(limitations=[1])])
def test_envelope_rejects_bad_values(bad):
    with pytest.raises(ValueError):
        good(**bad)


def test_check_reports_missing_keys():
    assert 'missing asOf' in contract.check({'schemaVersion': 1})


def test_kap_id():
    assert contract.kap_id('https://kap.org.tr/tr/sirket-bilgileri/ozet/1303-a1-capital-yatirim') == '1303'
    assert contract.kap_id(None) is None


@pytest.mark.parametrize('name', sorted({n for v in FILES.values() for n in v}))
def test_published_datasets_carry_the_contract(name):
    path = DATA / f'{name}.json'
    if not path.exists():
        pytest.skip(f'{name}.json not present (data not pulled)')
    doc = json.loads(path.read_text())
    if name not in FILES['bist' if (DATA / 'kap-universe.json').exists() else 'abd']:
        pytest.skip('other repository')
    assert contract.check(doc) == []
