"""price-scale.py: the measured multiplier between Yahoo's adjusted closes and the traded closes (offline)."""
import json
import point_in_time as pit


def test_segments_find_a_rights_issue_yahoo_does_not_record(research):
    ps = research('price-scale')
    days = list(range(100, 120))
    traded = [10.0] * 10 + [6.4] * 10                 # ex-rights on day 110; Yahoo divided the older closes by 1.5625
    closes = [6.4] * 20
    assert ps.segments(days, traded, closes) == [[100, 1.5625], [110, 1.0]]
    closes[4] = 3.2                                    # one bad print starts nothing
    assert ps.segments(days, traded, closes) == [[100, 1.5625], [110, 1.0]]
    (start, m), = ps.segments(days, [0.35, 0.36] * 10, [0.352, 0.358] * 10)                 # rounding is no change
    assert start == 100 and abs(m - 1) < 0.01
    assert ps.segments(days, [10.0] * 20, [100.0] * 19 + [10.0]) == [[100, 0.1], [119, 1.0]]   # frozen, then official
    assert ps.segments(days, [10.0] * 20, [10.0] * 19 + [5.0]) == [[100, 1.0]]                 # unconfirmed on the last day
    assert ps.segments(days, [None] * 20, closes) is None


def test_due_reads_changed_shares_first(research):
    ps = research('price-scale')
    stored = {'A': {'to': 200, 'm': []}, 'B': {'to': 210, 'm': []}, 'C': {'to': 190, 'm': []}}
    steps = {'A': [[1, 5.0], [205, 9.0]], 'B': [[1, 5.0], [205, 9.0]], 'D': [[1, 5.0]], 'E': [[1, 5.0], [150, 6.0]]}
    assert ps.due(list('ABCDE'), stored, steps, {}, 100, roll=1) == ['A', 'E', 'C', 'D']      # D was never measured: last


def test_shares_use_the_measured_scale(tmp_path):
    sh, sp, sc = tmp_path / 's.json', tmp_path / 'p.json', tmp_path / 'm.json'
    sh.write_text(json.dumps({'steps': {'AAA': [[50, 100.0], [110, 200.0]]}}))
    sp.write_text(json.dumps({'companies': {'AAA': [[130, 2.0]]}}))              # recorded after the last measured day
    sc.write_text(json.dumps({'companies': {'AAA': {'to': 119, 'm': [[100, 1.5625], [110, 1.0]]}}}))
    s = pit.Shares(pit.Availability(pubs={}), sh, sp, scale=sc)
    assert s.value('AAA', 105) == 100 * 1.5625 * 2 and s.value('AAA', 112) == 400.0 and s.value('AAA', 131) == 200.0
    assert s.value('AAA', 60) == 100 * 1.5625 * 2                                # before the measurement: its first value
    assert pit.Shares(pit.Availability(pubs={}), sh, sp, scale=None).value('AAA', 105) == 200.0
