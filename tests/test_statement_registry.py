"""Financial statement registry: statuses from actual KAP notices."""
import pytest


@pytest.fixture(scope='module')
def reg(research):
    return research('statement-registry')


def test_period_from_kap_term(reg):
    assert reg.period_of({'year': 2026, 'period': 3}) == '2026/9'
    assert reg.period_of({'year': 2025, 'period': 4}) == '2025/12'
    assert reg.period_of({'year': None, 'period': 3}) is None
    assert reg.period_of({'year': 2026, 'period': 7}) is None


UNIVERSE = [{'codes': ['AAA']}, {'codes': ['BBB']}, {'codes': ['CCC']}, {'codes': ['DDD']}, {'codes': ['CLUB']}]
NOTICES = {
    '1': {'codes': ['AAA'], 'published': '2026-11-04T08:00', 'period': '2026/9'},
    '2': {'codes': ['BBB'], 'published': '2026-08-10T18:00', 'period': '2026/6'},
    '3': {'codes': ['BBB'], 'published': '2026-11-16T18:00', 'period': '2026/9'},
    '4': {'codes': ['BBB'], 'published': '2026-11-20T18:00', 'period': '2026/9'},   # correction of the same period
    '5': {'codes': ['CLUB'], 'published': '2026-08-10T19:00', 'period': '2025/12'},  # June-May fiscal year
}
NORMALIZED = {'AAA': '2026/9', 'BBB': '2026/6', 'CCC': '2026/9', 'CLUB': '2025/12'}


def test_statuses(reg):
    companies, counts = reg.summarize(NOTICES, UNIVERSE, NORMALIZED)
    assert companies['AAA']['status'] == 'current'
    assert companies['BBB']['status'] == 'pending' and companies['BBB']['kapLatest'] == '2026/9'
    assert companies['CCC']['status'] == 'no_notice'
    assert companies['DDD']['status'] == 'not_normalized'
    assert counts == {'current': 2, 'pending': 1, 'no_notice': 1, 'not_normalized': 1}


def test_first_publication_and_corrections(reg):
    companies, _ = reg.summarize(NOTICES, UNIVERSE, NORMALIZED)
    first, index, notices = companies['BBB']['periods']['2026/9']
    assert (first, index, notices) == ('2026-11-16T18:00', '3', 2)


def test_off_calendar_fiscal_year_is_flagged(reg):
    companies, _ = reg.summarize(NOTICES, UNIVERSE, NORMALIZED)
    assert companies['CLUB']['offCalendar'] is True
    assert companies['AAA']['offCalendar'] is False
