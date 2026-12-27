"""fund-holdings.py: the list on fonoloji.com/spk-tasfiye as it is since 2026-12-25 (two rows, icons removed)."""

ROWS = """<a class="ls ls-t" href="/hisse/YKBNK"><span class="ls-kim"><span class="logo" style="--b:42px"></span><span class="ad"><span class="ls-ad"><b>YKBNK</b></span><i><span>Yapı ve Kredi Bankası</span></i></span></span><span class="ls-h"><span class="fy">33,00<!-- --> ₺</span></span><span class="ls-h"><span class="dg arti">+⁠%0,43</span></span><span class="ls-h"><span><span class="dg eksi">−⁠%4,8</span></span></span><span class="ls-h s">108,7 mn ₺</span><span class="ls-h">3,3 mn</span><span class="ls-h">4</span><span class="ls-h"><span class="fs tsf-c "><b>%0,04</b><span><i style="width:3%"></i></span></span></span><span class="ls-h"><span title="Sermayeye oranı %38,5">3,26 mlr</span></span><span class="ls-h"><span class="fs tsf-c "><b>%0,10</b><span><i style="width:3%"></i></span></span></span><span class="ls-tel"><span class="ls-sag"><b>108,7 mn ₺</b><i>16 Eyl’den <span class="dg eksi">−⁠%4,8</span></i></span></span></a>
<a class="ls ls-t" href="/hisse/DAGI"><span class="ls-kim"><span class="logo" style="--b:42px"></span><span class="ad"><span class="ls-ad"><b>DAGI</b></span><i><span>Dagi Giyim Sanayi ve Ticaret</span></i></span></span><span class="ls-h"><span class="fy">4,48<!-- --> ₺</span></span><span class="ls-h"><span class="dg arti">+⁠%0,22</span></span><span class="ls-h"><span><span class="dg eksi">−⁠%50,0</span></span></span><span class="ls-h s">45,2 mn ₺</span><span class="ls-h">10,1 mn</span><span class="ls-h">1</span><span class="ls-h"><span class="fs tsf-c "><b>%2,5</b><span><i style="width:6.309375%"></i></span></span></span><span class="ls-h"><span title="Sermayeye oranı %28,1">112,5 mn</span></span><span class="ls-h"><span class="fs tsf-c "><b>%9,0</b><span><i style="width:8.969524364616424%"></i></span></span></span><span class="ls-tel"><span class="ls-sag"><b>45,2 mn ₺</b><i>16 Eyl’den <span class="dg eksi">−⁠%50,0</span></i></span></span></a>"""


def test_the_list_is_read(research):
    rows = research('fund-holdings').parse(ROWS)
    assert rows['YKBNK'] == {'name': 'Yapı ve Kredi Bankası', 'lots': 3300000, 'funds': 4, 'capital': 0.04, 'floatRatio': 0.1, 'value': 108700000}
    assert rows['DAGI']['lots'] == 10100000 and rows['DAGI']['capital'] == 2.5 and rows['DAGI']['floatRatio'] == 9.0


def test_a_row_without_its_ten_cells_is_left_out(research):
    assert research('fund-holdings').parse(ROWS.replace('%2,5', '—')).keys() == {'YKBNK'}
