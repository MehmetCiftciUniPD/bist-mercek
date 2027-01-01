"""close_run.py: the short run after the close waits for the day's real closes and never takes an old or unfinished price."""
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'research'))
import close_run as cr  # noqa: E402
import isyatirim  # noqa: E402
import live  # noqa: E402
import smc  # noqa: E402

TODAY = date(2026, 12, 30)
CODES = [f'S{i:03d}' for i in range(120)]
PREVIOUS = {'date': '2026-12-29', 'companies': [{'code': c, 'price': 100.0, 'marketCap': 5.0} for c in CODES]}
CLOSES = {c: 101.0 for c in CODES}


def at(hour, minute, day=30):
    return datetime(2026, 12, day, hour, minute, tzinfo=cr.ISTANBUL)


def quotes(when, price=101.0, codes=CODES):
    return {c: (price, when) for c in codes}


def service(price=101.0, answers=lambda code: True, day=TODAY):
    return lambda code, start, end: {'d': [(day - isyatirim.EPOCH).days], 'c': [price]} if answers(code) else {'d': [], 'c': []}


def test_due_only_on_a_weekday_evening_not_read_yet():
    assert cr.due(at(17, 0), {'date': '2026-12-29'}) and cr.due(at(19, 0), None)
    assert not cr.due(at(18, 40), {'date': '2026-12-30'})      # read already: the next trigger stops
    assert cr.due(at(12, 51), {'date': '2026-12-29'})          # the noon run has just ended: this one waits for the close
    assert not cr.due(at(10, 59), {'date': '2026-12-29'}) and not cr.due(at(20, 0), {'date': '2026-12-29'})
    assert not cr.due(at(18, 40, day=27), {'date': '2026-12-25'})   # Sunday
    assert not cr.due(at(17, 0).replace(year=2027, month=1, day=1), {'date': '2026-12-31'})      # Friday, New Year's Day


def test_two_jobs_share_the_wait_and_neither_reaches_six_hours():
    slept = []
    cr.sleep_to(cr.HALFWAY, lambda: at(12, 51), slept.append)
    cr.sleep_to(cr.HALFWAY, lambda: at(18, 0), slept.append)       # a late start does not wait
    assert slept == [(3 * 60 + 9) * 60]
    hours = lambda a, b: (datetime.combine(TODAY, b) - datetime.combine(TODAY, a)).total_seconds() / 3600
    assert hours(cr.OPEN_FROM, cr.HALFWAY) <= 5 and hours(cr.HALFWAY, cr.GIVE_UP) <= 4
    text = (ROOT / '.github/workflows/kapanis.yml').read_text()
    assert [int(m) for m in re.findall(r'timeout-minutes: (\d+)', text)][:2] == [330, 270]


def test_the_run_starts_when_another_one_on_main_ends():
    text = (ROOT / '.github/workflows/kapanis.yml').read_text()
    listened = re.search(r"workflows: \[(.+)\]", text).group(1)
    names = [re.search(r'^name: (.+)$', (ROOT / '.github/workflows' / f).read_text(), re.M).group(1) for f in ('analyses.yml', 'tests.yml')]
    assert listened == ', '.join(f"'{n}'" for n in names) and 'branches: [main]' in text      # a renamed workflow would never start it
    assert text.count('ref: main') == text.count('actions/checkout@')                      # never the code of the run that started it


def test_closes_need_todays_last_trades():
    assert cr.of_today(quotes(at(18, 9)), PREVIOUS, TODAY) == CLOSES
    assert cr.of_today(quotes(at(17, 40)), PREVIOUS, TODAY) is None              # Yahoo is still behind: no closing price yet
    assert cr.of_today(quotes(at(18, 9, day=29)), PREVIOUS, TODAY) is None       # a holiday: yesterday's trades
    assert cr.of_today(quotes(at(18, 9), codes=CODES[:50]), PREVIOUS, TODAY) is None
    # A share without a trade today, or on another scale (a split), waits; one whose last trade was at 17:20 has its close.
    mixed = {**quotes(at(18, 9)), 'S000': (101.0, at(18, 9, day=26)), 'S001': (50.0, at(18, 9)), 'S002': (101.0, at(17, 20))}
    got = cr.of_today(mixed, PREVIOUS, TODAY)
    assert 'S000' not in got and 'S001' not in got and got['S002'] == 101.0


def test_the_official_service_must_not_disagree():
    read = lambda codes: quotes(at(18, 9))
    assert cr.ready(at(18, 35), PREVIOUS, read, service()) == CLOSES
    assert cr.ready(at(18, 50), PREVIOUS, read, service(price=100.9)) is None
    silent = service(answers=lambda c: False)
    assert cr.ready(at(18, 35), PREVIOUS, read, silent) is None                  # asked again
    assert cr.ready(at(18, 46), PREVIOUS, read, silent) == CLOSES                # its silence holds the run back until 18:45 only
    assert cr.ready(at(18, 35), PREVIOUS, read, service(day=date(2026, 12, 29))) is None

    def down(code, start, end):
        raise TimeoutError('kesildi')
    assert cr.official(CLOSES, TODAY, down) == (0, 0)


def test_quotes_reads_tl_prices_only():
    def read(symbols):
        return [{'symbol': f'{c}.IS', 'response': [{'meta': {'currency': 'TRY' if c != 'S001' else 'USD', 'regularMarketPrice': 7.129,
                                                             'regularMarketTime': int(at(18, 5).timestamp())}}]} for c in symbols]
    got = cr.quotes(CODES[:live.BATCH + 3], read, lambda s: None)
    assert len(got) == live.BATCH + 2 and 'S001' not in got and got['S000'] == (7.129, at(18, 5))


def run(start, look):
    t = {'now': start}

    def sleep(s):
        t['now'] += timedelta(seconds=s)
    return cr.wait(PREVIOUS, lambda: t['now'], sleep, look), t['now']


def test_waits_for_the_close_then_stops_asking():
    asked = []

    def look(now, previous):
        asked.append(now)
        return CLOSES if now >= at(18, 40) else None
    closes, end = run(at(17, 5), look)
    assert closes == CLOSES and asked[0] == at(18, 32) and at(18, 40) <= end < at(18, 44)
    closes, end = run(at(18, 50), lambda now, previous: None)
    assert closes is None and end >= at(19, 50)


def test_the_readings_take_the_written_closes(tmp_path, monkeypatch):
    (tmp_path / 'market-latest.json').write_text(json.dumps(PREVIOUS))
    monkeypatch.delenv('MERCEK_CLOSES', raising=False)
    assert cr.market(tmp_path)['date'] == '2026-12-29'
    monkeypatch.setenv('MERCEK_CLOSES', str(tmp_path / 'closes.json'))
    cr.write({c: 101.0 for c in CODES[1:]}, TODAY, PREVIOUS)
    doc = cr.market(tmp_path)
    assert doc['date'] == '2026-12-30' and doc['companies'][0] == {'code': 'S000', 'price': None, 'marketCap': 5.0}


def test_the_full_run_does_not_go_back_to_an_older_table(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv('MERCEK_CLOSES', raising=False)
    monkeypatch.setattr(smc, 'DATA', tmp_path)
    (tmp_path / 'market-latest.json').write_text(json.dumps(PREVIOUS))
    (tmp_path / 'smc-summary.json').write_text('{"date": "2026-12-30"}')
    smc.main()                      # would fail on the missing universe file if it went on
    assert '2026-12-30 kapanışına ait' in capsys.readouterr().out


def test_a_second_run_of_the_same_session_keeps_a_reading_yahoo_withdrew(tmp_path, monkeypatch):
    for name, doc in {'market-latest.json': {'date': '2026-12-30', 'companies': [{'code': c, 'price': 1.0} for c in 'ABC']},
                      'kap-universe.json': {'companies': [{'codes': [c]} for c in 'ABC']},
                      'smc-summary.json': {'date': '2026-12-30', 'companies': {'A': {'trend': 1}, 'B': {'trend': 1}, 'C': {'trend': 1}}}}.items():
        (tmp_path / name).write_text(json.dumps(doc))
    (tmp_path / 'smc').mkdir()
    for c in 'AB':
        (tmp_path / 'smc' / f'{c}.json').write_text('{}')
    monkeypatch.setattr(smc, 'DATA', tmp_path)
    monkeypatch.setattr(smc, 'OUT', tmp_path / 'smc')
    monkeypatch.setattr(smc.price_checks, 'daily_moves', dict)
    monkeypatch.delenv('MERCEK_CLOSES', raising=False)
    monkeypatch.setattr(smc, 'run', lambda code, *a: (code, None, 'Son günlük kapanış İş Yatırım ile tutmuyor' if code == 'B' else smc.STALE))
    smc.main()
    out = json.loads((tmp_path / 'smc-summary.json').read_text())
    assert out['companies'] == {'A': {'trend': 1}} and sorted(out['gaps']) == ['B', 'C']     # wrong close; no file to show
    assert (tmp_path / 'smc' / 'A.json').exists() and not (tmp_path / 'smc' / 'B.json').exists()


def test_the_workflow_starts_before_the_close_and_shares_the_queue():
    text = (ROOT / '.github' / 'workflows' / 'kapanis.yml').read_text()
    crons = re.findall(r"cron: '(\d+) (\d+) \* \* (\S+)'", text)
    assert crons
    for minute, hour, days in crons:
        assert days == '1-5' and cr.OPEN_FROM <= (datetime(2026, 1, 1, int(hour), int(minute)) + timedelta(hours=3)).time() < cr.GIVE_UP
    assert 'group: analyses' in text      # never beside a full run: both push main and publish
    assert "steps.tests.outcome == 'success'" in text and 'publish-site.sh' in text
    assert text.count('MERCEK_CLOSES: /tmp/mercek-closes.json') == 2
