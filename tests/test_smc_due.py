"""Catch-up of the Smart Money reading when GitHub skipped the after-close run."""
import json

import pytest


@pytest.fixture(scope='module')
def smc_due(research):
    return research('smc_due')


def write(path, name, doc):
    (path / name).write_text(json.dumps(doc))


def test_reading_a_session_behind_is_due(smc_due, tmp_path):
    write(tmp_path, 'market-latest.json', {'date': '2026-12-05'})
    write(tmp_path, 'smc-summary.json', {'date': '2026-12-04'})
    assert smc_due.due(tmp_path)


def test_current_reading_is_not_due(smc_due, tmp_path):
    write(tmp_path, 'market-latest.json', {'date': '2026-12-05'})
    write(tmp_path, 'smc-summary.json', {'date': '2026-12-05'})
    assert not smc_due.due(tmp_path)


def test_missing_reading_is_due_but_missing_closes_are_not(smc_due, tmp_path):
    write(tmp_path, 'market-latest.json', {'date': '2026-12-05'})
    assert smc_due.due(tmp_path)
    (tmp_path / 'market-latest.json').unlink()
    write(tmp_path, 'smc-summary.json', {'date': '2026-12-04'})
    assert not smc_due.due(tmp_path)


def summary(date, companies, gaps):
    return {'date': date, 'companies': {f'C{i}': {} for i in range(companies)},
            'gaps': {f'G{i}': reason for i, reason in enumerate(gaps)}}


def test_current_reading_mostly_waiting_for_yahoo_is_due(smc_due, tmp_path):
    # 2026-12-07: dated by the latest close, but Yahoo had no bar for it yet
    write(tmp_path, 'market-latest.json', {'date': '2026-12-07'})
    write(tmp_path, 'smc-summary.json', summary('2026-12-07', 254, ["Yahoo'da son seansın çubuğu yok"] * 353))
    assert smc_due.due(tmp_path)
    # a few transient gaps, or gaps on purpose, do not repeat the run
    write(tmp_path, 'smc-summary.json', summary('2026-12-07', 590, ['Son günlük kapanış İş Yatırım ile tutmuyor'] * 15))
    assert not smc_due.due(tmp_path)
    write(tmp_path, 'smc-summary.json', summary('2026-12-07', 400, ['Yeterli günlük veri yok'] * 200))
    assert not smc_due.due(tmp_path)


def test_current_reading_whose_files_did_not_reach_the_site_is_due(smc_due, tmp_path):
    # 2026-12-18: the summary was committed, the publish failed, the site kept the 17th's files
    write(tmp_path, 'market-latest.json', {'date': '2026-12-18'})
    write(tmp_path, 'smc-summary.json', summary('2026-12-18', 598, []))
    d18 = smc_due.day('2026-12-18')
    assert smc_due.due(tmp_path, published=lambda code: d18 - 1)
    assert not smc_due.due(tmp_path, published=lambda code: d18)
    assert not smc_due.due(tmp_path, published=lambda code: None), 'unknown files: no repeat'
    assert not smc_due.due(tmp_path), 'live site not readable: summary only'
    # a few shares behind (kept on purpose) do not repeat the run
    behind = {f'C{i}' for i in range(0, 598, 60)}
    assert not smc_due.due(tmp_path, published=lambda code: d18 - 1 if code in behind else d18)


def test_sample_is_spread_over_the_shares(smc_due):
    seen = []
    smc_due.published_behind(summary('2026-12-18', 598, []), lambda code: seen.append(code))
    assert len(seen) == smc_due.SAMPLE and len(set(seen)) == smc_due.SAMPLE
    assert not smc_due.published_behind({'date': '2026-12-18', 'companies': {}}, lambda code: 0)
