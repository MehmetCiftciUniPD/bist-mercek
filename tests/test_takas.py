"""takas.py: report layouts, sign evidence and the checks on OCR reads (offline; OCR is replaced by text)."""
import io
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'research'))
import takas  # noqa: E402
import pytest  # noqa: E402

KNOWN = {'TRALT', 'BIMAS'}


def test_title_covers_both_report_names():
    assert takas.TITLE.search('ANALİZ- Kurumsal Takas Değişimleri (QNB Invest)')
    assert takas.TITLE.search('ANALİZ- Kurumsal Takas Oranları Değişimi (QNB Invest)')   # 2026-12-02
    assert not takas.TITLE.search('ANALİZ- Yabancı Payı Değişimi (QNB Invest)')


def png(height, banner_at=None):
    from PIL import Image, ImageDraw
    im = Image.new('RGB', (200, height), (27, 18, 73))               # frame
    draw = ImageDraw.Draw(im)
    draw.rectangle((10, 12, 190, height - 1), fill=(255, 255, 255))  # page
    draw.text((20, 30), 'TRALT : Kurumsal takas 0.65', fill=(0, 0, 0))
    if banner_at is not None:
        draw.rectangle((10, banner_at, 190, banner_at + 15), fill=(0, 30, 91))
    out = io.BytesIO()
    im.save(out, format='PNG')
    return out.getvalue()


def test_table_part_cuts_at_the_first_banner_below_the_text():
    Image = pytest.importorskip('PIL.Image')   # the push test job has no Pillow; the analyses job installs it
    cut = takas.table_part(png(200, banner_at=120))
    assert Image.open(io.BytesIO(cut)).height == 80   # the purple frame above the page is not the banner
    assert takas.table_part(png(200)) is None


def test_share_change_needs_the_foreign_plus_funds_identity():
    value = {'t': 218.4, 'y': 217.4, 'f': 1.0}
    seven = lambda v: Counter({v: 7})
    # 2026-12-04 TRALT: 0.65% on a green cell read as 0.85% in every read and in both tables
    assert takas.share_change(value, seven(0.85), seven(0.85), seven(0.65), seven(0.0)) is None
    assert takas.share_change(value, seven(0.65), seven(0.65), seven(0.65), seven(0.0)) == 0.65
    # parts shown to two decimals: -0.13 + 0.02 next to a total of -0.12 is fine
    bimas = {'t': -377.6, 'y': -431.0, 'f': 53.1}
    assert takas.share_change(bimas, seven(0.12), seven(0.12), seven(0.13), seven(0.02)) == -0.12
    # the two tables' most common reads disagree (0.09% read as 0.0 and 0.08)
    assert takas.share_change(value, Counter({0.0: 5, 0.08: 2}), Counter({0.08: 3, 0.09: 2, 0.0: 2}),
                              seven(0.31), seven(0.22)) is None


def test_solve_allows_a_part_rounded_to_a_whole_million():
    # 2026-12-04 BIMAS: foreign "-431" + funds 53.1 next to a total of -377.6 (five reads; two read -377.8)
    minus = {'t': [12, 12], 'y': [7, 7], 'f': [0, 7]}
    got = takas.solve(Counter({378.0: 7}), Counter({377.6: 5, 377.8: 2}), Counter({431.0: 7}), Counter({53.1: 7}), minus)
    assert got == {'t': -377.6, 'y': -431.0, 'f': 53.1}


def fake_ocr(pages):
    """pages: image key -> list of texts, one per OCR setting (cycled)."""
    calls = Counter()

    def ocr(image, *config):
        texts = pages[image]
        text = texts[calls[image] % len(texts)]
        calls[image] += 1
        return text
    return ocr


SUMMARY = 'TRALT 0.63% 214.0 -0.51% -165.5 -1.11% -364.7 0.95% 329.9'
SHIFTED = 'TRALT 0.63% 214.0 -0.51% -165.5 -1.4155 -364.7 0.95% 329.9'   # "-1.11%" read without its % sign
DAILY = 'TRALT 0.58% 195.6 0.05% 18.4 0.63% 214.0'
W5 = 'TRALT 0.18% 59.0 -0.69% -224.5 -0.51% -165.5'
W10 = 'TRALT -0.01% -3.7 -1.09% -361.0 -1.11% -364.7'
W20 = 'TRALT 0.77% 265.4 0.19% 64.5 0.95% 329.9'


def test_a_shifted_row_does_not_decide_the_sign(monkeypatch):
    # 2026-12-02 TRALT: two reads of the summary row lost a % sign, their -364.7 fell into the 20-day slot and
    # its minus turned +329.9 into -329.9. All-positive parts give no sign evidence, so the period is left out.
    first = [f'{SUMMARY}\n{DAILY}'] * 5 + [f'{SHIFTED}\n{DAILY}'] * 2
    monkeypatch.setattr(takas, 'ocr', fake_ocr({b'0': first, b'1': [f'{W5}\n{W10}'], b'2': [W20]}))
    rows = takas.parse([b'0', b'1', b'2'], KNOWN, takas.LAYOUTS[4])
    assert 'w20' not in rows.get('TRALT', {})
    assert rows['TRALT']['w10'] == {'t': -364.7, 'y': -3.7, 'f': -361.0, 'tp': -1.11}


def test_three_image_layout(monkeypatch):
    # From 2026-12-04: summary table (cut from the first image), daily + 5 days, 10 + 20 days.
    pages = {b'0': [SUMMARY], b'1': [f'{DAILY}\n{W5}'], b'2': [f'{W10}\n{W20}']}
    monkeypatch.setattr(takas, 'ocr', fake_ocr(pages))
    rows = takas.parse([b'0', b'1', b'2'], KNOWN, takas.LAYOUTS[3])
    assert rows['TRALT']['w5'] == {'t': -165.5, 'y': 59.0, 'f': -224.5, 'tp': -0.51}
    assert rows['TRALT']['w10'] == {'t': -364.7, 'y': -3.7, 'f': -361.0, 'tp': -1.11}
    # the old mapping on the new layout finds no consistent block for the 10-day period
    monkeypatch.setattr(takas, 'ocr', fake_ocr(pages))
    assert 'w10' not in takas.parse([b'0', b'1', b'2'], KNOWN, takas.LAYOUTS[4]).get('TRALT', {})


def test_turkish_numbers_keep_their_format_when_the_comma_is_lost():
    # 2026-12-08 design: two decimals for a percentage, one for an amount; the OCR often drops the comma.
    assert takas.turkish('%051 205 -%2,78 -2.461,9') == [('pct', False, 0.51), ('tl', False, 20.5),
                                                       ('pct', True, 2.78), ('tl', True, 2461.9)]
    assert takas.turkish('%O017 -48') == [('pct', False, 0.17), ('tl', True, 4.8)]


def test_six_image_side_by_side_layout(monkeypatch):
    # From 2026-12-08 (values from that day's SAHOL and EKGYO rows): ARTAN left, AZALAN right in every
    # image; the summary is split over two images (daily + 5 days, 10 + 20 days), then one block per period.
    known = {'SAHOL', 'EKGYO'}
    left = {0: 'SAHOL %0,17 147,8 -%2,78 -2.461,9', 1: 'SAHOL -%4,00 -3.504,3 -%4,15 -3.803,2',
            2: 'SAHOL %0,08 68,2 %0,09 79,6 %0,17 147,8', 3: 'SAHOL -%4,75 -4.206,0 %1,97 1.744,1 -%2,78 -2.461,9',
            4: 'SAHOL -%5,43 -4.763,0 %1,44 1.258,7 -%4,00 -3.504,3', 5: 'SAHOL -%6,15 -5.635,0 %2,00 1.831,7 -%4,15 -3.803,2'}
    right = {0: 'EKGYO -%1,04 -302,3 -%3,44 -1.032,4', 1: 'EKGYO -%3,26 -1.007,5 -%2,34 -769,6',
             2: 'EKGYO -%0,18 -53,3 -%0,86 -249,0 -%1,04 -302,3', 3: 'EKGYO -%1,92 -574,4 -%1,53 -458,0 -%3,44 -1.032,4',
             4: 'EKGYO -%1,53 -474,2 -%1,72 -533,3 -%3,26 -1.007,5', 5: 'EKGYO -%0,54 -178,0 -%1,80 -591,6 -%2,34 -769,6'}
    pages = {f'{i}L'.encode(): [t] for i, t in left.items()} | {f'{i}R'.encode(): [t] for i, t in right.items()}
    monkeypatch.setattr(takas, 'ocr', fake_ocr(pages))
    monkeypatch.setattr(takas, 'halves', lambda image: [image + b'L', image + b'R'])
    rows = takas.parse([str(i).encode() for i in range(6)], known, takas.LAYOUTS[6])
    # all parts positive and no minus in any read: a plus (left out as unsettled until takas@4)
    assert rows['SAHOL']['d'] == {'t': 147.8, 'y': 68.2, 'f': 79.6, 'tp': 0.17}
    assert rows['SAHOL']['w10'] == {'t': -3504.3, 'y': -4763.0, 'f': 1258.7, 'tp': -4.0}
    assert rows['EKGYO']['w20'] == {'t': -769.6, 'y': -178.0, 'f': -591.6, 'tp': -2.34}
    assert set(rows['EKGYO']) == set(takas.PERIODS)


def test_a_stray_minus_does_not_turn_a_row_around(research):
    """2026-12-28: one read of 14 showed a minus on THYAO's ten-day change; the image says +5,865.9."""
    from collections import Counter
    takas = research('takas')
    votes = lambda v: Counter({v: 7})
    row = (votes(5865.9), votes(5865.9), votes(4164.3), votes(1701.6))
    stray = {'t': [2, 28], 'y': [0, 14], 'f': [0, 14]}
    assert takas.solve(*row, stray, clear=True) == {'t': 5865.9, 'y': 4164.3, 'f': 1701.6}
    assert takas.solve(*row, {c: [0, 14] for c in 'tyf'}, clear=True)['t'] == 5865.9          # no minus at all is a plus
    assert takas.solve(*row, {c: [13, 14] for c in 'tyf'}, clear=True)['t'] == -5865.9
    assert takas.solve(*row, {c: [4, 14] for c in 'tyf'}, clear=True) is None                 # neither: no sign, no value
    assert takas.solve(*row, {c: [0, 14] for c in 'tyf'}, section=-7, clear=True) is None     # against its own section
