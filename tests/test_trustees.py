"""Trustees and general notices read from KAP (trustees.py, insiders.py)."""
import pytest


@pytest.fixture(scope='module')
def trustees(research):
    return research('trustees')


@pytest.fixture(scope='module')
def insiders(research):
    return research('insiders')


@pytest.mark.parametrize('text, expected', [
    # KONTR, 2026-10-30
    ('İstanbul 10. Sulh Ceza Hakimliğinin 26.10.2026 tarihli kararıyla Tasarruf Mevduatı Sigorta Fonu (Fon) Şirketimize kayyım olarak atanmıştır.', 'yonetim'),
    # ALVES, 2026-09-17 and -25
    ("Sulh Ceza Hâkimliği'nin 16.09.2026 tarihli kararı ile Şirketimize yönetim kayyımı atanmasına karar verildiği Şirketimize tebliğ edilmiştir.", 'yonetim'),
    ('Şirketimiz yönetiminin ilgili hükümler uyarınca Tasarruf Mevduatı Sigorta Fonu (TMSF) tarafından kayyımlık yetkileriyle yönetilmesine karar verilmiştir.', 'yonetim'),
    ('ŞİRKETİMİZE KAYYIM ATANMIŞTIR.', 'yonetim'),
    # PRKME, 2026-01-16: the management trustee is replaced by a supervising one; the word "kaldırılmasına" does not lift it
    ('Şirketimiz ile hakim ortağı Park Holding A.Ş. hakkında uygulanmakta olan yönetim kayyımlığı tedbirinin kaldırılmasına, Fonun Denetim Kayyımı olarak atanmasına karar verilmiştir.', 'denetim'),
    ('Şirketimiz hakkındaki yönetim kayyımı atanmasına ilişkin tedbirin denetim kayyımı olarak değiştirilmesine', 'denetim'),
    # PRKME 2026-03-09, GOKNR 2026-08-17
    ('Şirketimiz ile hakim ortağı hakkında daha önce uygulanmakta olan denetim kayyımlığı tedbirinin kaldırılmasına karar verilmiştir.', 'kalkti'),
    ("Şirketimize Tasarruf Mevduatı Sigorta Fonu'nun yönetim kayyımı olarak atanmasına karar verilmiş olup, aynı gün Şirketimiz hakkında verilen yönetim kayyımı atama kararı kaldırılmıştır.", 'kalkti'),
    # CRDFA, DOGUB: the owner's trustee, not the company's
    ("toplam ortaklık payı %29,05 olan Altınbaş Holding A.Ş.'ye Tasarruf Mevduatı Sigorta Fonu'nun Kayyım olarak atandığı bilgisini", 'ortak'),
    ('ana hissedarımız Doğusan Yatırım yönetiminin TMSF tarafından kayyımlık yetkileriyle yürütülmesine karar verildiği öğrenilmiştir.', 'ortak'),
    # USHOL: a trustee who may only call the general assembly; a denial; a subsidiary
    ('yalnızca genel kurulu toplantıya çağırmak amacıyla sınırlı yetkili kayyum atanmasına karar verilmiştir.', None),
    ('Şirketimize kayyım atandığı yönündeki haberler asılsızdır.', None),
    ("Bağlı ortaklığımız X A.Ş.'ye kayyım atanmıştır.", None),
    ('Tasarruf Mevduatı Sigorta Fonu tarafından yapılacak ihale', None),
    ('Şirketimiz hakkındaki kayyım tedbiri kaldırılmıştır.', 'kalkti'),
    ('Şirketimizdeki kayyımlık görevi sona ermiştir.', 'kalkti'),
    ('Şirketimiz üzerindeki TMSF kayyımlığı kaldırıldı.', 'kalkti'),
    ('Şirketimiz hakkındaki kayyım tedbirinin sona erdirilmesine karar verilmiştir.', 'kalkti'),
    ('Şirketimize kayyım atanması kararı istinaf mahkemesince iptal edilmiştir.', 'kalkti'),
    ('Şirketimize kayyım atanmasına ilişkin kararın kaldırılması talebimiz reddedilmiştir.', None),
    ('Şirketimize kayyım atanması talebi mahkemece reddedilmiştir.', None),
    ('Şirketimize yönetim kayyımı atanması talebiyle dava açıldığı öğrenilmiştir.', None),
    ('Şirketimize kayyım atanmasına ilişkin herhangi bir karar bulunmamaktadır.', None),
    ('Şirketimize kayyım atanacağı yönünde haberler doğru değildir.', None),
    (None, None),
])
def test_what_a_notice_says(trustees, text, expected):
    assert trustees.status(text) == expected


def test_the_newest_notice_decides(trustees):
    def item(date, status, code='AAA'):
        return {'codes': [code], 'date': f'{date}T10:00', 'status': status, 'url': f'u{date}'}
    items = {'1': item('2026-01-10', 'yonetim'), '2': item('2026-01-20', 'yonetim'), '3': item('2026-03-01', 'ortak'),
             '4': item('2026-01-10', 'yonetim', 'BBB'), '5': item('2026-02-01', 'kalkti', 'BBB'),
             '6': item('2026-01-10', 'yonetim', 'CCC'), '7': item('2026-04-01', 'denetim', 'CCC')}
    now = trustees.current(items)
    assert now['AAA'] == {'status': 'yonetim', 'since': '2026-01-10', 'date': '2026-01-20', 'url': 'u2026-01-10'}
    assert 'BBB' not in now
    assert (now['CCC']['status'], now['CCC']['since']) == ('denetim', '2026-04-01')


def test_page_script_is_not_text(trustees):
    assert trustees.prose('Kamuoyuna sunulur. 38:["$","$L42",null,{"lang":"tr"}]') == 'Kamuoyuna sunulur.'
    assert trustees.prose('MAĞAZALARI A.Ş.","signDate":"26.10.2026"').startswith('MAĞAZALARI A.Ş.')
    assert trustees.prose('Saat 17:30: "Esas Sözleşme" değişti.') == 'Saat 17:30: "Esas Sözleşme" değişti.'


def test_company_name_is_not_the_notice(insiders):
    # BIZIM's name holds "TOPTAN SATIŞ", one of the off-exchange words; a board appointment is not a fund sale.
    text = 'Gönderim Tarihi BİZİM TOPTAN SATIŞ MAĞAZALARI A.Ş. oda_ExplanationTextBlock| Genel Müdür atanmıştır. 37:["$","div",null,{}]'
    assert insiders.relevant(text) == ''
    assert insiders.section(text) == 'Genel Müdür atanmıştır.'
    sold = text.replace('Genel Müdür atanmıştır.', 'Paylar borsa dışında devredildi. Pursuant to the law')
    assert insiders.relevant(sold.replace('borsa dışında', 'borsa dışı işlemle')) == 'Paylar borsa dışı işlemle devredildi.'


def test_general_subject_under_both_titles(insiders):
    def page(name):
        return rf'{{\"subject\":\"Konu\",\"summary\":\"x\"}},{{\"subject\":\"{name}\",\"subjectOid\":\"srp1\"}},{{\"subject\":\"Genel Kurul\",\"subjectOid\":\"z9\"}}'
    pattern = r'Özel Durum Açıklaması(?:\s*\(Genel\))?'
    for name in ('Özel Durum Açıklaması', 'Özel Durum Açıklaması (Genel)'):
        assert insiders.subjects_named(pattern, page(name)) == ['srp1']


def test_a_cut_answer_is_asked_again_in_halves(insiders, monkeypatch):
    import io
    import json
    asked = []

    def answer(request, timeout):
        body = json.loads(request.data)
        asked.append((body['fromDate'], body['toDate']))
        return io.BytesIO(json.dumps([{}] * (4 if body['fromDate'] != body['toDate'] else 1)).encode())
    monkeypatch.setattr(insiders, 'LIMIT', 4)
    monkeypatch.setattr(insiders, 'urlopen', answer)
    assert len(insiders.search([], '2026-11-02', '2026-11-05')) == 4
    assert asked[0] == ('2026-11-02', '2026-11-05') and ('2026-11-05', '2026-11-05') in asked and len(asked) == 7
