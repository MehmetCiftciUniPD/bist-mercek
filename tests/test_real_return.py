"""Banks and insurers: return on equity after inflation (scorecard.real_return)."""
import pytest


def test_real_return(research):
    sc = research('scorecard')
    cpi = sc.statement_basis.Cpi({'m': ['2025-09', '2026-09'], 'v': [100.0, 130.0]})
    record = {'group': 'UFRS_K', 'periods': ['2025/9', '2026/9'], 'values': {'equity': [100.0, 125.0], 'netIncome': [10.0, 25.0]}}
    now = sc.Year(record, '2026/9')
    # 25 earned, prices took 30 from the 100 of a year before: -5 on 125
    assert sc.real_return(record, now, '2026/9', cpi) == {'roeReal': pytest.approx(-0.04), 'inflation': pytest.approx(0.3)}
    assert sc.real_return({**record, 'group': 'XI_29'}, now, '2026/9', cpi) == {}          # inflation accounting already
    assert sc.real_return(record, now, '2026/9', sc.statement_basis.Cpi({})) == {'roeReal': None}   # no index
    alone = {'group': 'UFRS', 'periods': ['2026/9'], 'values': {'equity': [125.0], 'netIncome': [25.0]}}
    assert sc.real_return(alone, sc.Year(alone, '2026/9'), '2026/9', cpi) == {'roeReal': None}      # no balance sheet a year before
    assert sc.real_return(record, now, '2026/9', cpi, stretched=True) == {'roeReal': None}
