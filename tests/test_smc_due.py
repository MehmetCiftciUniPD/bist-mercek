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
