"""Which companies the operating-business screens leave out (screens.OPERATING_TESTS)."""

# The financial sector names in data/market-latest.json on 2026-12-27.
SOURCE = {'Bankacılık', 'Sigorta', 'Aracı Kurumlar', 'Fin.Kiralama ve Faktoring', 'Varlık Yönetim',
          'Holdingler', 'GYO', 'Yatırım Ortaklıkları'}


def test_sector_names_are_the_sources(research):
    """'Faktoring' and 'Finansal Kiralama' matched no company, so leasing and factoring stayed in the screens."""
    sc = research('scorecard')
    assert sc.BANK_SECTORS | sc.FINANCIAL_SECTORS | sc.HOLDING_SECTORS == SOURCE


def test_a_holding_keeps_only_its_price_ratios_and_share_issues(research):
    ratios = {'f': 9, 'z': 5.0, 'm_rest': -1.0, 'sgi': 1.0, 'gp': 1.0, 'acc': -.1, 'ey': .4, 'roc': .9, 'pe': 5.0, 'pb': .4, 'cr': 2.0, 'issue': 0.0}
    assert research('screens').without_operating_tests(ratios) == {'pe': 5.0, 'pb': .4, 'cr': 2.0, 'issue': 0.0}
