"""Cross-source validation and a data-confidence score for every company's statements.

Offline: reads data/kap-summary-2026-09.json (primary: KAP's own summary
tables), data/history.json (secondary: İş Yatırım's statement tables, as
stored), data/statement-registry.json (publication record).

Cross-source: for the period both sources hold, each metric is compared with
a tolerance of 0.5% or 1 million TL, whichever is larger. Results per metric:
agree, differ, missing_primary, missing_secondary. A difference on a company
whose KAP summary is standalone ("konsolide olmayan") notes that basis as a
possible cause (172 such summaries all agree, so the basis alone is no
reason to skip the comparison). The primary value is never replaced.

Accounting consistency (latest stored period): assets = current + non-current
liabilities + equity within 0.5%; no infinite values; no repeated periods.

Data confidence (0-100, about the data, not the investment):
  completeness       25  share of core fields present in the latest period
  freshness          25  registry status: current 1, no_notice 0.6, pending 0.5, else 0
  cross-source       30  share of compared metrics that agree; 0.6 without a KAP summary
  accounting         20  1 when the balance identity holds, 0 when it does not, 0.5 if untestable
A difference from KAP on assets, equity or net income caps the score at 60:
a figure contradicted by the official filing is not high-confidence data.
Each company also gets the reasons that lowered its score.
Outputs: data/validation-report.json, data/data-confidence.json.
"""
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

import contract
import statement_basis

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
ISTANBUL = timezone(timedelta(hours=3))
PERIOD = '2026/9'
METRICS = ['assets', 'currentAssets', 'currentLiabilities', 'noncurrentLiabilities', 'equity', 'revenue', 'netIncome']
CORE = ['assets', 'equity', 'revenue', 'netIncome', 'ocf', 'currentAssets', 'currentLiabilities']
CORE_FINANCIAL = ['assets', 'equity', 'netIncome']   # banks, insurers, leasing: no revenue/current split
WEIGHTS = {'completeness': 25, 'freshness': 25, 'crossSource': 30, 'accounting': 20}
FRESHNESS = {'current': 1.0, 'no_notice': 0.6, 'pending': 0.5, 'not_normalized': 0.0}
SCHEMA = 1
LABEL = {'assets': 'toplam varlıklar', 'currentAssets': 'dönen varlıklar', 'currentLiabilities': 'kısa vadeli yükümlülükler',
         'noncurrentLiabilities': 'uzun vadeli yükümlülükler', 'equity': 'özkaynaklar', 'revenue': 'hasılat', 'netIncome': 'net kâr'}


def close(a, b, rel=0.005, floor=1.0):
    return abs(a - b) <= max(floor, abs(a) * rel)


def column(company, period):
    if period not in company['periods']:
        return None
    i = company['periods'].index(period)
    return {f: v[i] for f, v in company['values'].items() if i < len(v)}


def compare_sources(kap, values):
    """Per-metric comparison of the KAP summary (primary) and the stored table (secondary)."""
    out = {}
    for m in METRICS:
        p, s = kap.get(m), values.get(m)
        if p is None:
            out[m] = {'result': 'missing_primary', 'secondary': s}
        elif s is None:
            out[m] = {'result': 'missing_secondary', 'primary': p}
        else:
            out[m] = {'result': 'agree' if close(p, s) else 'differ', 'primary': p, 'secondary': s,
                      'abs': round(s - p, 3), 'rel': round((s - p) / p, 5) if p else None}
    return out


def accounting(values):
    """(status, reason) for the balance identity of one period."""
    bad = [f for f, v in values.items() if isinstance(v, float) and not math.isfinite(v)]
    if bad:
        return 'invalid', f'sonsuz/NaN: {", ".join(LABEL.get(f, f) for f in bad)}'
    parts = [values.get(k) for k in ('assets', 'currentLiabilities', 'noncurrentLiabilities', 'equity')]
    if any(v is None for v in parts):
        return 'untestable', 'bilanço eşitliği için kalem eksik'
    assets, cl, ncl, eq = parts
    if close(assets, cl + ncl + eq):
        return 'ok', None
    return 'fail', f'varlıklar {assets:,.1f} ≠ yükümlülük + özkaynak {cl + ncl + eq:,.1f}'


def confidence(company, registry_entry, cross, acc):
    latest = column(company, max(company['periods'], key=lambda p: tuple(map(int, p.split('/'))))) or {}
    parts, reasons = {}, []
    core = CORE if company.get('group') == 'XI_29' else CORE_FINANCIAL
    present = sum(1 for f in core if latest.get(f) is not None)
    parts['completeness'] = present / len(core)
    if present < len(core):
        reasons.append(f'son dönemde {len(core) - present} temel kalem eksik')
    status = (registry_entry or {}).get('status', 'no_notice')
    parts['freshness'] = FRESHNESS.get(status, 0.0)
    if status != 'current':
        reasons.append({'pending': 'KAP\'ta daha yeni dönem var', 'no_notice': 'KAP yayın kaydı yok',
                        'not_normalized': 'mali tablo işlenmemiş'}.get(status, status))
    if cross is None:
        parts['crossSource'] = 0.6
        reasons.append('KAP özetiyle karşılaştırılamadı')
    else:
        compared = [x for x in cross.values() if x['result'] in ('agree', 'differ')]
        parts['crossSource'] = (sum(x['result'] == 'agree' for x in compared) / len(compared)) if compared else 0.6
        differ = [m for m, x in cross.items() if x['result'] == 'differ']
        if differ:
            reasons.append(f'KAP ile farklı: {", ".join(LABEL.get(m, m) for m in differ)}')
    if acc[0] == 'untestable' and company.get('group') != 'XI_29':
        parts['accounting'] = 1.0   # financial templates have no current/non-current split: identity not applicable
    else:
        parts['accounting'] = {'ok': 1.0, 'untestable': 0.5}.get(acc[0], 0.0)
        if acc[0] != 'ok':
            reasons.append(acc[1])
    score = round(sum(WEIGHTS[k] * v for k, v in parts.items()))
    if cross and any(cross.get(m, {}).get('result') == 'differ' for m in ('assets', 'equity', 'netIncome')):
        score = min(score, 60)
    return {'score': score, 'parts': {k: round(v, 3) for k, v in parts.items()}, 'reasons': reasons}


def main():
    kap = json.loads((DATA / 'kap-summary-2026-09.json').read_text())
    hist = json.loads((DATA / 'history.json').read_text())['companies']
    reg_by_first = json.loads((DATA / 'statement-registry.json').read_text())['companies'] if (DATA / 'statement-registry.json').exists() else {}
    # The registry is keyed by an issuer's first code, history.json by its most valuable one.
    reg = {c: reg_by_first.get(issuer['codes'][0]) for issuer in json.loads((DATA / 'kap-universe.json').read_text())['companies']
           for c in issuer['codes']}
    report, conf, counts = {}, {}, {}
    # Companies whose statements were read from KAP's own notices (kap-statements.py) and what the site shows for them.
    effective = statement_basis.load(DATA)
    kap_read = {c for c, r in effective.items() if r.get('origin') == 'kap' and PERIOD in r['periods']}
    for code, company in sorted(hist.items()):
        k = kap.get(f'{code}:{PERIOD}')
        values = column(company, PERIOD)
        entry = {}
        cross = None
        if k and values is not None:
            cross = compare_sources(k, values)
            entry['crossSource'] = 'differ' if any(x['result'] == 'differ' for x in cross.values()) else 'agree'
            entry['metrics'] = cross
            entry['primary'] = k.get('source')
            entry['basis'] = k.get('basis')
            if entry['crossSource'] == 'differ':
                ratios = [x['secondary'] / x['primary'] for x in cross.values() if x['result'] == 'differ' and x['primary']]
                if len(ratios) >= 3 and max(ratios) - min(ratios) < 0.01:
                    entry['why'] = f'tüm farklar aynı oranda (x{sum(ratios) / len(ratios):.3f}): tablo tek pay grubunun payını taşıyor olabilir'
                elif 'olmayan' in (k.get('basis') or '').lower():
                    entry['why'] = 'KAP özeti konsolide olmayan; saklı tablo konsolide olabilir'
                else:
                    entry['why'] = 'kalemler farklı: tablo konsolide olmayan rapordan olabilir (KAP özeti konsolide)'
                if code in kap_read:
                    entry['shown'] = 'KAP bildirimi'   # statement_basis.py replaces the table for this company
        else:
            entry['crossSource'] = 'no_primary' if not k else 'no_secondary_period'
        latest_period = max(company['periods'], key=lambda p: tuple(map(int, p.split('/'))))
        acc = accounting(column(company, latest_period))
        entry['accounting'] = {'period': latest_period, 'status': acc[0], 'reason': acc[1]}
        if len(set(company['periods'])) != len(company['periods']):
            entry['accounting'] = {'period': latest_period, 'status': 'invalid', 'reason': 'yinelenen dönem'}
            acc = ('invalid', 'yinelenen dönem')
        report[code] = entry
        counts[entry['crossSource']] = counts.get(entry['crossSource'], 0) + 1
        counts['accounting_' + acc[0]] = counts.get('accounting_' + acc[0], 0) + 1
        if entry.get('shown'):
            # The site shows KAP's own figures for this company: score those, not the table they replace.
            used = effective[code]
            values = column(used, max(used['periods'], key=lambda p: tuple(map(int, p.split('/')))))
            acc, cross = accounting(values), compare_sources(k, column(used, PERIOD) or {})
            company = used
        entry_of = reg.get(code)
        early = effective[code].get('early') or []
        if entry_of and entry_of['kapLatest'] in early:
            # The site shows the KAP notice of a period the table does not have yet: that is the newest report, and it is scored.
            company, entry_of = effective[code], {**entry_of, 'status': 'current'}
            acc = accounting(column(company, entry_of['kapLatest']))
            cross = compare_sources(k, column(company, PERIOD)) if k and PERIOD in early else cross
        conf[code] = confidence(company, entry_of, cross, acc)
    now = datetime.now(ISTANBUL).isoformat(timespec='minutes')
    compared = sum(v for k, v in counts.items() if not k.startswith('accounting_'))
    meta = {**contract.envelope('BIST', as_of=now[:10], sources=['KAP özet finansal tablolar', 'İş Yatırım mali tablolar'],
                                coverage={'companies': len(report), 'agree': counts.get('agree', 0)},
                                validation='passed' if compared and counts.get('agree', 0) / compared >= 0.9 else 'partial',
                                methodology='validate-sources@1', schema_version=SCHEMA,
                                limitations=['Karşılaştırma 2026/9 özet tablolarıyla sınırlı.']),
            'generatedAt': now, 'period': PERIOD,
            'sourceDetail': {'primary': 'KAP özet finansal tablolar (data/kap-summary-2026-09.json)',
                             'secondary': 'İş Yatırım mali tablolar (data/history.json)'},
            'tolerance': {'relative': 0.005, 'absoluteMillionTL': 1.0}}
    (DATA / 'validation-report.json').write_text(json.dumps({**meta, 'counts': counts, 'companies': report},
                                                            ensure_ascii=False, separators=(',', ':')) + '\n')
    scores = sorted(c['score'] for c in conf.values())
    (DATA / 'data-confidence.json').write_text(json.dumps({**meta, 'weights': WEIGHTS, 'freshness': FRESHNESS,
                                                           'median': scores[len(scores) // 2] if scores else None,
                                                           'companies': conf}, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(f"{len(report)} şirket · {counts} · güven ortanca {scores[len(scores) // 2] if scores else '-'}, "
          f"<60: {sum(s < 60 for s in scores)}")


if __name__ == '__main__':
    main()
