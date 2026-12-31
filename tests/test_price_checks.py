"""Price checks: moves beyond the daily limit are classified; flagged series start after the jump."""
import json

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


def test_mended_keeps_the_history_before_a_half_applied_rights_issue(research):
    """SKBNK 2026-10-19: Yahoo -24.6%, the exchange -3.1%. The older bars are put on the later scale instead of being cut."""
    p, dividends = research('price_checks'), research('dividends')
    s = {'d': [10, 11, 12, 13], 'c': [4.0, 4.0, 3.0, 3.3], 'o': [4.0, 4.0, 3.1, 3.0], 'h': [4.4, 4.2, 3.2, 3.3], 'l': [3.9, 3.9, 2.9, 3.0],
         'v': [5, 5, 5, 5], 'divs': [[11, 0.1], [13, 0.05]]}
    move = {'d': 12, 'r': -0.25, 'kind': 'source_error', 'adj': -0.04}
    got = p.mended({'A': s, 'B': s}, {'A': [move]})
    f = 0.75 / 0.96
    a = got['A']
    assert [round(x, 6) for x in a['c']] == [round(4 * f, 6), round(4 * f, 6), 3.0, 3.3] and abs(a['c'][2] / a['c'][1] - 0.96) < 1e-9
    assert round(a['h'][0], 6) == round(4.4 * f, 6) and a['craw'] == s['c'] and a['v'] == s['v'] and a['brg'] == [[12, round(f, 6)]]
    assert got['B'] is s and s['c'][0] == 4.0                                       # the input is not changed
    assert p.trim(got, {'A': [12], 'B': [12]})['A']['d'] == [10, 11, 12, 13] and p.trim(got, {'B': [12]})['B']['d'] == [12, 13]
    # the dividend amounts stand on Yahoo's last scale: their share is taken of the repaired close, and shown over the traded one
    whole, _, _ = dividends.adjust(a)
    assert abs(whole['divYield'][11] - 0.1 / (4 * f)) < 1e-9 and whole['craw'] == s['c'] and abs(whole['divs'][0][1] - 0.1 / f) < 1e-9


def test_a_dividend_yahoo_did_not_divide_takes_the_exchanges_share(research, tmp_path, monkeypatch):
    """TUPRS 2023-09-29: 15.05 TL on Yahoo, twice what the exchange took off its adjusted closes."""
    p, dividends = research('price_checks'), research('dividends')
    c = [100.0] * 5 + [96.0] * 5
    official = {'d': list(range(100, 110)), 'c': c, 'a': [96.0] * 10, 'cap': [1.0] * 10}      # 4% dividend on day 105
    s = {'d': official['d'], 'c': c, 'divs': [[105, 8.0]]}
    assert p.official_yields(s, official) == [[105, 0.04]]
    assert p.official_yields({**s, 'divs': [[105, 4.1]]}, official) == []                    # rounding
    assert p.official_yields(s, {**official, 'cap': [1.0] * 5 + [2.0] * 5}) == []            # a bonus issue the same day
    assert p.official_yields({**s, 'divs': [[103, 8.0]]}, official) == []                    # the exchange has it on another day
    scale = tmp_path / 'scale.json'
    scale.write_text(json.dumps({'companies': {'A': {'to': 109, 'm': [[100, 1.0]], 'y': [[105, 0.04]]}}}))
    monkeypatch.setattr(p, 'OUT', tmp_path / 'none.json')
    got = dividends.adjust(p.repaired({'A': s}, scale)['A'])[0]
    assert abs(got['c'][0] - 96.0) < 1e-9 and s['divs'] == [[105, 8.0]]


def test_mended_leaves_what_the_exchange_does_not_explain(research):
    p = research('price_checks')
    s = {'d': [10, 11, 12], 'c': [4.0, 2.0, 2.0]}
    keep = lambda **k: p.mended({'A': s}, {'A': [{'d': 11, 'r': -0.5, 'kind': 'capital_event', 'adj': 0.02, **k}]})['A'] is s
    assert not keep() and keep(adj=None) and keep(adj=-0.48) and keep(kind='stale') and keep(r=-0.3) and keep(d=10)


def _official(a, c=None, cap=None):
    n = len(a)
    return {'d': list(range(100, 100 + n)), 'a': a, 'c': c or a, 'cap': cap or [1.0] * n}


def test_hidden_steps_finds_a_half_applied_issue_inside_the_limit(research):
    """AKYHO 2024-08-28: Yahoo -8%, the exchange +10% once the rights issue is taken out; no move beyond the limit to see."""
    p = research('price_checks')
    official = _official([10.0] * 6 + [11.0] * 6, c=[17.0] * 6 + [11.0] * 6)
    s = {'d': official['d'], 'c': [12.0] * 6 + [11.0] * 6}
    assert p.hidden_steps(s, official, [106]) == [[106, -0.0833, 0.1, -0.3529]]
    assert p.hidden_steps({**s, 'c': [10.0] * 6 + [11.0] * 6}, official, [106]) == []             # divided right
    assert p.hidden_steps({**s, 'c': [10.0] * 5 + [12.0] + [11.0] * 6}, official, [106]) == []     # one odd close, no lasting step
    scales = {'A': {'x': [[106, -0.0833, 0.1, -0.3529]]}, 'B': {'x': [[106, -0.0833, 0.1, 0.01]]}}
    got = p.add_hidden({'B': [{'d': 106, 'r': -0.0833, 'kind': 'stale'}]}, {'A': s, 'B': s}, scales)
    assert [m['kind'] for m in got['A']] == ['capital_event'] and [m['kind'] for m in got['B']] == ['source_error']
    assert p.add_hidden({}, {'A': {**s, 'c': [10.0] * 6 + [11.0] * 6}}, scales) == {}              # Yahoo repaired it since


def test_a_series_is_used_only_as_far_back_as_it_agrees(research, tmp_path, monkeypatch):
    p = research('price_checks')
    official = _official([10.0 + k / 10 for k in range(60)])
    s = {'d': official['d'], 'c': list(official['a'])}
    assert p.agrees_from(s, official) is None
    late = list(s['c']); late[20] *= 1.09
    assert p.agrees_from({**s, 'c': late}, official) is None                                        # one late close
    frozen = [10.0] * 30 + s['c'][30:]
    assert p.agrees_from({**s, 'c': frozen}, official) == 130                                      # Yahoo froze, then caught up
    # the catch-up jump is not taken for an error of scale: the share starts there, its newer moves are still repaired
    out = tmp_path / 'a.json'
    moves = [{'d': 130, 'r': 0.3, 'kind': 'unexplained', 'adj': 0.01}, {'d': 140, 'r': -0.25, 'kind': 'source_error', 'adj': 0.0}]
    out.write_text(json.dumps({'companies': {'A': {'since': 140, 'from': 130, 'moves': moves}}}))
    assert [m['d'] for m in p.daily_moves(out, tmp_path / 'none.json')['A']] == [140] and p.agreed(out) == {'A': 130}
    c = frozen[:40] + [x * 0.75 for x in s['c'][40:]]
    monkeypatch.setattr(p, 'load_flags', lambda: {'A': [130, 140]})
    monkeypatch.setattr(p, 'SCALE', tmp_path / 'none.json')
    monkeypatch.setattr(p, 'agreed', lambda: {'A': 130})
    monkeypatch.setattr(p, 'daily_moves', lambda scale=None: {'A': [{**moves[1], 'r': c[40] / c[39] - 1, 'adj': s['c'][40] / s['c'][39] - 1}]})
    got = p.clean({'A': {**s, 'c': c}})['A']
    assert got['d'][0] == 130 and abs(got['c'][0] / c[30] - 0.75) < 1e-9 and got['c'][-1] == c[-1]


def test_a_failed_reading_keeps_what_the_last_run_found(research):
    p = research('price_checks')
    before = {'A': {'since': 120, 'from': 150, 'moves': [{'d': 120, 'r': -0.4, 'kind': 'source_error', 'isy': 0.01, 'adj': 0.01}]},
              'B': {'since': 90, 'moves': []}}
    fresh = {'A': [{'d': 120, 'r': -0.4, 'kind': 'unexplained'}, {'d': 130, 'r': 0.3, 'kind': 'unexplained'}]}
    a = p.keep_moves(fresh, before)['A']
    assert a[0]['kind'] == 'source_error' and a[0]['adj'] == 0.01 and a[1] == fresh['A'][1]
    assert p.keep_moves({'A': [{'d': 120, 'r': 0.0, 'kind': 'unexplained'}]}, before)['A'][0]['kind'] == 'unexplained'   # Yahoo repaired it
    # read now: the new answer; not read: the last one (B agreed throughout); never compared: from its flag
    assert p.keep_unread({'C': None, 'D': 70}, {'A': 130, 'B': 90, 'C': 50, 'D': 60, 'E': 40}, before) == {'A': 150, 'B': None, 'C': None, 'D': 70, 'E': 40}


def test_a_dividend_is_not_taken_off_twice(research, tmp_path, monkeypatch):
    p, dividends = research('price_checks'), research('dividends')
    s = {'d': [10, 11, 12], 'c': [100.0, 100.0, 60.0], 'divs': [[12, 5.0]]}
    move = {'d': 12, 'r': -0.4, 'kind': 'source_error', 'adj': 0.0}
    assert p.mended({'A': s}, {'A': [move]})['A'] is s                # left to cut()
    scale = tmp_path / 'scale.json'
    scale.write_text(json.dumps({'companies': {'A': {'to': 12, 'm': [[10, 1.0]], 'y': [[12, 0.04]]}}}))
    monkeypatch.setattr(p, 'OUT', tmp_path / 'none.json')
    two = {**s, 'c': [100.0, 100.0, 96.0], 'divs': [[12, 5.0], [12, 3.0]]}
    assert abs(sum(x for _, x in p.repaired({'A': two}, scale)['A']['divs']) - 4.0) < 1e-9


def test_a_close_yahoo_took_too_early_is_the_exchanges(research, tmp_path, monkeypatch):
    """As on 2023-01-05: Yahoo has an earlier price of the session as the close; the next day it is right again."""
    p = research('price_checks')
    days = [19356, 19357, 19360, 19361, 19362, 19363, 19364, 19367]                      # Fri 2022-12-30 ... Tue 2023-01-10; the wrong one is a Friday
    yahoo = [100.0, 102.0, 104.0, 104.0, 103.0, 100.0, 100.0, 101.0]
    real = [100.0, 102.0, 104.0, 104.0, 103.0, 95.0, 100.0, 101.0]
    official = {'d': days, 'c': real, 'a': real}
    z = p.wrong_closes({'d': days, 'c': yahoo}, official, [[days[0], 1.0]])
    assert [x[:2] for x in z] == [[19363, 0.95]] and abs(z[0][2] - (100 / 103 - 1)) < 1e-4
    scale = tmp_path / 'scale.json'
    scale.write_text(json.dumps({'companies': {'A': {'to': days[-1], 'm': [[days[0], 1.0]], 'z': z}}}))
    s = {'d': days, 'c': yahoo, 'h': [c + 1 for c in yahoo], 'l': [c - 1 for c in yahoo], 'v': [5] * 8}
    got = p.righted({'A': s, 'B': s}, scale)
    assert got['A']['c'] == real and got['A']['l'][5] == 95.0 and got['A']['h'][5] == 101.0 and got['A']['v'] == s['v']
    assert got['B'] is s and yahoo[5] == 100.0
    assert p.righted({'A': {'d': days, 'c': real}}, scale)['A']['c'] == real             # Yahoo has put it right since
    # another scale before and after (a split), a move beyond the limit, or no later day to confirm with: nothing is replaced
    assert p.wrong_closes({'d': days, 'c': yahoo}, official, [[days[0], 1.0], [19364, 1.05]]) == []
    far = [*real[:5], 60.0, *real[6:]]
    assert p.wrong_closes({'d': days, 'c': yahoo}, {'d': days, 'c': far, 'a': far}, [[days[0], 1.0]]) == []
    # the exchange's table has no trade that day, or gives the next session's base price (the close less the dividend)
    assert p.wrong_closes({'d': days, 'c': yahoo}, {**official, 'v': [1, 1, 1, 1, 1, 0, 1, 1]}, [[days[0], 1.0]]) == []
    assert p.wrong_closes({'d': days, 'c': yahoo, 'divs': [[19364, 5.0]]}, official, [[days[0], 1.0]]) == []
    assert p.wrong_closes({'d': days, 'c': yahoo, 'divs': [[19364, 1.0]]}, {**official, 'v': [1] * 8}, [[days[0], 1.0]]) == z
    assert p.wrong_closes({'d': days[:6], 'c': yahoo[:6]}, {'d': days[:6], 'c': real[:6], 'a': real[:6]}, [[days[0], 1.0]]) == []


def test_a_wrong_friday_is_put_right_in_the_weekly_series(research):
    p = research('price_checks')
    fridays = [19342, 19349, 19356]
    wrong = [[19342 - 1, 0.9, 0.01], [19349, 1.02, 0.0, 0.05]]      # a Thursday has no weekly value
    assert p.right_weeks([(19342, 20.0), (19349, 21.0), (19356, 22.0)], wrong) == [(19342, 20.0), (19349, 21.42), (19356, 22.0)]
    assert p.right_weeks([(d, 20.0) for d in fridays], wrong) == [(d, 20.0) for d in fridays]
