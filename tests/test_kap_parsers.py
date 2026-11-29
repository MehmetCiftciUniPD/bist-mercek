"""KAP notice parsers (confirmed defects, fixed 2026-11-29).

Texts are shortened copies of public KAP notices (AKFGY, PLTUR, TBORG) and of
pdftotext output of MKK insider notices (EKSUN, TKFEN).
"""
import pytest

HEAD = ('Nakit Kar Payı Ödeme Tutar ve Oranları Pay Grup Bilgileri Ödeme 1 TL Nominal Değerli Paya Ödenecek Nakit Kar Payı - Brüt(TL) '
        '1 TL Nominal Değerli Paya Ödenecek Nakit Kar Payı - Brüt(%) Stopaj Oranı(%) 1 TL Nominal Değerli Paya Ödenecek Nakit Kar Payı - Net(TL) '
        '1 TL Nominal Değerli Paya Ödenecek Nakit Kar Payı - Net(%) ')
TAIL = ' Kar Payı Ödeme Tarihleri Ödeme Teklif Edilen Nakit Kar Payı Hak Kullanım Tarihi'


@pytest.fixture(scope='module')
def me(research):
    return research('market-events')


@pytest.fixture(scope='module')
def it(research):
    return research('insider-trades')


def test_dividend_single_group_with_payment_label(me):
    text = HEAD + 'TBORG, TRATBORG91A4 Peşin 9,5209164 952,09164 15 8,0927789 809,27789' + TAIL
    out = me.dividend(text)
    assert out['grossPerShare'] == pytest.approx(9.5209164) and out['grossPct'] == pytest.approx(952.09164)
    assert out['decision'] == 'dağıtım'


def test_dividend_prefers_traded_group(me):
    text = HEAD + ('A Grubu, İşlem Görmüyor, TREAKFG00020 Peşin 0,5000000 50 0 0,5 50 '
                   'B Grubu, AKFGY, TREAKFG00012 Peşin 0,0136764 1,36764 0 0,0136764 1,36764') + TAIL
    assert me.dividend(text)['grossPerShare'] == pytest.approx(0.0136764)


def test_dividend_instalments_use_total(me):
    text = HEAD + ('B Grubu, PLTUR, TREPLTU00028 1. Taksit 0,6087844 60,87844 15 0,5174667 51,74667 '
                   'B Grubu, PLTUR, TREPLTU00028 2. Taksit 0,6087844 60,87844 15 0,5174667 51,74667 '
                   'B Grubu, PLTUR, TREPLTU00028 TOPLAM 1,2175688 121,75688 15 1,0349334 103,49334') + TAIL
    assert me.dividend(text)['grossPerShare'] == pytest.approx(1.2175688)


def test_dividend_zero_cash_is_no_cash(me):
    text = HEAD + 'XYZ, TRAXYZXX91A4 Peşin 0 0 0 0 0' + TAIL
    assert me.dividend(text)['decision'] == 'nakit yok'


WRAPPED = """                                                                 438.888.758,   444.331.758,
  04/11/2026     5.443.000          0           5.443.000                                            73,15         84,34         74,06         84,87
                                                                      15             15
"""
NORMAL = "  07/09/2026     15.000     0     15.000     32.979.453     32.994.453     59,963     59,963     59,99     59,99\n"
DOT_DECIMAL = "08/09/2026      100.000           0          100.000     135.718.329   135.818.329       36.680        36.680        36.707        36.707\n"


def test_insider_row_with_wrapped_holdings(it):
    rows = it.pdf_rows(WRAPPED)
    assert rows == [{'date': '2026-11-04', 'buy': 5443000.0, 'sell': 0.0, 'start': None, 'end': None,
                     'startPct': 73.15, 'endPct': 74.06}]


def test_insider_row_normal_layout(it):
    (row,) = it.pdf_rows(NORMAL)
    assert (row['buy'], row['start'], row['end'], row['startPct'], row['endPct']) == (15000.0, 32979453.0, 32994453.0, 59.963, 59.99)


def test_insider_row_dot_decimal_percentages(it):
    (row,) = it.pdf_rows(DOT_DECIMAL)
    assert (row['startPct'], row['endPct']) == (36.68, 36.707)
