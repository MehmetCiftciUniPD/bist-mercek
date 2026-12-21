import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location('site_build', Path(__file__).resolve().parents[1] / 'research' / 'site.py')
site = importlib.util.module_from_spec(spec)
spec.loader.exec_module(site)


def test_first_filing_per_period():
    reports = [
        {'date': '2026-10-27T09:10', 'year': 2026, 'period': 3},   # re-filing of 9M
        {'date': '2026-10-26T18:20', 'year': 2026, 'period': 3},   # first 9M
        {'date': '2026-10-28T20:00', 'year': 2026, 'period': 3},   # correction
        {'date': '2026-08-10T18:30', 'year': 2026, 'period': 2},
        {'date': '2026-05-11T19:00', 'year': 2026, 'period': 1},
        {'date': '2026-03-09T18:40', 'year': 2025, 'period': 4},
        {'date': '2026-11-01T10:00', 'year': None, 'period': 3},   # no period: left out
    ]
    assert site.first_filings(reports) == [['2026-10-26T18:20', 2026, 3], ['2026-08-10T18:30', 2026, 2], ['2026-05-11T19:00', 2026, 1]]
    assert site.first_filings([]) == []
