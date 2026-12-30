"""AI analyses: missing ones first, then those written before the company's newest period."""


def test_refresh_order(research):
    ai = research('ai-analyses')
    rows = [{'c': 'A', 'h': {'p': ['2026/9']}, 'mc': 5}, {'c': 'B', 'h': {'p': ['2026/9']}, 'mc': 9},
            {'c': 'C', 'h': {'p': ['2026/9']}, 'mc': 1}, {'c': 'D', 'h': {'p': ['2026/6']}, 'mc': 3}, {'c': 'E'}]
    done = {'A': {'periods': ['2026/6']}, 'C': {'periods': ['2026/9'], 'basis': ai.BASIS}, 'D': {'periods': ['2026/6']}}
    # B has none, A rests on an older period, D was written from figures of an older basis.
    assert [r['c'] for r in ai.refresh_order(rows, done)] == ['B', 'A', 'D']


def test_texts_with_part_of_the_revenue_are_rewritten_early(research):
    ai = research('ai-analyses')
    rows = [{'c': c, 'h': {'p': ['2026/9'], 'v': v}, 'mc': m} for c, v, m in (('BIG', {}, 9), ('ARM', {'financeRevenue': [5.0]}, 1), ('NEW', {'financeRevenue': [5.0]}, 2))]
    done = {'BIG': {'periods': ['2026/9']}, 'ARM': {'periods': ['2026/9'], 'basis': 'kap-power@2'}, 'NEW': {'periods': ['2026/9'], 'basis': ai.BASIS}}
    assert [r['c'] for r in ai.refresh_order(rows, done)] == ['ARM', 'BIG']


def test_prompt_uses_the_full_history_of_a_site_row(research):
    """site.companies() rows carry a slimmed `h` (year-ends only) and the full one in `_detail`."""
    ai = research('ai-analyses')
    full = {'g': 'XI_29', 'm': 'nominal', 'p': ['2025/9', '2025/12', '2026/9'], 'k': [1, 1, 1], 'v': {'revenue': [50.0, 100.0, 90.0]}}
    row = {'c': 'AAA', 'n': 'Aaa', 'h': {'g': 'XI_29', 'p': ['2025/12', '2026/9'], 'v': {'revenue': [100.0, 90.0]}}, '_detail': {'h': full}}
    assert 'Hasılat 90,0 milyon TL; geçen yılın aynı dönemine göre %80,0 arttı.' in ai.prompt(row)
    assert ai.history(row) is full and ai.history({'h': row['h']}) is row['h']


def test_numbers_in_turkish_format(research):
    ai = research('ai-analyses')
    assert ai.fmt(975710.7) == '975.710,7'
    assert ai.fmt(-1234.56) == '-1.234,6'
    assert ai.fmt(12.0) == '12,0'
    assert ai.fmt(None) == 'eksik'


GIVEN = """--- BULGULAR ---
Hasılat 1,17 trilyon TL; geçen yılın aynı dönemine göre %51,3 arttı.
Net kâr 121,3 milyar TL; geçen yılın aynı dönemine göre 4,3 katına çıktı.
2025 yılının tamamında önceki yıla göre hasılat %21,7 azaldı."""


def reply(body, heads=('Özet', 'Güçlü ve zayıf yanlar', 'Neye bakmalı')):
    return f'## {heads[0]}\n{body}\n\n## {heads[1]}\n{"Borçtan çok nakdi var ve kâr ana işten geliyor. " * 5}\n\n## {heads[2]}\n{"Yıl sonu tablosunda kârın sürüp sürmediği görülecek. " * 4}'


def test_a_reply_in_the_asked_form_is_used(research):
    ai = research('ai-analyses')
    good = reply("2026'nın ilk 9 ayında hasılat %51,3 artarak 1,17 trilyon TL oldu, net kâr 4,3 katına çıktı. 2025'te ise hasılat %22 azalmıştı.")
    assert ai.problems(good, 'stop', GIVEN) == []
    assert ai.problems(good, 'length', GIVEN) and ai.problems('', 'stop', GIVEN)
    assert 'başlıklar farklı' in ai.problems(reply('Hasılat arttı.', ('Özet', 'Büyüme', 'Riskler')), 'stop', GIVEN)
    assert any('rakam' in p for p in ai.problems(reply('Hasılat %51,3 arttı. ' * 15), 'stop', GIVEN))     # a list of figures again


def test_a_reply_with_an_invented_or_reversed_figure_is_refused(research):
    ai = research('ai-analyses')
    bad = lambda body: ai.problems(reply(body), 'stop', GIVEN)
    assert bad('Hasılat 1,71 trilyon TL oldu.') and bad('Net kâr 121,3 milyon TL.') and bad('Hasılat %15 arttı.')
    assert 'yönü ters' in bad("2025'te hasılat %21,7 oranında artmıştı.")[0]
    assert not bad("2025'te hasılat %21,7 oranında gerilemişti; şimdi %51,3 büyüdü.")


def test_thinking_is_off_where_it_can_be(research):
    ai = research('ai-analyses')
    assert ai.thinking('nvidia/nemotron-3.5-super-vl:free') == {'enabled': False}
    assert ai.thinking('z-ai/glm-5.3:free')['effort'] == 'low'      # reasoning is mandatory there


def test_texts_that_contradict_the_page_come_before_other_old_ones(research):
    ai = research('ai-analyses')
    v = {'shortDebt': [10.0], 'longDebt': [30.0], 'cash': [5.0], 'shortInvestments': [20.0]}
    row = lambda c, mc, px=10.0: {'c': c, 'mc': mc, 'px': px, 'h': {'p': ['2026/9'], 'v': v}}
    entry = lambda text, **k: {'periods': ['2026/9'], 'basis': 'kap-power@2', 'text': text, **k}
    rows = [row('BIG', 9), row('DEBT', 2), row('FELL', 1), row('NEW', 5)]
    done = {'BIG': entry('Net borç 15,0 milyon TL'), 'DEBT': entry('Net borç 35,0 milyon TL'),
            'FELL': entry('Fiyat 25,0 TL'), 'NEW': entry('Fiyat 10,1 TL', basis=ai.BASIS)}
    assert [r['c'] for r in ai.refresh_order(rows, done)] == ['DEBT', 'FELL', 'BIG']
    assert [ai.price_in(t) for t in ('116,0', '39.24', '1.234,5', '1.234')] == [116.0, 39.24, 1234.5, 1234.0]


def test_a_stored_text_that_fails_todays_checks_is_marked_and_rewritten_early(research):
    ai = research('ai-analyses')
    h = {'g': 'XI_29', 'm': 'tms29', 'p': ['2025/9', '2025/12', '2026/9'], 'k': [1, 1, 1], 'v': {'revenue': [50.0, 100.0, 90.0], 'netIncome': [1.0, 1.0, 1.0]}}
    rows = [{'c': c, 'h': h, 'mc': 1} for c in ('BAD', 'GOOD', 'FIGURE', 'OLD')] + [{'c': 'NOH'}]
    now = {'periods': h['p'], 'basis': ai.BASIS}
    done = {'BAD': {**now, 'text': 'Tutarlar nominaldir.'}, 'GOOD': {**now, 'text': 'Hasılat %80,0 arttı.', 'faults': ['x']}, 'FIGURE': {**now, 'text': 'Hasılat %70,0 arttı.'},
            'OLD': {**now, 'periods': ['2026/6'], 'text': 'Tutarlar nominaldir.'}, 'NOH': {**now, 'text': 'Tutarlar nominaldir.'}}
    assert ai.check(rows, done) == 2 and [c for c in done if done[c].get('faults')] == ['BAD', 'FIGURE']
    assert [r['c'] for r in ai.refresh_order(rows, done)] == ['OLD', 'BAD', 'FIGURE']
