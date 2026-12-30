"""smc.analyse: what the list's smart money filters read (new breaks, sweeps, zones), in both directions."""
import pytest


@pytest.fixture(scope='module')
def smc(research):
    return research('smc')


def rows(closes, bars=None):
    """Quiet bars of ±0.2 around the closes; `bars` {index from the end: (high, low)}."""
    out = [[i, c, c + .2, c - .2, c, 100] for i, c in enumerate(closes)]
    for back, (high, low) in (bars or {}).items():
        out[-1 - back][2:4] = [high, low]
    return [tuple(r) for r in out]


HILL = [100.0] * 12 + [100 + i for i in range(1, 11)] + [110 - i for i in range(1, 13)] + [98 + i * .5 for i in range(1, 13)]


def mirror(bars):
    """The same path upside down: every sign must turn round."""
    return [(d, 200 - o, 200 - l, 200 - h, 200 - c, v) for d, o, h, l, c, v in bars]


@pytest.mark.parametrize('side', [1, -1])
def test_a_break_has_its_age_and_whether_it_held(smc, side):
    turn = (lambda x: x) if side == 1 else mirror
    fresh = smc.brief(smc.analyse(turn(rows(HILL + [111.0]))))
    assert fresh['last']['dir'] == side and fresh['last']['n'] == 0 and fresh['last']['held'] is True and fresh['trend'] == side
    later = smc.brief(smc.analyse(turn(rows(HILL + [111.0, 112.0, 109.0]))))
    assert later['last']['n'] == 2 and later['last']['held'] is False           # back behind the level: not a new break for the filter


@pytest.mark.parametrize('side', [1, -1])
def test_a_sweep_closes_back_inside_and_ends_with_a_break(smc, side):
    turn = (lambda x: x) if side == 1 else mirror
    base = HILL + [103.0] * 3
    assert 'sweep' not in smc.brief(smc.analyse(turn(rows(base))))
    swept = rows(base + [102.0, 102.5], {1: (102.2, 97.0)})                     # below the low of 97.8, close above it
    result = smc.analyse(turn(swept))
    assert smc.brief(result)['sweep'] == {'dir': side, 'n': 1} and result['sweep']['level'] == pytest.approx(97.8 if side == 1 else 102.2)
    assert 'sweep' not in smc.brief(smc.analyse(turn(rows(base + [102.0, 96.0], {1: (102.2, 97.0)}))))        # the low broke afterwards
    old = smc.brief(smc.analyse(turn(rows(base + [102.0] + [102.5] * 5, {5: (102.2, 97.0)}))))
    assert 'sweep' not in old                                                    # five sessions ago: no longer new


@pytest.mark.parametrize('side', [1, -1])
def test_a_sweep_of_a_replaced_low_ends_when_a_close_breaks_it(smc, side):
    turn = (lambda x: x) if side == 1 else mirror
    # The low of 97.8 is swept twice, to 96 and eight sessions later to 97; ten sessions after the first the 96 becomes the swing low.
    path = HILL + [103.0] * 3 + [102.0] + [102.5] * 10
    dips = {10: (102.2, 96.0), 2: (102.7, 97.0)}
    assert smc.brief(smc.analyse(turn(rows(path, dips))))['sweep'] == {'dir': side, 'n': 2}
    below = {back + 1: bar for back, bar in dips.items()}
    broken = smc.analyse(turn(rows(path + [97.5], below)))                       # under 97.8, still above 96
    assert broken['marks']['n'] > 0                                              # no break today: the older low is no longer the swing low
    assert 'sweep' not in smc.brief(broken)


@pytest.mark.parametrize('side', [1, -1])
def test_the_zone_the_close_is_in(smc, side):
    turn = (lambda x: x) if side == 1 else mirror
    broken = HILL + [111.0, 112.0]
    result = smc.analyse(turn(rows(broken + [106.0, 101.0, 98.1])))              # back to the low the rise began at
    assert smc.brief(result)['ob'] == [side]
    assert 'ob' not in smc.brief(smc.analyse(turn(rows(broken))))


def test_no_break_no_marks(smc):
    line = smc.brief(smc.analyse(rows([100.0] * 60)))
    assert line['last'] is None and line['trend'] == 0 and 'sweep' not in line and 'ob' not in line
