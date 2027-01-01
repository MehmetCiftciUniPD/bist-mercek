"""Data health check: is every source still delivering fresh, non-empty data?

Collectors run with continue-on-error, so a broken source would otherwise go
unnoticed: the step passes and the file silently ages. For each data file this
reads the newest timestamp it carries and its record count, compares them with
a limit, and writes data/health.json (shown on the site). With --issue it also
opens, updates or closes a GitHub issue through the gh CLI (needs GH_TOKEN).
Limits are in calendar days and allow for weekends and holidays.
"""
import argparse
import json
import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import contract
from prices import returns_missing
from run_plan import SLOTS, last_slot

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = DATA / 'health.json'
ISTANBUL = timezone(timedelta(hours=3))
ISSUE_TITLE = 'Veri sağlığı uyarısı'


def newest(values):
    values = [str(v)[:16] for v in values if v]
    return max(values) if values else None


def statements_current(registry):
    """Companies shown with their newest report on KAP: in İş Yatırım's table, or read from the notice while the table follows
    (statement_basis.ahead_of_table). Hundreds of annual reports come within days in February and March."""
    import statement_basis
    shown = statement_basis.load(DATA)
    return sum(1 for c, v in registry.get('companies', {}).items()
               if v.get('status') == 'current' or v.get('status') == 'pending' and v.get('kapLatest') in (shown.get(c, {}).get('early') or []))


AI_DAYS = 14        # some 48 texts are written a night, and hundreds of companies report within days: 600 take about two weeks


def ai_current(analyses, today=None):
    """Number of AI analyses whose newest period is the company's newest period in history.json, or a newer one. A text on the report
    before counts while the new one is at most AI_DAYS old on KAP: the page folds it and says so (aitext.js)."""
    today = today or datetime.now(ISTANBUL).date()
    registry = DATA / 'statement-registry.json'
    filed = json.loads(registry.read_text()).get('companies', {}) if registry.exists() else {}
    def waiting(code, period):
        first = (filed.get(code, {}).get('periods', {}).get(period) or [None])[0]
        return bool(first) and (today - datetime.fromisoformat(first).date()).days <= AI_DAYS
    path = DATA / 'history.json'
    if not path.exists():
        return 0
    latest = {c: (v.get('periods') or [None])[-1] for c, v in json.loads(path.read_text()).get('companies', {}).items()}
    at = lambda p: tuple(map(int, p.split('/')))      # a text may already rest on a report the table does not have yet (statement_basis.ahead_of_table)
    return sum(1 for c, v in analyses.items() if isinstance(v, dict) and v.get('periods') and latest.get(c) and (at(v['periods'][-1]) >= at(latest[c]) or waiting(c, latest[c])))


# name, label, file, (newest timestamp, record count), max age in days, min records
CHECKS = [
    ('prices', 'Kapanış fiyatları (İş Yatırım)', 'market-latest.json', lambda d: (d.get('date'), len(d['companies'])), 4, 400),
    ('history', 'Haftalık fiyat geçmişi (Yahoo)', 'price-history.json', lambda d: (d.get('fetchedAt'), len(d.get('companies', {}))), 9, 400),
    ('smc', 'Smart Money okuması', 'smc-summary.json', lambda d: (d.get('date'), len(d['companies'])), 4, 400),
    ('scorecard', 'Temel analiz skor kartı', 'scorecard.json', lambda d: (d.get('priceDate'), len(d['companies'])), 4, 400),
    ('buybacks', 'Geri alımlar (KAP)', 'buybacks.json', lambda d: (newest(v['date'] for v in d['items'].values()), len(d['items'])), 5, 50),
    ('insiders', 'Yönetici ve ortak işlemleri (KAP)', 'insider-trades.json', lambda d: (newest(v.get('published') for v in d['items'].values()), len(d['items'])), 5, 50),
    ('funds', 'Fondan borsa dışı alımlar (KAP)', 'fund-transfers.json', lambda d: (newest(v['date'] for v in d['items'].values()), len(d['items'])), 30, 1),
    ('holdings', 'Tasfiyedeki fon portföyleri (Fonoloji)', 'fund-holdings.json', lambda d: (d.get('fetchedAt'), len(d.get('companies', {}))), 4, 10),
    ('events', 'Şirket olayları, devre kesici (KAP)', 'market-events.json', lambda d: (newest(v.get('date') for v in d['events'].values()), len(d['events'])), 4, 100),
    # Read on every run of insiders.py, also when no company has news about a trustee.
    ('trustees', 'Kayyım atanan şirketler (KAP)', 'trustees.json', lambda d: (d.get('checkedAt'), len(d['items'])), 5, 10),
    ('riskflags', 'Fon soruşturması kayıtları (elle derlenir)', 'risk-flags.json', lambda d: (d.get('asOf'), len(d.get('flags', {}))), 60, 1),
    ('spk', 'SPK bültenleri', 'spk-actions.json', lambda d: (newest(d['bulletins'].values()), len(d['actions'])), 14, 10),
    ('isy', 'İş Yatırım tavsiyeleri ve konsensüs', 'broker-reports.json', lambda d: (d.get('fetchedAt'), len(d.get('isy', {}))), 3, 40),
    ('calls', 'Kurumların teknik önerileri (Paratic)', 'broker-calls.json',
     lambda d: (d.get('fetchedAt'), sum(len(v['rows']) for v in d['ideas'].values())), 3, 20),
    ('foreks', 'Kurum raporları (Foreks)', 'foreks-reports.json', lambda d: (newest(v.get('date') for v in d['items'].values()), len(d['items'])), 4, 20),
    ('foreign', 'Yabancı payı (İş Yatırım)', 'foreign-ratios.json', lambda d: (d.get('date'), len(d['days'].get(d.get('date'), {}))), 5, 100,
     lambda d: d.get('checked')),
    ('takas', 'Kurumsal takas değişimi (QNB, OCR)', 'takas.json', lambda d: (max(d['days'], default=None), len(d['days'][max(d['days'])]['rows']) if d['days'] else 0), 4, 5),
    ('flows', 'Haftalık yabancı akımları (TCMB, Şeker/Bizim)', 'foreign-flows.json', lambda d: (max(d['weeks'], default=None), len(d['weeks'])), 14, 1),
    ('liquidity', 'Günlük işlem hacmi (Yahoo)', 'liquidity.json', lambda d: (d.get('generatedAt'), len(d.get('companies', {}))), 3, 400),
    ('statements', 'Mali tablo dönemleri (KAP kayıtlarıyla güncel şirketler)', 'statement-registry.json',
     lambda d: (d.get('generatedAt'), statements_current(d)), 3, 500),
    ('validation', 'KAP ile İş Yatırım uyumu (2026/9 özet tablolar)', 'validation-report.json',
     lambda d: (d.get('generatedAt'), d.get('counts', {}).get('agree', 0)), 3, 450),
    # Full statements from KAP's notices: the 2025/12 ones tell which companies use inflation accounting.
    ('kapstatements', 'KAP mali tabloları (tam bildirim)', 'kap-statements.json',
     lambda d: (d.get('generatedAt'), len(d.get('companies', {}))), 4, 500),
    ('crypto', 'Kripto günlük kapanışları', 'crypto.json', lambda d: (d.get('asOf'), len(d.get('coins', []))), 3, 100),
    # Every exchange in use agreed with CoinGecko's candles in the last run (crypto.verify).
    ('cryptocheck', 'Kripto mumlarının CoinGecko ile doğrulanması (her borsa)', 'crypto.json',
     lambda d: (d.get('asOf'), int(all((d.get('checks') or {}).get(x, {}).get('ok') for x in d['exchanges']))), 3, 1),
    ('screens', 'Literatür taramaları', 'screens.json', lambda d: (d.get('generatedAt'), len(d.get('screens', []))), 3, 15),
    ('signals', 'İndikatör laboratuvarı (bugünkü işaretler)', 'signal-lab.json', lambda d: (d.get('todayAt'), sum(1 for x in d.get('indicators', []) if x.get('ok'))), 4, 50),
    # The statistics come from the weekly full study; today's marks alone kept the 2026-12-05 study looking fresh for a week.
    ('signalstudy', 'İndikatör laboratuvarı tam çalışması (haftalık)', 'signal-lab.json',
     lambda d: (d.get('studyAsOf'), sum(1 for x in d.get('indicators', []) if x.get('ok'))), 9, 50),
    ('anomalies', 'Fiyat serisi denetimi (±%10 sınır dışı hareketler)', 'price-anomalies.json', lambda d: (d.get('generatedAt'), d.get('coverage', {}).get('shares', 0)), 3, 400),
    ('eventstudy', 'Olay çalışması (mali tablo açıklamaları)', 'event-study.json', lambda d: (d.get('generatedAt'), d.get('sample', {}).get('statements', 0)), 3, 5000),
    # Analyses are rewritten only when a company reports a new period, so the count that rests on each
    # company's latest period is the measure, not the age of the newest one.
    ('ai', 'Yapay zekâ şirket analizleri (en son döneme dayanan ya da yeni bilançosu 14 günü doldurmamış)', 'ai-analyses.json',
     lambda d: (newest(v.get('generatedAt') for v in d.values() if isinstance(v, dict)), ai_current(d)), 45, 540),
    # Four shocks: USD/TRY plus Brent, VIX and the US 10-year from FRED. One means FRED was not read (2026-12).
    ('macrolp', 'Makro şokların haftalık etkisi (yerel projeksiyon)', 'macro-lp.json', lambda d: (d.get('generatedAt'), d.get('coverage', {}).get('shocks', 0)), 9, 4),
    ('quant', 'Quant ölçüleri ve faktör testi', 'quant.json', lambda d: (d.get('generatedAt'), len(d.get('scores', {}))), 3, 300),
    ('karne', 'Kurum karnesi', 'broker-scorecard.json', lambda d: (d.get('generatedAt'), len(d['ideas'])), 3, 1),
    # Published inputs that had no freshness check (2026-12-13): the index series behind every "BIST 100'e göre" figure,
    # the panel regression, the per-company data-confidence score and the split records.
    ('benchmarks', 'Endeks, kur ve emtia serileri (BIST 100, BIST 30, banka, sınai, USD/TRY, EUR/TRY, altın, Brent, VIX, ABD 10Y)', 'benchmarks.json',
     lambda d: (d.get('asOf'), len(d.get('series', {}))), 9, 4),
    ('panel', 'Davranışsal panel regresyonu', 'panel.json', lambda d: (d.get('generatedAt'), d.get('coverage', {}).get('observations', 0)), 4, 10000),
    ('confidence', 'Şirket başına veri kontrolü', 'data-confidence.json', lambda d: (d.get('generatedAt'), len(d.get('companies', {}))), 3, 500),
    ('reportdates', 'Beklenen bilanço günleri (KAP)', 'report-dates.json', lambda d: (d.get('generatedAt'), len(d.get('companies', {}))), 4, 500),
    ('splits', 'Bölünme ve bedelsiz kayıtları', 'splits.json', lambda d: (d.get('generatedAt'), d.get('coverage', {}).get('shares', 0)), 3, 400),
    ('scale', 'İşlem gören / düzeltilmiş fiyat çarpanı', 'price-scale.json', lambda d: (d.get('generatedAt'), d.get('coverage', {}).get('shares', 0)), 3, 400),
    ('summary', 'Günlük özet', 'daily-summary.json', lambda d: (d.get('generatedAt'), 1 if d.get('facts') else 0), 3, 1),
]


def run():
    today = datetime.now(ISTANBUL)
    results = []
    for name, label, file, get, max_age, min_n, *rest in CHECKS:
        path = DATA / file
        row = {'name': name, 'label': label, 'file': file, 'maxAge': max_age, 'min': min_n}
        try:
            doc = json.loads(path.read_text())
            stamp, n = get(doc)
            seen = rest[0](doc) if rest else None
        except (OSError, ValueError, KeyError, TypeError) as e:
            results.append({**row, 'ok': False, 'problem': f'okunamadı ({type(e).__name__})'})
            continue
        age = None
        if stamp:
            day = datetime.fromisoformat(stamp[:10]).replace(tzinfo=ISTANBUL)
            age = (today - day).days
        problems = []
        if age is None:
            problems.append('tarih yok')
        elif age > max_age:
            problems.append(f'{age} gündür güncellenmedi')
        if n < min_n:
            problems.append(f'kayıt sayısı {n} (en az {min_n})')
        result = {**row, 'ok': not problems, 'latest': stamp, 'age': age, 'n': n, 'problem': ', '.join(problems) or None}
        idle = source_idle(seen, stamp, today)
        if problems and idle and n >= min_n:
            # The collector read the source recently and it offers nothing newer than what is stored: the
            # publisher has not issued a new list. Stated, not counted as a failure (no issue is opened).
            result.update(ok=True, problem=None, note=idle)
        results.append(result)
    for r in results:
        if r['name'] == 'prices' and r.get('latest'):
            stored = json.loads((DATA / r['file']).read_text())
            found = [close_missed(stored.get('fetchedAt'), today), returns_gap(stored.get('companies', []))]
            if any(found):
                r.update(ok=False, problem=', '.join(filter(None, [r.get('problem'), *found])))
    return results


def returns_gap(companies):
    """A problem when the table came without its returns (prices.py keeps those of the same close, else they stay empty)."""
    if not returns_missing(companies):
        return None
    return f"haftalık, aylık ve yılbaşı getirileri eksik ({sum(c.get('weekReturn') is not None for c in companies)}/{len(companies)} hissede var)"


def close_missed(fetched_at, now):
    """A problem when the İş Yatırım table was last read before the latest weekday close slot (run_plan 'close').

    The date of market-latest.json alone cannot show it: on 2026-12-10 the close run's prices.py failed, the
    previous session's prices stayed and the 4-day limit passed them. A holiday is not a miss: prices.py still
    runs and stamps fetchedAt (the session date stays, prices.session_date)."""
    if not fetched_at:
        return None
    slot = last_slot(now.astimezone(timezone.utc), *SLOTS['close'])
    at = datetime.fromisoformat(fetched_at)
    if at >= slot:
        return None
    return f"son kapanıştan sonra okunmadı (son okuma {at.astimezone(ISTANBUL):%d.%m %H:%M})"


def source_idle(seen, stamp, today, within=3):
    """A note when the source was checked within `within` days and its newest item is not newer than ours."""
    if not seen or not seen.get('at') or not stamp:
        return None
    at = datetime.fromisoformat(seen['at'])
    latest = seen.get('sourceLatest')
    if (today - at).days > within or not latest or latest[:10] > stamp[:10]:
        return None
    return f"kaynak {latest[:10]} tarihinden beri yeni liste yayımlamadı (son denetim {seen['at'][:10]})"


def issue(results):
    bad = [r for r in results if not r['ok']]
    found = subprocess.run(['gh', 'issue', 'list', '--state', 'open', '--search', f'"{ISSUE_TITLE}" in:title', '--json', 'number'],
                           capture_output=True, text=True)
    numbers = [i['number'] for i in json.loads(found.stdout or '[]')] if found.returncode == 0 else []
    if not bad:
        for number in numbers:
            subprocess.run(['gh', 'issue', 'close', str(number), '--comment', 'Tüm kaynaklar yeniden güncel.'])
        return
    body = '\n'.join(['Aşağıdaki kaynaklar beklenen sürede güncellenmedi ya da boş geldi. Kaynak sitesi değişmiş olabilir; '
                      'ilgili betiği (research/) çalıştırıp çıktısına bakın.', '',
                      *[f"- **{r['label']}** (`data/{r['file']}`): {r['problem']}" for r in bad], '',
                      f"Son kontrol: {datetime.now(ISTANBUL).strftime('%d.%m.%Y %H:%M')}"])
    if numbers:
        subprocess.run(['gh', 'issue', 'edit', str(numbers[0]), '--body', body])
    else:
        subprocess.run(['gh', 'issue', 'create', '--title', ISSUE_TITLE, '--body', body])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--issue', action='store_true', help='Open/update/close the GitHub issue')
    args = parser.parse_args()
    results = run()
    bad_n = sum(1 for r in results if not r['ok'])
    meta = contract.envelope('BIST', as_of=datetime.now(ISTANBUL).date(), sources=['data/*.json (depodaki kesitler)'],
                             coverage={'checks': len(results), 'ok': len(results) - bad_n},
                             validation='passed' if not bad_n else 'failed' if bad_n > len(results) / 4 else 'partial',
                             methodology='health@1', limitations=['Tazelik ve boyut denetimidir; değerlerin doğruluğunu ölçmez.'])
    OUT.write_text(json.dumps({**meta, 'checkedAt': datetime.now(ISTANBUL).isoformat(timespec='minutes'), 'checks': results},
                              ensure_ascii=False, indent=1) + '\n')
    bad = [r for r in results if not r['ok']]
    for r in results:
        print(('✓' if r['ok'] else '⚠'), r['label'], r.get('latest'), r.get('n'), r.get('problem') or '')
    if args.issue and os.environ.get('GH_TOKEN'):
        issue(results)
    print(f'{len(results) - len(bad)}/{len(results)} kaynak sağlıklı')


if __name__ == '__main__':
    main()
