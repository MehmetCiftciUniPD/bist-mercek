"""crypto-founders.py: the Wikipedia check, the coin mapping, merging and the cross-coin track record (offline)."""
import json


def test_verified(research):
    f = research('crypto-founders')
    text = 'Dogecoin is a cryptocurrency created by software engineers Billy Markus and Jackson Palmer, as a joke.'
    assert f.verified(text, 'Billy Markus') and f.verified(text, 'Jackson Palmer')
    assert not f.verified(text, 'Michael Gan')                          # not in the article
    far = 'Elon Musk tweeted about it. It was created in 2013.'
    assert not f.verified(far, 'Elon Musk')                             # named, but not in the founding sentence
    # same sentence only: a backer or owner named next to the founding sentence does not pass (rule 2)
    bsv = ('Bitcoin SV was created in November 2018 by a group led by Craig Steven Wright. The second camp led by Craig '
           'Steven Wright and billionaire Calvin Ayre put forth a competing software version.')
    assert f.verified(bsv, 'Craig Steven Wright') and not f.verified(bsv, 'Calvin Ayre')
    pudgy = 'The collection was acquired by Luca Netz. Luca Netz has overseen the development of Pudgy Penguins.'
    assert not f.verified(pudgy, 'Luca Netz')                           # acquiring or developing is not founding
    assert f.verified('It was co-founded in 2017 by Vlad Tenev. He left.', 'Vlad Tenev')
    assert not f.verified('One billion coins were created.\nIt is associated with Donald Trump.', 'Donald Trump')


def test_gecko_id(research):
    f = research('crypto-founders')
    coins = {'near': dict(name='NEAR Protocol'), 'avalanche-2': dict(name='Avalanche'), 'polkadot': dict(name='Polkadot'),
             'ripple': dict(name='XRP'), 'the-open-network': dict(name='Gram (prev. Toncoin)')}
    assert f.gecko_id('ripple', coins) == 'ripple'
    assert f.gecko_id('near-protocol', coins) == 'near'
    assert f.gecko_id('avalanche', coins) == 'avalanche-2'
    assert f.gecko_id('polkadot-new', coins) == 'polkadot'
    assert f.gecko_id('telegram-open-network-iou', coins) is None      # "Gram" IOU is not today's GRAM


def reply(title, text=None, missing=False):
    page = dict(title=title, fullurl='https://en.wikipedia.org/wiki/' + title)
    if missing:
        page = dict(title=title, missing=True)
    elif text is not None:
        page['extract'] = text
    return dict(query=dict(pages=[page]))


def test_article_missing_and_throttled(research):
    f = research('crypto-founders')
    assert f.article('Nope', get=lambda url: reply('Nope', missing=True)) == ('', None)
    import pytest
    with pytest.raises(RuntimeError):
        f.article('Pi Network', get=lambda url: reply('Pi Network'))   # no extract: throttled, not an answer
    with pytest.raises(RuntimeError):
        f.article('X', get=lambda url: dict(error=dict(code='ratelimited')))


def test_check_seed(research, monkeypatch):
    f = research('crypto-founders')
    monkeypatch.setattr(f.time, 'sleep', lambda s: None)
    seed = {'dogecoin': dict(article='Dogecoin', founders=['Billy Markus', 'Michael Gan']),
            'kaspa': dict(article='Kaspa', founders=['Yonatan Sompolinsky'])}
    texts = {'Dogecoin': 'Dogecoin was created by Billy Markus and Jackson Palmer.', 'Kaspa': 'Kaspa is a village in the Altai Republic.'}
    get = lambda url: reply(next(t for t in texts if t in url), texts[next(t for t in texts if t in url)])
    out = f.check_seed(seed, {}, '2026-12-19', get=get)
    assert out['dogecoin']['ok'] == ['Billy Markus'] and out['dogecoin']['failed'] == ['Michael Gan']
    assert out['kaspa']['ok'] == []
    # reused while fresh; a failed fetch keeps the previous check; a changed name list is checked again

    def down(url):
        raise RuntimeError('429')
    assert f.check_seed(seed, out, '2026-12-25', get=down) == out
    old = {k: {x: y for x, y in v.items() if x != 'rule'} for k, v in out.items()}
    assert f.check_seed(seed, old, '2026-12-25', get=down) == {}       # a check under an older rule is neither reused nor kept
    assert f.check_seed(seed, out, '2027-03-01', get=down) == out
    seed2 = {'dogecoin': dict(article='Dogecoin', founders=['Billy Markus', 'Jackson Palmer'])}
    assert f.check_seed(seed2, out, '2026-12-25', get=get)['dogecoin']['ok'] == ['Billy Markus', 'Jackson Palmer']
    assert f.check_seed(seed2, {}, '2026-12-25', get=down) == {}       # never checked: nothing to publish
    gone = {'dogecoin': dict(out['dogecoin'], url=None, ok=[], failed=['Billy Markus', 'Michael Gan'])}
    assert f.check_seed({'dogecoin': seed['dogecoin']}, gone, '2026-12-20', get=get)['dogecoin']['ok'] == ['Billy Markus']  # no article: asked again


def test_merge_and_people(research):
    f = research('crypto-founders')
    coins = {'ripple': dict(sym='XRP', name='XRP', rank=6), 'stellar': dict(sym='XLM', name='Stellar', rank=20),
             'dogecoin': dict(sym='DOGE', name='Dogecoin', rank=13)}
    wd = {'ripple': [dict(name='Ripple', qid='Q1', human=False, source='wikidata', url='u'),
                     dict(name='Jed McCaleb', qid='Q2', human=True, source='wikidata', url='u', via='Ripple', wiki='https://en.wikipedia.org/wiki/Jed_McCaleb')]}
    seed = {'stellar': dict(article='Stellar', founders=['Jed McCaleb', 'Joyce Kim'], org=None),
            'dogecoin': dict(article='Dogecoin', founders=['Billy Markus'], pseudonym=['Billy Markus'])}
    checks = {'stellar': dict(ok=['Jed McCaleb', 'Joyce Kim'], failed=[], url='https://en.wikipedia.org/wiki/Stellar'),
              'dogecoin': dict(ok=[], failed=['Billy Markus'], url='x')}
    founders = f.merge(coins, wd, seed, checks)
    assert set(founders) == {'ripple', 'stellar'}                       # dogecoin: no verified name, no entry
    assert [p['name'] for p in founders['stellar']] == ['Jed McCaleb', 'Joyce Kim']
    others = {'Q2': [dict(name='Mt. Gox', qid='Q9'), dict(name='Stellar', qid='Q8', coin='stellar'), dict(name='Ripple', qid='Q1'),
                     dict(name='XRP', qid='Q7')]}
    people = f.people(founders, others, coins)
    jed = people['jedmccaleb']
    assert jed['coins'] == ['ripple', 'stellar']                        # ordered by rank
    assert [o['name'] for o in jed['others']] == ['Mt. Gox']            # Stellar, XRP: his coins; Ripple: XRP's company
    assert people['joycekim']['src'] == 'https://en.wikipedia.org/wiki/Stellar' and 'via' not in jed
    assert jed['wiki'] == 'https://en.wikipedia.org/wiki/Jed_McCaleb'
    assert 'ripple' not in [k for k in people]                          # the organisation is not a person


def test_seed_file_is_well_formed():
    from pathlib import Path
    seed = json.loads((Path(__file__).resolve().parents[1] / 'research' / 'crypto-founders-seed.json').read_text())['coins']
    for cid, e in seed.items():
        assert e['article'] and e['founders'] and all(isinstance(n, str) and n for n in e['founders']), cid
        assert set(e.get('pseudonym', [])) <= set(e['founders']), cid
