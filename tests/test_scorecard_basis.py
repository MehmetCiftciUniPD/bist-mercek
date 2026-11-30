"""Scorecard basis follows the data (2026/12 vs 2025/12 next year) but never a stale period."""
import pytest


@pytest.fixture(scope='module')
def sc(research):
    return research('scorecard')


def test_latest_comparable_pair(sc):
    assert sc.basis_for(['2024/12', '2025/9', '2025/12', '2026/6', '2026/9'], '2026/9') == ('2026/9', '2025/9', 9)


def test_next_annual_period_is_used_when_it_arrives(sc):
    periods = ['2025/9', '2025/12', '2026/6', '2026/9', '2026/12']
    assert sc.basis_for(periods, '2026/12') == ('2026/12', '2025/12', 12)


def test_year_end_alone_when_no_pair(sc):
    assert sc.basis_for(['2025/12', '2026/6'], '2026/9') == ('2025/12', None, 12)


def test_stale_statement_is_not_scored(sc):
    assert sc.basis_for(['2024/12'], '2026/9') is None
