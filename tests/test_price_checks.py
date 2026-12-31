"""Price checks: moves beyond the daily limit are classified; flagged series start after the jump."""
import price_checks as pc


def market(n_other=100, days=range(1, 11)):
    """Enough other shares trading every day for each day to count as a market day."""
    return {f'X{i}': {'d': list(days), 'c': [10.0] * len(days)} for i in range(n_other)}


def test_classification():
    s = market()
    s['GAP'] = {'d': [1, 2, 5, 6], 'c': [10, 10, 13, 13]}            # skipped market days 3-4: multi-day move
    s['SPL'] = {'d': list(range(1, 11)), 'c': [10] * 5 + [6] * 5, 'splits': [[6, 2.0]]}
    s['CAP'] = {'d': list(range(1, 11)), 'c': [10] * 5 + [5] * 5}
    s['BIG'] = {'d': list(range(1, 11)), 'c': [10] * 5 + [3] * 5}     # -70%, no explanation
    s['STL'] = {'d': list(range(1, 11)), 'c': [10] * 5 + [11.8] * 5}  # +18%: fits two limit days
    events = {'1': {'kind': 'capital', 'codes': ['CAP'], 'date': '1970-01-02T10:00'}}   # day 1
    out = pc.classify(s, events)
    kinds = {c: [x['kind'] for x in v] for c, v in out.items()}
    assert kinds == {'GAP': ['gap'], 'SPL': ['split_day'], 'CAP': ['capital_event'], 'BIG': ['unexplained'], 'STL': ['stale']}
    assert pc.flagged(out) == {'SPL': 6, 'CAP': 6, 'BIG': 6}


def test_moves_within_the_limit_are_ignored():
    s = market()
    s['OK'] = {'d': list(range(1, 11)), 'c': [10, 11, 12.1, 10.9, 10, 10, 10, 10, 10, 10]}
    assert 'OK' not in pc.classify(s, {})


def test_ex_dividend_day_limit_applies_to_the_reference_price():
    """On an ex-dividend day the base is the previous close minus the dividend: 10.00 - 0.50 = 9.50,
    so 8.60 is -9.5% (inside the limit) although the close-to-close move is -14%."""
    s = market()
    s['DIV'] = {'d': list(range(1, 11)), 'c': [10] * 5 + [8.6] * 5, 'divs': [[6, 0.5]]}
    s['PAY'] = {'d': list(range(1, 11)), 'c': [10] * 5 + [8.6] * 5, 'divs': [[4, 0.5]]}   # dividend paid the day before
    out = pc.classify(s, {})
    assert 'DIV' not in out
    assert [x['kind'] for x in out['PAY']] == ['stale']


def test_trim_starts_after_the_last_flag_and_keeps_others():
    s = {'A': {'d': [1, 2, 3, 4], 'c': [10, 10, 3, 3], 'v': [5, 5, 5, 5], 'splits': []},
         'B': {'d': [1, 2], 'c': [1, 2]}}
    t = pc.trim(s, {'A': 3})
    assert t['A']['d'] == [3, 4] and t['A']['c'] == [3, 3] and t['A']['v'] == [5, 5]
    assert t['A']['splits'] == [] and t['B'] is s['B']
    assert pc.trim(s, {'A': 99})['A']['d'] == []        # flagged after the end: nothing usable


def test_a_bridged_flag_keeps_the_earlier_history():
    # The flagged week was bridged (price_checks.bridge: Yahoo's scale error, fixed by the official close), so
    # the series starts at its first point again instead of at the flag (A12).
    s = {'A': {'d': [1, 2, 3, 4], 'c': [10, 10, 10, 10], 'brg': [[3, 0.9]]},
         'B': {'d': [1, 2, 3, 4], 'c': [10, 3, 3, 3]}}        # a real break, not bridged
    t = pc.trim(s, {'A': 3, 'B': 2})
    assert t['A'] is s['A'] and t['A']['d'] == [1, 2, 3, 4]
    assert t['B']['d'] == [2, 3, 4]                         # cut at the flag day, as before
    # An older flag that is not bridged still cuts the series, whatever the last one is (FENER, HEKTS).
    s3 = {'A': {'d': [1, 2, 3, 4], 'c': [25, 10, 10, 10], 'brg': [[4, 0.9]]}}
    assert pc.trim(s3, {'A': [2, 4]})['A']['d'] == [2, 3, 4]
    assert pc.trim(s3, {'A': [4]})['A'] is s3['A']
    # A bridge in another week does not rescue a different flag.
    s2 = {'A': {'d': [1, 2, 3, 4], 'c': [10, 10, 10, 10], 'brg': [[4, 0.9]]}}
    assert pc.trim(s2, {'A': 3})['A']['d'] == [3, 4]


def test_weekly_break_needs_the_same_jump_in_the_weekly_series():
    weekly = {'d': [7, 14, 21, 28], 'c': [10.0, 10.0, 4.0, 4.2]}
    moves = [{'d': 17, 'r': -0.6, 'kind': 'unexplained'}, {'d': 3, 'r': 0.5, 'kind': 'split_day'}, {'d': 25, 'r': -0.3, 'kind': 'stale'}]
    assert pc.weekly_break(weekly, moves) == {'d': 21, 'r': -0.6, 'k': 'unexplained'}
    # The weekly source is already adjusted (no jump): no break.
    assert pc.weekly_break({'d': [7, 14, 21, 28], 'c': [10.0, 10.0, 9.8, 10.1]}, moves) is None
    # Opposite sign or a move before the first weekly close does not count; stale moves are not flags.
    assert pc.weekly_break({'d': [7, 14, 21], 'c': [10.0, 10.0, 16.0]}, moves[:1]) is None
    assert pc.weekly_break(weekly, moves[2:]) is None
    assert pc.weekly_break({'d': [], 'c': []}, moves) is None
    # The newest confirmed flag wins: an older confirmed jump is ignored when a newer one shows.
    two = {'d': [7, 14, 21, 28], 'c': [10.0, 20.0, 20.0, 8.0]}
    assert pc.weekly_break(two, [{'d': 10, 'r': 0.9, 'kind': 'split_day'}, {'d': 26, 'r': -0.6, 'kind': 'capital_event'}])['d'] == 28


def test_adjusted_splits_skip_the_ones_the_series_still_jumps_at():
    weekly = {'d': [7, 14, 21, 28, 35], 'c': [30.0, 30.0, 10.0, 10.0, 10.5]}
    breaks = pc.weekly_breaks(weekly, [{'d': 19, 'r': -0.66, 'kind': 'split_day'}])
    assert breaks == [{'d': 21, 'r': -0.6667, 'k': 'split_day'}]
    # The split on day 19 is not adjusted in the series (it jumps there); the one on day 33 is.
    assert pc.adjusted_splits(weekly, [[19, 3.0], [33, 2.0], [40, 1.0]], breaks) == [[33, 2.0]]
    assert pc.adjusted_splits(weekly, None, []) == []
    # weekly_breaks lists every confirmed break, newest first; weekly_break is the newest.
    two = {'d': [7, 14, 21, 28], 'c': [10.0, 20.0, 20.0, 8.0]}
    moves = [{'d': 10, 'r': 0.9, 'kind': 'split_day'}, {'d': 26, 'r': -0.6, 'kind': 'capital_event'}]
    assert [b['d'] for b in pc.weekly_breaks(two, moves)] == [28, 14]
    assert pc.weekly_break(two, moves)['d'] == 28


def test_isyatirim_cross_check_names_the_cause():
    """A flagged move gets a second opinion from İş Yatırım's official series: a share-count change is a
    capital event, a raw close inside the limit is a Yahoo bad print, and a move İş Yatırım shows too
    with no count change stays unexplained."""
    moves = {'AAA': [{'d': 10, 'r': 1.0124, 'kind': 'unexplained'}],     # Yahoo +101%, İş Yatırım +2.24%
             'BBB': [{'d': 10, 'r': 3.1933, 'kind': 'unexplained'}],     # reverse split: count x0.201
             'CCC': [{'d': 10, 'r': -0.6, 'kind': 'unexplained'}],       # real move, count unchanged
             'DDD': [{'d': 10, 'r': -0.6, 'kind': 'unexplained'}],       # no İş Yatırım data
             'EEE': [{'d': 10, 'r': -0.18, 'kind': 'stale'}]}            # not flagged: not looked up
    hist = {'AAA': {'d': [9, 10], 'c': [16.95, 17.33], 'a': [16.95, 17.33], 'cap': [30e6, 30e6]},
            'BBB': {'d': [9, 10], 'c': [4.45, 18.66], 'a': [4.45, 18.66], 'cap': [3774776170.0, 758500000.0]},
            'CCC': {'d': [9, 10], 'c': [10.0, 4.0], 'a': [10.0, 4.0], 'cap': [100e6, 100e6]}}
    asked = []

    def history(code, start, end):
        asked.append(code)
        return hist.get(code)

    out, checked = pc.cross_check(moves, history=history)
    assert out['AAA'][0]['kind'] == 'source_error' and out['AAA'][0]['isy'] == 0.0224
    assert out['BBB'][0]['kind'] == 'capital_event' and out['BBB'][0]['cap'] == 0.2009
    assert out['CCC'][0]['kind'] == 'unexplained' and out['CCC'][0]['isy'] == -0.6
    assert out['DDD'][0]['kind'] == 'unexplained' and 'isy' not in out['DDD'][0]
    assert out['EEE'][0]['kind'] == 'stale' and 'isy' not in out['EEE'][0]
    assert checked == 3 and sorted(asked) == ['AAA', 'BBB', 'CCC', 'DDD']
    assert moves['AAA'][0]['kind'] == 'unexplained'          # the input is not changed


def test_source_error_is_a_flag_like_the_other_kinds():
    moves = [{'d': 17, 'r': -0.99, 'kind': 'source_error'}]
    assert pc.flagged({'A': moves}) == {'A': 17}
    assert pc.weekly_break({'d': [7, 14, 21], 'c': [10.0, 10.0, 0.1]}, moves) == {'d': 21, 'r': -0.99, 'k': 'source_error'}


def test_bridge_uses_the_official_move_of_the_bad_day():
    s = {'d': [7, 14, 21, 28], 'c': [10.0, 10.0, 5.25, 5.0]}
    moves = [{'d': 18, 'r': -0.5, 'kind': 'source_error', 'isy': 0.0}]
    out = pc.bridge(s, moves)
    assert out['c'] == [5.0, 5.0, 5.25, 5.0] and out['brg'] == [[21, 0.5]] and s['c'][0] == 10.0
    assert pc.weekly_break(out, moves) is None and pc.bridge(out, moves) is out      # done once, no longer a break
    # the ledger's traded prices: the recorded split of that week is replaced by the bridge factor
    assert pc.adjusted_splits(out, [[18, 2.0], [26, 3.0]], []) == [[21, 2.0], [26, 3.0]]
    # CCOLA 2024: the closes were divided from 1 August, the split is recorded on the 13th. One 2:1 issue, counted once.
    assert pc.adjusted_splits(out, [[26, 2.0]], []) == [[26, 2.0]]


def test_bridge_leaves_real_and_unconfirmed_breaks():
    s = {'d': [7, 14, 21], 'c': [10.0, 10.0, 5.0]}
    assert pc.bridge(s, [{'d': 18, 'r': -0.5, 'kind': 'capital_event', 'isy': -0.5}]) is s
    assert pc.bridge(s, [{'d': 18, 'r': -0.5, 'kind': 'source_error'}]) is s
    both = [{'d': 17, 'r': -0.3, 'kind': 'source_error', 'isy': 0.0}, {'d': 18, 'r': -0.3, 'kind': 'unexplained', 'isy': -0.3}]
    assert pc.bridge(s, both) is s


def test_bridge_is_kept_only_when_the_official_adjusted_closes_agree():
    out = {'d': [7, 14, 21, 28], 'c': [5.0, 5.0, 5.25, 5.0], 'brg': [[21, 0.5]]}
    assert pc.bridge_agrees(out, 21, {'d': [6, 7, 27], 'a': [9.0, 50.0, 50.5]})
    assert not pc.bridge_agrees(out, 21, {'d': [6, 7, 27], 'a': [9.0, 50.0, 60.0]})
    assert not pc.bridge_agrees(out, 21, None)


def test_no_flagged_break_is_left_in_the_trimmed_published_series():
    import json
    path = pc.ROOT / 'data' / 'price-history.json' if hasattr(pc, 'ROOT') else pc.DATA / 'price-history.json'
    weekly = json.loads(path.read_text())['companies']
    moves = pc.load_moves()
    left = {}
    for code, s in pc.trim(weekly, pc.load_flags()).items():
        found = pc.weekly_breaks(s, moves.get(code, [])) if s['d'] else []
        if found:
            left[code] = found
    assert left == {}


def test_traded_scale_of_a_weekly_series():
    # 2:1 bonus on day 20, a rights issue (1.25) on day 34 that came after the file was fetched on day 30.
    mult = lambda d: (2.0 if d < 20 else 1.0) * (1.25 if d < 34 else 1.0)
    s = {'d': [7, 14, 21, 28], 'c': [5.0, 5.0, 5.0, 5.0]}
    assert pc.traded_scale(s, mult, 30) == [[7, 2.0], [21, 1.0]]                 # the later event is not in the closes
    assert pc.traded_scale({**s, 'c': [6.25] * 4}, lambda d: 1.0, 30) is None
    # A bridged week: the closes before it were already multiplied by 0.5, so the traded price is twice as far.
    assert pc.traded_scale({**s, 'brg': [[21, 0.5]]}, lambda d: 1.0, 30) == [[7, 2.0], [21, 1.0]]


def test_daily_bars_are_put_on_one_scale_with_the_official_adjusted_move():
    rows = [(1, 10.0, 10.0, 10.0, 10.0, 5), (2, 10.0, 11.0, 9.0, 10.0, 6), (3, 7.5, 8.0, 7.0, 7.5, 7), (4, 7.5, 7.5, 7.5, 7.5, 8)]
    move = {'d': 3, 'r': -0.25, 'kind': 'source_error', 'isy': 0.0, 'adj': 0.0}
    out, done = pc.rescaled(rows, [move])
    assert [r[4] for r in out] == [7.5] * 4 and out[1] == (2, 7.5, 8.25, 6.75, 7.5, 6) and done == [[3, 0.75]]
    assert pc.rescaled(rows, [{**move, 'r': -0.4}]) == (rows, [])          # Yahoo has repaired it since: nothing to do
    assert pc.rescaled(rows, [{**move, 'kind': 'stale'}])[1] == [] and pc.rescaled(rows, [{**move, 'adj': None}])[1] == []
    assert pc.rescaled(rows, [{**move, 'adj': -0.25}])[1] == []            # the exchange shows the same move: real


def test_a_stale_move_that_changes_yahoos_scale_is_a_source_error():
    """SKBNK 2026-10-19: Yahoo divided the closes from three days before the rights issue on; the exchange moved -3.1%."""
    days = list(range(1, 13))
    traded = [10.0] * 9 + [7.8] * 3                                              # day 10: the real ex-date
    yahoo = {'SCL': {'d': days, 'c': [10.0] * 6 + [7.8] * 6},                    # from day 7 on already divided
             'LAG': {'d': days, 'c': [10.0] * 6 + [10.0] + [11.9] * 5}}          # one late close, then two days in one
    official = {'SCL': {'d': days, 'c': traded, 'a': [7.8] * 12, 'cap': [100] * 9 + [140] * 3},
                'LAG': {'d': days, 'c': [10.0] * 6 + [10.9] + [11.9] * 5, 'a': [10.0] * 12, 'cap': [100] * 12}}
    moves = {'SCL': [{'d': 7, 'r': -0.22, 'kind': 'stale'}], 'LAG': [{'d': 8, 'r': 0.19, 'kind': 'stale'}]}
    out, checked = pc.cross_check(moves, history=lambda c, a, b: official[c], series=yahoo)
    assert out['SCL'][0]['kind'] == 'source_error' and out['SCL'][0]['isy'] == 0 and out['SCL'][0]['scale'] == 0.78 and checked == 1
    assert out['LAG'][0]['kind'] == 'stale' and 'isy' not in out['LAG'][0]
    assert pc.cross_check(moves, history=lambda c, a, b: official[c])[0]['SCL'][0]['kind'] == 'stale'   # no series: as before
    assert pc.scale_change(yahoo['SCL'], {'d': [], 'c': []}, 7) is None


def test_a_series_wrong_throughout_is_not_rescaled(tmp_path):
    """KGYO: Yahoo's closes change their scale against the traded price 106 times in five years."""
    import json
    (tmp_path / 'a.json').write_text(json.dumps({'companies': {c: {'moves': [{'d': 3}]} for c in ('KGYO', 'SKBNK', 'NEW')}}))
    (tmp_path / 's.json').write_text(json.dumps({'companies': {'KGYO': {'m': [[i, 1.0] for i in range(106)]}, 'SKBNK': {'m': [[1, 1.0], [2, 1.3]]}}}))
    assert sorted(pc.daily_moves(tmp_path / 'a.json', tmp_path / 's.json')) == ['NEW', 'SKBNK']
    assert len(pc.daily_moves(tmp_path / 'a.json', tmp_path / 'none.json')) == 3
