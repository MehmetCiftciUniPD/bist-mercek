"""run_plan.py: which duties a scheduled run takes (GitHub fires triggers late or not at all)."""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'research'))
import run_plan as rp  # noqa: E402


def at(text):
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


def write(data, name, doc):
    (data / name).write_text(json.dumps(doc))


def test_last_slot_respects_weekdays():
    # Tuesday 2026-12-08 13:28 UTC: Monday's 16:20, today's 02:23, last Saturday's 05:07
    now = at('2026-12-08T13:28:00')
    assert rp.last_slot(now, *rp.SLOTS['close']) == at('2026-12-07T16:20:00')
    assert rp.last_slot(now, *rp.SLOTS['night']) == at('2026-12-08T02:23:00')
    assert rp.last_slot(now, *rp.SLOTS['saturday']) == at('2026-12-05T05:07:00')
    assert rp.last_slot(at('2026-12-07T08:00:00'), *rp.SLOTS['close']) == at('2026-12-04T16:20:00')   # Monday morning


def test_a_missed_duty_is_taken_by_the_next_run(tmp_path):
    # the state of 2026-12-08: AI analyses last made on 12-05, everything else recent
    write(tmp_path, 'ai-analyses.meta.json', {'generatedAt': '2026-12-05T14:30+03:00'})
    write(tmp_path, 'smc-summary.json', {'generatedAt': '2026-12-08T08:26+03:00'})
    write(tmp_path, 'price-history.json', {'generatedAt': '2026-12-05T17:15+03:00'})
    write(tmp_path, 'health.json', {'generatedAt': '2026-12-08T16:49+03:00'})
    assert rp.plan('schedule', at('2026-12-08T15:00:00'), tmp_path) == ['night']
    assert rp.plan('schedule', at('2026-12-08T19:00:00'), tmp_path) == ['close', 'night']   # after today's 16:20
    assert rp.plan('workflow_dispatch', at('2026-12-08T15:00:00'), tmp_path) == sorted(rp.SLOTS)


def test_marks_win_over_products_and_stop_retries(tmp_path, monkeypatch):
    write(tmp_path, 'ai-analyses.meta.json', {'generatedAt': '2026-12-05T14:30+03:00'})
    now = at('2026-12-08T15:00:00')
    assert 'night' in rp.plan('schedule', now, tmp_path)
    rp.mark(['night', 'close', 'saturday', 'noon'], now, tmp_path)
    doc = json.loads((tmp_path / rp.FILE).read_text())
    assert doc['lastRun']['night'] == '2026-12-08T15:00:00+00:00' and doc['methodologyVersion'] == 'run-plan@1'
    # the AI step may have failed: not retried before the next 02:23
    assert rp.plan('schedule', at('2026-12-08T23:00:00'), tmp_path) == ['close']
    assert rp.plan('schedule', at('2026-12-09T02:30:00'), tmp_path) == ['close', 'night']
    rp.mark(['close'], at('2026-12-09T03:00:00'), tmp_path)        # other marks are kept
    assert json.loads((tmp_path / rp.FILE).read_text())['lastRun']['night'] == '2026-12-08T15:00:00+00:00'


def test_nothing_known_means_due(tmp_path):
    assert rp.plan('schedule', at('2026-12-08T15:00:00'), tmp_path) == sorted(rp.SLOTS)


def test_slots_match_the_workflow_triggers():
    text = (ROOT / '.github' / 'workflows' / 'analyses.yml').read_text()
    crons = set(re.findall(r"cron: '([^']+)'", text))
    for hour, minute, days in rp.SLOTS.values():
        dow = '*' if list(days) == list(range(7)) else ('1-5' if list(days) == list(range(5)) else '6')
        assert f'{minute} {hour} * * {dow}' in crons
    for duty in rp.SLOTS:
        assert f'needs.plan.outputs.{duty}' in text or duty == 'noon'


def test_the_latest_mark_wins(tmp_path):
    rp.mark(['night'], at('2026-12-07T03:00:00'), tmp_path)
    other = tmp_path / 'other.json'
    other.write_text(json.dumps({'lastRun': {'night': '2026-12-08T03:00:00+00:00'}}))
    now = at('2026-12-08T10:00:00')
    assert 'night' in rp.plan('schedule', now, tmp_path)
    assert 'night' not in rp.plan('schedule', now, tmp_path, [other])


def test_unmark_puts_the_close_back_after_a_failed_price_step(tmp_path):
    # 2026-12-14: the close run started 17:43 UTC, İş Yatırım timed out; the mark must not hide the missed close.
    write(tmp_path, 'smc-summary.json', {'generatedAt': '2026-12-14T20:50+03:00'})
    rp.mark(['saturday'], at('2026-12-12T08:26:00'), tmp_path)
    rp.mark(['night', 'noon'], at('2026-12-14T09:42:00'), tmp_path)
    rp.mark(['close'], at('2026-12-11T18:24:00'), tmp_path)          # Friday's close run
    rp.mark(['close'], at('2026-12-14T17:43:00'), tmp_path)          # today's, whose price step fails
    assert 'close' not in rp.plan('schedule', at('2026-12-14T19:47:00'), tmp_path)
    assert rp.unmark(['close'], at('2026-12-14T17:53:00'), tmp_path) == ['close']
    assert json.loads((tmp_path / 'run-plan.json').read_text())['lastRun']['close'] == '2026-12-11T18:24:00+00:00'
    assert json.loads((tmp_path / 'run-plan.json').read_text())['lastRun']['night'] == '2026-12-14T09:42:00+00:00'
    assert rp.plan('schedule', at('2026-12-14T19:47:00'), tmp_path) == ['close']    # the next extra trigger retries


def test_unmark_stops_after_the_retry_window(tmp_path):
    rp.mark(['close'], at('2026-12-11T18:24:00'), tmp_path)
    rp.mark(['close'], at('2026-12-14T17:43:00'), tmp_path)
    assert rp.unmark(['close'], at('2026-12-15T05:00:00'), tmp_path) == []           # 12 h 40 min after 16:20
    assert json.loads((tmp_path / 'run-plan.json').read_text())['lastRun']['close'] == '2026-12-14T17:43:00+00:00'
    assert rp.unmark(['close'], at('2026-12-14T17:53:00'), tmp_path / 'missing') == []   # no file: nothing to do


def test_unmark_command_line(tmp_path, capsys):
    rp.mark(['close'], at('2026-12-11T18:24:00'), tmp_path)
    rp.mark(['close'], at('2026-12-14T17:43:00'), tmp_path)
    rp.main(['unmark', 'close', '--now', '2026-12-14T17:53:00+00:00', '--data', str(tmp_path)])
    assert 'retry at the next trigger: close' in capsys.readouterr().out


def test_unmark_after_a_rerun_does_nothing(tmp_path):
    # "Re-run failed jobs" marks close twice for the same slot; putting back the first mark would not retry anything.
    rp.mark(['close'], at('2026-12-11T18:24:00'), tmp_path)
    rp.mark(['close'], at('2026-12-14T17:43:00'), tmp_path)
    rp.mark(['close'], at('2026-12-14T18:30:00'), tmp_path)
    assert rp.unmark(['close'], at('2026-12-14T18:40:00'), tmp_path) == []


def test_a_trigger_soon_after_the_table_changes_takes_the_close(tmp_path):
    # 2026-12-30: a trigger ran at 16:29 UTC, the slot was 16:40, and no other came for hours.
    rp.mark(['close', 'noon', 'night', 'saturday'], at('2026-12-30T09:37:00'), tmp_path)
    assert rp.plan('schedule', at('2026-12-30T16:29:00'), tmp_path) == ['close']
    assert rp.plan('schedule', at('2026-12-30T16:10:00'), tmp_path) == []
