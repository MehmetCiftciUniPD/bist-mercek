"""AI analyses: missing ones first, then those written before the company's newest period."""


def test_refresh_order(research):
    ai = research('ai-analyses')
    rows = [{'c': 'A', 'h': {'p': ['2026/9']}, 'mc': 5}, {'c': 'B', 'h': {'p': ['2026/9']}, 'mc': 9},
            {'c': 'C', 'h': {'p': ['2026/9']}, 'mc': 1}, {'c': 'D', 'h': {'p': ['2026/6']}, 'mc': 3}, {'c': 'E'}]
    done = {'A': {'periods': ['2026/6']}, 'C': {'periods': ['2026/9'], 'basis': ai.BASIS, 'tags': True}, 'D': {'periods': ['2026/6']}}
    # B has none, A rests on an older period, D was written before the figures were in one purchasing power.
    assert [r['c'] for r in ai.refresh_order(rows, done)] == ['B', 'A', 'D']


def test_texts_with_part_of_the_revenue_are_rewritten_early(research):
    ai = research('ai-analyses')
    rows = [{'c': c, 'h': {'p': ['2026/9'], 'v': v}, 'mc': m} for c, v, m in (('BIG', {}, 9), ('ARM', {'financeRevenue': [5.0]}, 1), ('NEW', {'financeRevenue': [5.0]}, 2))]
    done = {'BIG': {'periods': ['2026/9']}, 'ARM': {'periods': ['2026/9'], 'basis': ai.BASIS}, 'NEW': {'periods': ['2026/9'], 'basis': ai.BASIS, 'tags': True}}
    assert [r['c'] for r in ai.refresh_order(rows, done)] == ['ARM', 'BIG']


def test_period_tags_stay_readable(research):
    ai = research('ai-analyses')
    year, nine = '[2025 yıl sonu, 12 ay]', '[2026/9 ara dönem, ilk 9 ay kümülatif]'
    assert ai.label('2025/12') == year[1:-1] and ai.label('2026/9') == nine[1:-1]     # the tags the prompt really uses
    assert ai.plain_tags(f'- {year} · nominal TL: varlıklar 5,0') == '- 2025 yıl sonu · nominal TL: varlıklar 5,0'
    assert ai.plain_tags(f'Marj %22,1 {year}, %16,8 {nine}.') == 'Marj %22,1 (2025 yıl sonu), %16,8 (2026/9, ilk 9 ay).'
    assert ai.plain_tags(f'2025 yıl sonu {year} hasılat 5,0') == '2025 yıl sonu hasılat 5,0'
    assert ai.plain_tags('Fiyat 5,0 [Piyasa (2026-12-25)] TL [eksik]') == 'Fiyat 5,0 TL [eksik]'
    # another period in between: the tag stays; a tag with other words keeps them
    assert ai.plain_tags(f'2025 yıl sonu %10, 2026/9 döneminde %12 {year}').endswith('%12 (2025 yıl sonu)')
    assert ai.plain_tags('Marj %5 [2025 yıl sonu, 12 ay ve 2024 yıl sonu]') == 'Marj %5 (2025 yıl sonu, 12 ay ve 2024 yıl sonu)'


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


def test_prompt_says_where_the_profit_behind_the_pe_comes_from(research):
    ai = research('ai-analyses')
    def text(operating):
        h = {'g': 'XI_29', 'basis': 'Konsolide', 'm': 'tms29', 'p': ['2025/9', '2025/12', '2026/9'], 'k': [1.3, 1.2, 1.0],
             'v': {'coreOperating': operating, 'pretax': [70.0, 100.0, 95.0], 'netIncome': [60.0, 90.0, 80.0]}}
        return ai.prompt({'c': 'AAA', 'n': 'Aaa', 'h': h}, {'priceDate': '2026-12-25'})
    own, outside = text([70.0, 100.0, 90.0]), text([5.0, 10.0, 8.0])
    assert 'Son 12 ay, 2026/9 itibarıyla · bugünkü parayla' in own and 'Net kâr (ana ortaklık)=110,0' in own    # 80 + 108 - 78
    assert 'çoğu ana işten değil' in outside and 'çoğu ana işten değil' not in own


PAIR, OTHER = ('975.710,7', '12.345,6', '1.234,5', '88.001,2'), ('655.111,2', '43.210,9', '7.654,3')


def test_a_reply_with_invented_figures_is_refused(research):
    ai = research('ai-analyses')
    body = '## Özet\n' + 'Şirketin durumu iyi. ' * 60 + '\n## Sırada neye bakmalı\n2026 yılında marj %%12,5. '
    given = 'Hasılat=SEP; Net kâr=SEN; Borç=SED; Nakit=SEC'
    for new, old in (('SEP', PAIR[0]), ('SEN', PAIR[1]), ('SED', PAIR[2]), ('SEC', PAIR[3])):
        given = given.replace(new, old)
    body = body.replace('%%', '%')
    assert ai.usable(body + 'Hasılat ' + PAIR[0] + ', net kâr ' + PAIR[1], 'stop', given)
    invented = body + 'Hasılat ' + OTHER[0] + ', net kâr ' + OTHER[1] + ', borç ' + OTHER[2]
    assert ai.strange_numbers(invented, given) == (list(OTHER), 3)
    assert ai.strange_numbers(f'{OTHER[0]} ve yine {OTHER[0]}, 30.09.2026, %12,5', given) == ([OTHER[0]], 1)
    assert not ai.usable(invented, 'stop', given) and not ai.usable('', 'length', given)


def test_thinking_is_off_where_it_can_be(research):
    ai = research('ai-analyses')
    assert ai.thinking('nvidia/nemotron-3.5-super-vl:free') == {'enabled': False}
    assert ai.thinking('z-ai/glm-5.3:free')['effort'] == 'low'      # reasoning is mandatory there


def test_texts_that_contradict_the_page_come_before_other_old_ones(research):
    ai = research('ai-analyses')
    v = {'shortDebt': [10.0], 'longDebt': [30.0], 'cash': [5.0], 'shortInvestments': [20.0]}
    row = lambda c, mc, px=10.0: {'c': c, 'mc': mc, 'px': px, 'h': {'p': ['2026/9'], 'v': v}}
    entry = lambda text, **k: {'periods': ['2026/9'], 'tags': True, 'basis': 'kap-power@2', 'text': text, **k}
    rows = [row('BIG', 9), row('DEBT', 2), row('FELL', 1), row('NEW', 5)]
    done = {'BIG': entry('Net borç 15,0 milyon TL'), 'DEBT': entry('Net borç 35,0 milyon TL'),
            'FELL': entry('Fiyat 25,0 TL'), 'NEW': entry('Fiyat 10,1 TL', basis=ai.BASIS)}
    assert [r['c'] for r in ai.refresh_order(rows, done)] == ['DEBT', 'FELL', 'BIG']
    assert ai.contradicts(row('X', 1), entry('Fiyat 10,0 TL', basis=ai.BASIS, px=15.0))      # the stored price counts first
    assert [ai.price_in(t) for t in ('116,0', '39.24', '1.234,5', '1.234')] == [116.0, 39.24, 1234.5, 1234.0]
