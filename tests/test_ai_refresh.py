"""AI analyses: missing ones first, then those written before the company's newest period."""


def test_refresh_order(research):
    ai = research('ai-analyses')
    rows = [{'c': 'A', 'h': {'p': ['2026/9']}, 'mc': 5}, {'c': 'B', 'h': {'p': ['2026/9']}, 'mc': 9},
            {'c': 'C', 'h': {'p': ['2026/9']}, 'mc': 1}, {'c': 'D', 'h': {'p': ['2026/6']}, 'mc': 3}, {'c': 'E'}]
    done = {'A': {'periods': ['2026/6']}, 'C': {'periods': ['2026/9'], 'basis': ai.BASIS}, 'D': {'periods': ['2026/6']}}
    # B has none, A rests on an older period, D was written before the figures were in one purchasing power.
    assert [r['c'] for r in ai.refresh_order(rows, done)] == ['B', 'A', 'D']


def test_prompt_uses_the_full_history_of_a_site_row(research):
    """site.companies() rows carry a slimmed `h` (no basis, year-ends only) and the full one in `_detail`;
    the 2026-12-04 03:21 CI run failed with KeyError 'basis' on the first stale analysis."""
    ai = research('ai-analyses')
    full = {'g': 'XI_29', 'basis': 'TFRS / konsolide', 'p': ['2025/12', '2026/6', '2026/9'],
            'v': {'revenue': [100.0, 60.0, 90.0], 'grossProfit': [30.0, 18.0, 27.0]}}
    row = {'c': 'AAA', 'n': 'Aaa', 'h': {'g': 'XI_29', 'p': ['2025/12', '2026/9'], 'v': {'revenue': [100.0, 90.0]}},
           '_detail': {'h': full}}
    text = ai.prompt(row, {'priceDate': '2026-12-03'})
    assert 'TFRS / konsolide' in text and '2026/6' in text and 'Brüt kâr' in text
    assert ai.history(row) is full and ai.history({'h': row['h']}) is row['h']


def test_numbers_in_turkish_format(research):
    ai = research('ai-analyses')
    assert ai.fmt(975710.7) == '975.710,7'
    assert ai.fmt(-1234.56) == '-1.234,6'
    assert ai.fmt(12.0) == '12,0'
    assert ai.fmt(None) == 'eksik'
