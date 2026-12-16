"""MADP forecast ledger (madp-ledger@2): entries are frozen once, outcomes filled once, never backfilled."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'research'))
import madp_ledger as L

P, B = [.2, .3, .5], [1/3, 1/3, 1/3]


def ledger(kind='stock-BIST'):
    led = L.Ledger(kind)
    led.start('madp@4', 'abc', '2026-12-16T19:00:00+00:00')
    return led


def add(led, day, code, p=P, band=.01):
    return led.record(day, code, [band] * 5, [p] * 5, [B] * 5)


def outcomes(led, day, code):
    return led.days[day][code][L.FROZEN:]


class TestLedger(unittest.TestCase):
    def test_window_runs_from_close_to_next_close(self):
        friday = '2026-12-18'
        utc = lambda *a: datetime(*a, tzinfo=timezone.utc)
        # BIST closes 18:10 Istanbul (15:10 UTC); Friday's window runs to Monday's close.
        self.assertFalse(L.window_open(friday, 'BIST', utc(2026, 12, 18, 15, 9)))
        self.assertTrue(L.window_open(friday, 'BIST', utc(2026, 12, 18, 15, 10)))
        self.assertTrue(L.window_open(friday, 'BIST', utc(2026, 12, 21, 15, 9)))
        self.assertFalse(L.window_open(friday, 'BIST', utc(2026, 12, 21, 15, 10)))
        # New York 16:00 is 21:00 UTC in December.
        self.assertTrue(L.window_open('2026-12-15', 'ABD', utc(2026, 12, 16, 20, 59)))
        self.assertFalse(L.window_open('2026-12-15', 'ABD', utc(2026, 12, 17, 2, 0)))

    def test_record_never_overwrites_and_packs_per_thousand(self):
        led = ledger()
        self.assertTrue(add(led, '2026-12-16', 'THYAO'))
        self.assertFalse(add(led, '2026-12-16', 'THYAO', p=[.9, .05, .05]))
        row = led.days['2026-12-16']['THYAO']
        self.assertEqual(len(row), L.FROZEN + 5)
        self.assertEqual(row[1:3], [10000, 10000])
        self.assertEqual(row[6:8], [200, 500])
        self.assertEqual(led.probs(row, 0).round(3).tolist(), [.2, .3, .5])
        self.assertEqual(led.probs(row, 4, base=True).round(3).tolist(), [.333, .334, .333])

    def test_settle_waits_for_confirmation_and_freezes(self):
        led = ledger()
        add(led, '2026-12-01', 'X', band=.05)
        dates = [f'2026-12-{d:02d}' for d in range(1, 10)]
        closes = [100, 110, 105, 90, 90, 90, 90, 90, 90]
        n = 6                                         # one bar after the horizon: not confirmed yet
        lookup = lambda c: (dates[:n], closes[:n])
        self.assertEqual(led.settle(lookup, '2026-12-09'), 0)
        n = 9                                         # CONFIRM = 5 bars after 1 and 3 bars
        self.assertEqual(led.settle(lookup, '2026-12-09'), 2)
        self.assertEqual(outcomes(led, '2026-12-01', 'X'), [2, 0, None, None, None])
        closes[1] = 50                                # a later revision never changes a filled outcome
        led.settle(lookup, '2026-12-09')
        self.assertEqual(outcomes(led, '2026-12-01', 'X')[0], 2)

    def test_jumps_and_lost_series_are_void_not_dropped(self):
        led = ledger()
        add(led, '2026-12-01', 'X', band=.05)
        dates = [f'2026-12-{d:02d}' for d in range(1, 12)]
        closes = [100, 50] + [50] * 9                 # an unadjusted 2:1 split
        led.settle(lambda c: (dates, closes), '2026-12-11')
        self.assertEqual(outcomes(led, '2026-12-01', 'X'), [-1, -1, -1, None, None])
        gone = ledger()
        add(gone, '2026-12-01', 'X')
        self.assertEqual(gone.settle(lambda c: None, '2026-12-20'), 0)
        gone.settle(lambda c: None, '2027-01-06')     # 36 days: past 1.5h + 30 for 1 and 3 days
        self.assertEqual(outcomes(gone, '2026-12-01', 'X')[:3], [-2, -2, None])
        s = L.summary(gone)
        self.assertEqual((s['horizons'][0]['void'], s['horizons'][0]['n']), (1, 0))

    def test_save_only_extends_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'ledger'
            led = ledger()
            add(led, '2026-11-30', 'A')
            add(led, '2026-12-01', 'A')
            add(led, '2026-12-01', 'B')
            L.save(folder, led)
            self.assertEqual(sorted(p.name for p in Path(tmp).rglob('*')),
                             ['ledger', 'stock-BIST-2026-11.json', 'stock-BIST-2026-12.json'])
            again = L.load(folder, 'stock-BIST')
            self.assertEqual((again.days, again.runs), (led.days, led.runs))
            doc = json.loads((folder / 'stock-BIST-2026-12.json').read_text())
            self.assertEqual((doc['version'], doc['total']), (L.VERSION, 3))
            changed = L.load(folder, 'stock-BIST')
            changed.days['2026-12-01']['A'][6] = 1
            with self.assertRaises(ValueError):
                L.save(folder, changed)
            dropped = L.load(folder, 'stock-BIST')
            del dropped.days['2026-11-30']
            with self.assertRaises(ValueError):
                L.save(folder, dropped)
            runs = L.load(folder, 'stock-BIST')
            runs.runs[0][0] = 'madp@9'
            with self.assertRaises(ValueError):
                L.save(folder, runs)
            filled = L.load(folder, 'stock-BIST')
            filled.days['2026-12-01']['A'][L.FROZEN] = 1
            L.save(folder, filled)
            refilled = L.load(folder, 'stock-BIST')
            refilled.days['2026-12-01']['A'][L.FROZEN] = 2
            with self.assertRaises(ValueError):
                L.save(folder, refilled)

    def test_lost_ledger_month_or_count_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            led = ledger()
            for day in ('2026-10-01', '2026-11-02', '2026-12-01'):
                add(led, day, 'A')
            L.save(tmp, led)
            self.assertEqual(L.open_ledger(tmp, 'stock-BIST', 3).count(), 3)
            with self.assertRaises(SystemExit):
                L.open_ledger(tmp, 'stock-BIST', 4)
            with self.assertRaises(SystemExit):
                L.open_ledger(Path(tmp) / 'missing', 'stock-BIST', 1)
            self.assertEqual(L.open_ledger(Path(tmp) / 'missing', 'stock-BIST', None).count(), 0)
            (Path(tmp) / 'stock-BIST-2026-11.json').unlink()
            with self.assertRaises(ValueError):
                L.load(tmp, 'stock-BIST')

    def test_halted_stock_is_void_and_a_partial_save_still_loads(self):
        led = ledger()
        add(led, '2026-12-01', 'X')
        dates = [f'2026-12-{d:02d}' for d in range(1, 4)]   # still listed, no bars since
        led.settle(lambda c: (dates, [100, 101, 102]), '2027-01-06')
        self.assertEqual(outcomes(led, '2026-12-01', 'X')[:3], [-2, -2, None])
        with tempfile.TemporaryDirectory() as tmp:
            led = ledger()
            add(led, '2026-11-02', 'A')
            add(led, '2026-12-01', 'A')
            L.save(tmp, led)
            # A run stopped after the November file: its runs table is one run longer than December's.
            f = Path(tmp) / 'stock-BIST-2026-11.json'
            doc = json.loads(f.read_text())
            doc['runs'].append(['madp@4', 'def', '2026-12-02T19:00:00+00:00'])
            f.write_text(json.dumps(doc))
            self.assertEqual(len(L.load(tmp, 'stock-BIST').runs), 2)
            doc['runs'][0][1] = 'zzz'
            f.write_text(json.dumps(doc))
            with self.assertRaises(ValueError):
                L.load(tmp, 'stock-BIST')

    def test_kinds_and_legacy_files_stay_apart(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'stock-2026-12.json').write_text('{"version":"madp-ledger@1"}')
            a, b = ledger('stock-BIST'), ledger('stock-ABD')
            add(a, '2026-12-01', 'A')
            add(b, '2026-12-01', 'NVDA')
            L.save(tmp, a)
            L.save(tmp, b)
            self.assertEqual(L.load(tmp, 'stock-BIST').count(), 1)
            self.assertEqual(list(L.load(tmp, 'stock-ABD').days['2026-12-01']), ['NVDA'])

    def test_misfiled_date_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            led = ledger('panel-BIST')
            add(led, '2026-12-01', 'A')
            L.save(tmp, led)
            (Path(tmp) / 'panel-BIST-2026-12.json').rename(Path(tmp) / 'panel-BIST-2026-11.json')
            with self.assertRaises(ValueError):
                L.load(tmp, 'panel-BIST')

    def test_summary_scores_against_base_and_waits_for_dates(self):
        led = ledger()
        for i in range(70):
            day = f'2026-{1 + i // 28:02d}-{1 + i % 28:02d}'
            add(led, day, 'A', p=[.1, .2, .7])
            led.days[day]['A'][L.FROZEN:] = [2 if i % 3 else 0] * 5
        add(led, '2026-12-31', 'B')
        s = L.summary(led)
        first = s['horizons'][0]
        self.assertEqual((first['n'], first['days'], first['pending']), (70, 70, 1))
        self.assertAlmostEqual(first['brier'][0], 2/3, places=2)   # base stored per thousand
        self.assertGreater(first['brier'][0], first['brier'][1])
        self.assertIsNotNone(first['t'])
        self.assertEqual(s['count'], 71)
        empty = L.summary(ledger('stock-ABD'))
        both = L.adjust({'stock-BIST': s, 'stock-ABD': empty})
        self.assertIsNotNone(both['stock-BIST']['horizons'][0]['q'])
        self.assertIsNone(both['stock-ABD']['horizons'][0]['q'])


if __name__ == '__main__':
    unittest.main()
