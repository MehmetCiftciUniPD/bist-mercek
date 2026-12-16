"""MADP forecast ledger: entries are frozen once, outcomes filled once, never backfilled."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'research'))
import madp_ledger as L

H = (1, 3, 5, 10, 20)


def row(market='BIST', p=(.2, .3, .5), b=(1/3, 1/3, 1/3), band=.01):
    return L.entry(market, 'madp@3', 'abc', '2026-12-16T19:00:00+00:00', [band]*5, [p]*5, [b]*5)


class TestLedger(unittest.TestCase):
    def test_window_closes_at_next_session_close(self):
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

    def test_record_never_overwrites(self):
        db = {}
        self.assertTrue(L.record(db, '2026-12-16', 'THYAO', row()))
        self.assertFalse(L.record(db, '2026-12-16', 'THYAO', row(p=(.9, .05, .05))))
        self.assertEqual(db['2026-12-16']['THYAO']['p'][0], [200, 300, 500])

    def test_settle_uses_traded_bars_and_frozen_band(self):
        db = {'2026-12-01': {'X': row(band=.05)}}
        dates = [f'2026-12-{d:02d}' for d in range(1, 10)]
        closes = [100, 110, 105, 90, 90, 90, 90, 90, 90]
        lookup = lambda c: (dates, closes[:n])
        n = 6                                         # one bar after the horizon: not confirmed yet
        self.assertEqual(L.settle(db, lookup, H, '2026-12-09'), 0)
        n = 9                                         # CONFIRM = 5 bars after 1 and 3 bars
        self.assertEqual(L.settle(db, lookup, H, '2026-12-09'), 2)
        e = db['2026-12-01']['X']
        self.assertEqual(e['y'][:3], [2, 0, None])   # 1 bar +9.5% up, 3 bars -10.5% down, 5 bars not confirmed
        self.assertAlmostEqual(e['r'][0], 0.09531, places=5)
        closes[1] = 50                                # a later revision never changes a filled outcome
        L.settle(db, lookup, H, '2026-12-09')
        self.assertEqual(e['y'][0], 2)

    def test_jumps_and_lost_series_are_void_not_dropped(self):
        db = {'2026-12-01': {'X': row(band=.05)}}
        dates = [f'2026-12-{d:02d}' for d in range(1, 12)]
        closes = [100, 50] + [50] * 9                 # an unadjusted 2:1 split
        L.settle(db, lambda c: (dates, closes), H, '2026-12-11')
        e = db['2026-12-01']['X']
        self.assertEqual((e['y'], e['x'], e['r'][0]), ([-1, -1, -1, None, None], ['jump'] * 3 + [None] * 2, None))
        gone = {'2026-12-01': {'X': row()}}
        self.assertEqual(L.settle(gone, lambda c: None, H, '2026-12-20'), 0)
        L.settle(gone, lambda c: None, H, '2027-01-06')     # 36 days: past 1.5h + 30 for 1 and 3 days
        self.assertEqual(gone['2026-12-01']['X']['x'][:3], ['missing', 'missing', None])
        s = L.summary(gone, H)
        self.assertEqual((s['markets']['BIST'][0]['void'], s['markets']['BIST'][0]['n']), (1, 0))

    def test_save_only_extends_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = {'2026-11-30': {'A': row()}, '2026-12-01': {'A': row(), 'B': row('ABD')}}
            folder = Path(tmp) / 'ledger'
            L.save(folder, 'stock', db)
            self.assertEqual(sorted(p.name for p in Path(tmp).rglob('*')), ['ledger', 'stock-2026-11.json', 'stock-2026-12.json'])
            tmp = folder
            self.assertEqual(L.load(tmp, 'stock'), db)
            self.assertEqual(json.loads((Path(tmp) / 'stock-2026-12.json').read_text())['version'], L.VERSION)
            changed = json.loads(json.dumps(db))
            changed['2026-12-01']['A']['p'][0] = [1, 1, 998]
            with self.assertRaises(ValueError):
                L.save(tmp, 'stock', changed)
            dropped = json.loads(json.dumps(db))
            del dropped['2026-11-30']
            with self.assertRaises(ValueError):
                L.save(tmp, 'stock', dropped)
            filled = json.loads(json.dumps(db))
            filled['2026-12-01']['A']['y'][0] = 1
            L.save(tmp, 'stock', filled)
            refilled = json.loads(json.dumps(filled))
            refilled['2026-12-01']['A']['y'][0] = 2
            with self.assertRaises(ValueError):
                L.save(tmp, 'stock', refilled)

    def test_lost_ledger_is_not_restarted(self):
        with tempfile.TemporaryDirectory() as tmp:
            L.save(tmp, 'stock', {'2026-12-01': {'A': row()}})
            self.assertEqual(L.count(L.open_db(tmp, 'stock', {'ledger': {'count': 1}})), 1)
            with self.assertRaises(SystemExit):
                L.open_db(tmp, 'stock', {'ledger': {'count': 2}})
            with self.assertRaises(SystemExit):
                L.open_db(Path(tmp) / 'missing', 'stock', {'ledger': {'count': 1}})
            self.assertEqual(L.open_db(Path(tmp) / 'missing', 'stock', {}), {})

    def test_lost_month_and_broken_count_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            L.save(tmp, 'stock', {'2026-10-01': {'A': row()}, '2026-11-02': {'A': row()}, '2026-12-01': {'A': row()}})
            self.assertEqual(json.loads((Path(tmp) / 'stock-2026-12.json').read_text())['total'], 3)
            (Path(tmp) / 'stock-2026-11.json').unlink()
            with self.assertRaises(ValueError):
                L.load(tmp, 'stock')

    def test_misfiled_date_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            L.save(tmp, 'panel', {'2026-12-01': {'A': row()}})
            f = Path(tmp) / 'panel-2026-12.json'
            f.rename(Path(tmp) / 'panel-2026-11.json')
            with self.assertRaises(ValueError):
                L.load(tmp, 'panel')

    def test_summary_scores_against_base_and_waits_for_dates(self):
        db = {}
        for i in range(70):
            day = f'2026-{1 + i // 28:02d}-{1 + i % 28:02d}'
            e = row(p=(.1, .2, .7))
            e['y'] = [2 if i % 3 else 0] * 5
            db[day] = {'A': e}
        db['2026-12-31'] = {'A': row(market='ABD')}
        s = L.summary(db, H)
        bist = s['markets']['BIST'][0]
        self.assertEqual((bist['n'], bist['days'], bist['pending']), (70, 70, 0))
        self.assertAlmostEqual(bist['brier'][0], 2/3)
        self.assertGreater(bist['brier'][0], bist['brier'][1])
        self.assertIsNotNone(bist['t'])
        abd = s['markets']['ABD'][0]
        self.assertEqual((abd['n'], abd['pending'], abd['brier'], abd['t']), (0, 1, None, None))
        self.assertEqual(s['count'], 71)
        self.assertIsNotNone(bist['q'])
        self.assertIsNone(abd['q'])


if __name__ == '__main__':
    unittest.main()
