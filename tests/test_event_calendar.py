"""KAP's date fields and the calendar made from them."""
import pytest

HEAD = 'Kar Payı Dağıtımı Konusu Görüşüldü mü? {} ... Net(%) A Grubu, İşlem Görmüyor, TREAAAA00028 1. Taksit 0,90 90 15 0,8 80 B Grubu, AAA, TREAAAA00036 {} '
TAIL = 'Kar Payı Ödeme Tarihleri Ödeme Teklif Edilen (1) Kesinleşen (2) Ödeme Tarihi (3) Kayıt Tarihi (4) {} (1) Kar payının ödeneceği 01.01.2020'


@pytest.fixture(scope='module')
def me(research):
    return research('market-events')


@pytest.fixture(scope='module')
def ec(research):
    return research('event_calendar')


def test_instalments(me):
    text = HEAD.format('Görüşüldü', '1. Taksit 0,02 2 15 0,017 1,7 B Grubu, AAA, TREAAAA00036 2. Taksit 0,03 3 15 0,02 2') + \
        TAIL.format('1. Taksit 04.08.2026 06.08.2026 05.08.2026 2. Taksit 18.02.2027 22.02.2027 19.02.2027')
    assert me.dividend_days(text) == [
        {'part': '1. Taksit', 'ex': '2026-08-04', 'pay': '2026-08-06', 'record': '2026-08-05', 'gross': 0.02, 'firm': True},
        {'part': '2. Taksit', 'ex': '2027-02-18', 'pay': '2027-02-22', 'record': '2027-02-19', 'gross': 0.03, 'firm': True}]


def test_proposal_and_unreadable_rows(me):
    one = lambda decided, days: me.dividend_days(HEAD.format(decided, 'Peşin 0,26 26 15 0,22 22') + TAIL.format('Peşin ' + days))
    assert one('Görüşülmedi', '26.11.2026 30.11.2026 27.11.2026')[0]['firm'] is False
    assert one('Görüşülmedi', '25.12.2026 25.12.2026 29.12.2026 28.12.2026')[0]['firm'] is True   # a confirmed date is there
    assert one('Görüşüldü', '30.11.2026 26.11.2026 27.11.2026') == []                             # dates out of order: not read
    assert one('Görüşüldü', '26.11.2026 30.11.2026') == []                                        # which two of three is not known
    assert me.dividend_days('Kar dağıtılmamasına karar verildi') == []


def test_rights_days(me):
    out = me.capital('%100 bedelsiz Bedelsiz Pay Alma Hakkı Kullanım Başlangıç Tarihi 10.12.2026 Rüçhan Hakkı Kullanımı Başlangıç Tarihi 10.12.2026 '
                     'Rüçhan Hakkı Kullanımı Bitiş Tarihi 24.12.2026')
    assert (out['bonusFrom'], out['rightsFrom'], out['rightsTo']) == ('2026-12-10', '2026-12-10', '2026-12-24')
    assert 'bonusFrom' not in me.capital('Bedelsiz Pay Alma Hakkı Kullanım Başlangıç Tarihi Hakkında')


def test_rates_come_from_the_total_row(me):
    head = 'Toplam Bedelsiz Pay Alma Oranı (%) '
    row = 'TOPLAM 355.000.000 266.367.619,600 75,03313 208.632.380,400 58,76968 475.000.000,000 133,80281 Bedelsiz'
    assert me.form_rate(head + row, 'Toplam Bedelsiz Pay Alma Oranı (%)', slice(-2, None)) == 133.80281
    rights = 'Rüçhan Hakkı Kullanım Oranı (%) TOPLAM 100.000.000 100.000.000,000 100,00000 269.072,268'
    assert me.form_rate(rights, 'Rüçhan Hakkı Kullanım Oranı (%)', slice(1, 3)) == 100
    assert me.form_rate(rights.replace('100,00000', '40,00000'), 'Rüçhan Hakkı Kullanım Oranı (%)', slice(1, 3)) is None   # does not add up


def day(ex, pay='2027-02-22', **more):
    return {'part': 'Peşin', 'ex': ex, 'pay': pay, 'record': pay, 'gross': None, 'firm': True, **more}


def test_newest_notice_moves_the_day(ec):
    base = {'kind': 'dividends', 'codes': ['AAA', 'NOTLISTED'], 'decision': 'dağıtım', 'grossPerShare': 0.5}
    old, new = {**base, 'date': '2026-12-01', 'days': [day('2027-01-05')], 'url': 'o'}, {**base, 'date': '2026-12-20', 'days': [day('2027-02-18')], 'url': 'n'}
    out = ec.dividends([old, new], {'AAA'}, '2026-12-30')
    assert [(x['c'], x['d'], x['g'], x['u']) for x in out] == [('AAA', '2027-02-18', 0.5, 'n')]
    assert ec.dividends([old, {**new, 'decision': 'dağıtmama', 'days': []}], {'AAA'}, '2026-12-30') == []      # called off
    assert len(ec.dividends([old, {**new, 'grossPerShare': 0.2}], {'AAA'}, '2026-12-30')) == 2                # another dividend
    assert ec.dividends([new], {'AAA'}, '2027-02-19') == []


def test_rights_stay_until_their_last_day(ec):
    e = {'kind': 'capital', 'codes': ['AAA'], 'date': '2026-12-04', 'bonusFrom': '2026-12-10', 'rightsFrom': '2026-12-10', 'rightsTo': '2027-01-04', 'rightsRate': 100.0, 'url': 'u'}
    assert [(x['k'], x['to']) for x in ec.capital([e], {'AAA'}, '2026-12-30')] == [('rights', '2027-01-04')]
    assert ec.capital([e], {'AAA'}, '2027-01-05') == []


def test_next_report(research):
    rd = research('report_dates')
    rows = rd.windows([{'kapTitle': 'ÖRNEK A.Ş.', 'subject': 'Finansal Rapor', 'ruleTypeTerm': 'Yıllık', 'year': 2026, 'startDate': '01.01.2027', 'endDate': d}
                       for d in ('01.03.2027', '11.03.2027')] + [{'kapTitle': 'ÖRNEK A.Ş.', 'subject': 'Faaliyet Raporu', 'startDate': '01.01.2027', 'endDate': '01.02.2027'}],
                      [{'name': 'Örnek A.Ş.', 'codes': ['AAA']}])['AAA']
    assert [r['until'] for r in rows] == ['2027-03-11']                       # consolidated and separate: one row, the later day
    assert rd.next_report(rows, ['2026-03-04T18:10', '2026-11-05T18:00'], '2026-12-30')['last'] == '2026-03-04'
    assert rd.next_report(rows, ['2027-02-10T18:10'], '2027-02-11') is None    # filed
    assert rd.next_report(rows, [], '2027-03-12') is None


FORM = {'bedelsiz': 'Bedelsiz Sermaye Artırımı Pay Grup Bilgileri Toplam Bedelsiz Pay Alma Tutarı (TL) Toplam Bedelsiz Pay Alma Oranı (%) TOPLAM 100 150,000 150,00000 150,000 150,00000 ',
        'bedelli': 'Bedelli Sermaye Artırımı (Rüçhan hakkı kullandırılarak) Pay Grup Bilgileri Rüçhan Hakkı Kullanım Oranı (%) TOPLAM 100 50,000 50,00000 ',
        'tahsisli': 'Bedelli Sermaye Artırımı (Tahsisli) Pay Grup Bilgileri Rüçhan Hakkı Kullandırılmadan Tahsisli Artırılacak Sermaye (%) TOPLAM 120.000.000 4.800.000,000 4,00000 ',
        'halka arz': 'Bedelli Sermaye Artırımı (Diğer) Pay Grup Bilgileri Rüçhan Hakkı Kullandırılmadan Borsa‘da Halka Arz Yöntemiyle Artırılacak Sermaye (%) TOPLAM 100 25,000 25,00000 ',
        'azaltım': 'Sermaye Azaltımı Pay Grup Bilgileri '}


def test_the_form_says_what_kind_of_capital_notice_it_is(me):
    kinds = {k: me.capital(t) for k, t in FORM.items()}
    assert {k: v['type'] for k, v in kinds.items()} == {k: k for k in FORM}
    assert kinds['tahsisli']['privatePct'] == 4 and 'rightsPct' not in kinds['tahsisli']      # OTKAR: no shareholder pays
    # The words of the explanation change nothing: a rights issue whose text mentions an earlier bonus issue is no bonus.
    talk = me.capital(FORM['bedelli'] + 'Ek Açıklamalar %200 oranında bedelsiz artırım daha önce tamamlanmıştır, tahsisli satış yoktur')
    assert talk['type'] == 'bedelli' and talk['rightsPct'] == 50 and 'bonusPct' not in talk and 'parts' not in talk
    both = me.capital(FORM['bedelsiz'] + FORM['bedelli'])
    assert both['type'] == 'bedelsiz' and both['parts'] == ['bedelsiz', 'bedelli'] and (both['bonusPct'], both['rightsPct']) == (150, 50)
    assert me.capital('Şirketimizin tahsisli sermaye artırımı bedelli olarak')['type'] == 'tahsisli'    # no form: the words


def test_a_withdrawn_process_has_no_coming_days(ec):
    planned = {'kind': 'capital', 'codes': ['AAA'], 'type': 'bedelsiz', 'bonusFrom': '2027-01-20', 'bonusRate': 100, 'date': '2026-12-01', 'url': 'o'}
    gone = {'kind': 'capital', 'codes': ['AAA'], 'type': 'bedelsiz', 'ended': 'withdrawn', 'date': '2026-12-20', 'url': 'n'}
    assert len(ec.capital([planned], {'AAA'}, '2026-12-30')) == 1
    assert ec.capital([planned, gone], {'AAA'}, '2026-12-30') == []
    assert len(ec.capital([planned, {**gone, 'type': 'tahsisli'}], {'AAA'}, '2026-12-30')) == 1      # another process
