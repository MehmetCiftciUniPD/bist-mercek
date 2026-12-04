"""Factor research classes with a pre-2025 choice and a 2025+ confirmation."""


def sp(t_early, t_late, q=0.01, net=0.01, n=26):
    return {'q': q, '_net': net, 'halves': {'before2025': {'periods': n, 't': t_early}, 'from2025': {'periods': n, 't': t_late}}}


def test_factor_classes(research):
    qt = research('quant')
    xs = [sp(4.0, 3.5), sp(3.0, 0.5), sp(0.4, 4.0, q=0.02), sp(0.2, 0.1, q=0.7), sp(4.0, 3.5, net=-0.01), sp(4.0, 3.5, n=4)]
    qt.classify(xs)
    assert [x['class'] for x in xs] == ['Robustness tested', 'In-sample tested', 'In-sample tested', 'Exploratory',
                                        'Out-of-sample tested', 'Insufficient data']


def test_halves_split_at_2025(research):
    qt = research('quant')
    from datetime import date
    ends = [(date(2024, 12, 1) - date(1970, 1, 1)).days + 7 * i for i in range(20)]   # straddles 1 Jan 2025
    h = qt.halves([0.01] * 20, ends)
    assert h['before2025']['periods'] + h['from2025']['periods'] == 20 and h['before2025']['periods'] == 5


def test_exit_return_books_a_delayed_sell_and_skips_kept_holdings(research):
    qt = research('quant')
    held = {'KEEP': 0.5, 'DOWN': 0.3, 'OK': 0.2}
    exits = {'DOWN': (0.85, True, False),    # locked at the lower limit, sold 15% below the fill
             'OK': (1.0, False, False)}
    counts = [0, 0, 0]
    gain = qt.exit_return(held, ['KEEP', 'NEW'], lambda c, when: exits[c], 100, counts)
    assert abs(gain - 0.3 * -0.15) < 1e-12
    assert counts == [1, 2, 0]
    counts = [0, 0, 0]
    assert qt.exit_return(held, ['KEEP'], lambda c, when: None, 100, counts) == 0.0 and counts == [0, 2, 0]
