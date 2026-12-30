"""What the site knows to be wrong or missing in one company's data, as checks that pass or do not.

The page used to show the score of validate-sources.py (0-100). It looked at four things nearly every company passes, so
543 of 593 stood at 100 while the site itself knew of cut price histories and unread investments. The page now
says how many of these eight checks pass and names the ones that do not. About the data, never about the share.

  1 core rows of the newest table present      5 the money of each period known (inflation accounting)
  2 the newest period on KAP is the one used   6 short-term investments read (they belong in net debt)
  3 compared with KAP's own summary, and equal 7 prices whole: a weekly series, no jump that cuts the daily one
  4 the balance sheet adds up                  8 the share traded on each of the last 60 sessions

A check that could not be made does not pass, and its reason says so. Called by site.py; writes nothing.
"""
from datetime import date, timedelta

TOTAL = 8


def day(n):
    return (date(1970, 1, 1) + timedelta(days=n)).strftime('%d.%m.%Y')


def checks(trust, mode, card, cut, gap, zero60):
    """{'ok', 'n', 'r', 'bad'} for one company; None without a statement (financing companies the source does not cover).

    trust: data-confidence.json's entry; mode: statement_basis (tms29, nominal, unknown); card: scorecard entry;
    cut: first usable day (days since 1970) of a daily series the calculations trim (price_checks.py); gap: why the series is missing; zero60: sessions
    without a trade among the last 60, None when unknown."""
    if not trust:
        return None
    r = list(trust['reasons'])
    failed = sum(1 for v in trust['parts'].values() if v < 1)
    extra = []
    if mode not in ('tms29', 'nominal'):
        extra.append('enflasyon düzeltmesinin durumu belli değil')
    if (card or {}).get('investUnknown'):
        extra.append('kısa vadeli finansal yatırımlar okunamadı, net borç yüksek görünebilir')
    if gap:
        extra.append('haftalık fiyat serisi yok')
    elif cut:
        extra.append(f'günlük fiyat serisinde sıçrama var; tarama ve sinyal hesapları {day(cut)} sonrasını kullanır')
    if zero60 is None:
        extra.append('işlem hacmi okunamadı')
    elif zero60:
        extra.append(f'son 60 seansın {zero60} tanesinde işlem yok')
    out = {'ok': TOTAL - failed - len(extra), 'n': TOTAL, 'r': r + extra}
    # Contradicted by the filing, or a table that does not add up: worse than something that could not be checked.
    if trust['score'] <= 60 or trust['parts'].get('accounting') == 0:
        out['bad'] = 1
    return out
