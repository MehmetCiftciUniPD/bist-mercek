"""foreign-flows.week_end: the reported week across months and years, and in Şeker's font that drops "i"."""


def test_week_end(research):
    f = research('foreign-flows')
    w = lambda t: f.week_end(f.flat(t))
    assert w('TCMB verilerine göre 23 - 27 Kasım 2026 haftasında yurtdışı') == '2026-11-27'
    # 2026-12-10 reports: the week ran across November and December, both were dropped as unreadable
    assert w('TCMB ver ler ne göre 30 Kasım - 4 Aralık 2026 haftasında yurtdışı') == '2026-12-04'
    assert w('DİBS 25.000 27 Kasım-4 Aralık 2026 haftasında yurt dışı') == '2026-12-04'
    assert w('29 Aralık 2025 - 2 Ocak 2026 haftasında') == '2026-01-02'
    assert w('6 - 10 N san 2026 haftasında') == '2026-04-10'          # "Nisan" without its i
    assert w('12 - 16 Ek m 2026 haftasında') == '2026-10-16'
    assert w('BIST100 Endeksi, 27 Kasım-4 Aralık 2026 tarihleri arasında') == '2026-12-04'
    # 2026-12-17 Şeker: an en dash ("7 – 11 Aralık"); the report was skipped as unreadable
    assert w('TCMB ver ler ne göre 7 – 11 Aralık 2026 haftasında yurtdışı') == '2026-12-11'
    assert w('30 Kasım—4 Aralık 2026 haftasında') == '2026-12-04'
    assert w('30 Kasım 2026 Pazartesi') is None
