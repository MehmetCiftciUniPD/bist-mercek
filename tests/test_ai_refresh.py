"""AI analyses: missing ones first, then those written before the company's newest period."""


def test_refresh_order(research):
    ai = research('ai-analyses')
    rows = [{'c': 'A', 'h': {'p': ['2026/9']}, 'mc': 5}, {'c': 'B', 'h': {'p': ['2026/9']}, 'mc': 9},
            {'c': 'C', 'h': {'p': ['2026/9']}, 'mc': 1}, {'c': 'D', 'h': {'p': ['2026/6']}, 'mc': 3}, {'c': 'E'}]
    done = {'A': {'periods': ['2026/6']}, 'C': {'periods': ['2026/9']}, 'D': {'periods': ['2026/6']}}
    assert [r['c'] for r in ai.refresh_order(rows, done)] == ['B', 'A']
