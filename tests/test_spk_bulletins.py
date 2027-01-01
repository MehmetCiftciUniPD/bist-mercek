"""spk-bulletins.py: the year changes with the calendar (until 2027-01-01 only 2026 was read)."""
from datetime import datetime
from urllib.error import HTTPError

import pytest


@pytest.fixture(scope='module')
def spk(research):
    return research('spk-bulletins')


def page(*names):
    return ''.join(f'<a href="https://spk.gov.tr/data/6ab6a3da8f95db209cdba151/{n}.pdf">' for n in names).encode()


def test_the_new_year_is_read_beside_the_last_one(spk):
    asked = []
    site = {'2026': page('2026-93', '2026-94'), '2026?s=2': page('2026-1'), '2027': page('2027-1')}
    def read(url):
        name = url.split('/')[-1].replace('-yili-spk-bultenleri', '')
        asked.append(name)
        return site.get(name, b'<h1>404</h1>')
    got = spk.bulletins({'2026-93': '2026-12-29'}, datetime(2027, 1, 8), read)
    assert sorted(got, key=spk.order) == ['2026-1', '2026-93', '2026-94', '2027-1']
    asked.clear()
    assert set(spk.bulletins({'2026-94': '', '2027-1': ''}, datetime(2027, 1, 15), read)) == {'2027-1'} and '2026' not in asked


def test_a_year_without_a_page_yet(spk):
    def read(url):
        if '2027' in url:
            raise HTTPError(url, 404, 'Not Found', None, None)
        return page('2026-94') if '?' not in url else b''
    assert set(spk.bulletins({'2026-94': ''}, datetime(2027, 1, 1), read)) == {'2026-94'}
    with pytest.raises(HTTPError):                      # the page of the stored year must be there
        spk.bulletins({'2027-1': ''}, datetime(2027, 2, 1), read)


def test_a_page_that_repeats_ends_the_reading(spk):
    assert set(spk.bulletins({}, datetime(2026, 12, 31), lambda url: page('2026-94'))) == {'2026-94'}


def test_the_date_is_of_the_bulletins_year(spk):
    assert spk.issued('2027-1', 'Karar 31.12.2026 ... SPK Bülteni 2027/1 07/01/2027') == '2027-01-07'
    assert spk.issued('2026-94', '2026/94 31/12/2026') == '2026-12-31' and spk.issued('2027-1', 'tarih yok') is None
