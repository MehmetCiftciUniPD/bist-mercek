"""Telegram notifications for a watchlist, sent from the scheduled workflow.

Configuration comes only from the environment (GitHub secrets and variables):
- TELEGRAM_BOT_TOKEN  (secret) the bot token from @BotFather;
- TELEGRAM_CHAT_ID    (secret) where to send, e.g. your own user id;
- TELEGRAM_WATCHLIST  (variable) share codes separated by commas or spaces;
- TELEGRAM_MARKET     (variable, optional) "1" to also get a short market-wide
  note after the close (new fund purchases, largest takas moves, data health).
Without a token or chat id the script does nothing.

Events for watchlist codes, found in the data files the workflow has just
refreshed: KAP buyback, insider and fund-purchase notices, dividend and bonus
decisions, capital changes, financial reports, circuit breakers, SPK measures
and bulletin actions, brokers' new stop-loss ideas and their outcome (target or
stop reached), İş Yatırım recommendation changes, institutional custody moves,
and a daily price move of 5% or more against the last close.

Already-sent events are remembered in data/notify-state.json as salted hashes
(the salt is derived from the bot token), so the public repository does not
reveal the watchlist. On the very first run nothing old is sent: current events
are only marked as seen and a confirmation message goes out.
Use --dry-run to print the messages instead of sending them.
"""
import argparse
import hashlib
import html
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import fund_stakes

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
STATE = DATA / 'notify-state.json'
SITE = 'https://mehmetciftciunipd.github.io/bist-mercek/'
ISTANBUL = timezone(timedelta(hours=3))
LOOKBACK_DAYS = 4
MOVE = 5.0


def load(name, default):
    path = DATA / name
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def num(v, d=2):
    return f'{v:,.{d}f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def link(text, url):
    return f'<a href="{html.escape(url)}">{html.escape(text)}</a>'


def events(watch, since):
    """(id, code, line) for every recent event about a watched code."""
    out = []
    ok = lambda codes: [c for c in codes if c in watch]
    day = lambda s: (s or '')[:10]
    for idx, x in load('buybacks.json', {'items': {}})['items'].items():
        for c in ok(x['codes']):
            if day(x['date']) >= since:
                extra = f" · sermayenin %{num(x['ratio'])}'i" if x.get('ratio') is not None else ''
                out.append((f'bb:{idx}', c, f"🔁 Geri alım bildirimi{extra} · {link('KAP', x['url'])}"))
    for idx, x in load('insider-trades.json', {'items': {}})['items'].items():
        for c in ok(x.get('targets') or x['codes']):
            if day(x.get('published')) >= since:
                buy = sum(r.get('buy') or 0 for r in x['rows'])
                sell = sum(r.get('sell') or 0 for r in x['rows'])
                side = f'🟢 alış {num(buy, 0)} adet' if buy >= sell else f'🔴 satış {num(sell, 0)} adet'
                who = f" ({html.escape(x['who'])})" if x.get('who') else ''
                out.append((f'ins:{idx}', c, f"👤 Yönetici/ortak {side}{who} · {link('KAP', x['url'])}"))
    for idx, x in load('fund-transfers.json', {'items': {}})['items'].items():
        if x.get('kind') != 'purchase':
            continue
        for c in ok(x.get('targets') or x['codes']):
            if day(x['date']) >= since:
                price = f" · {num(x['price'])} TL" if x.get('price') else ''
                out.append((f'ft:{idx}', c, f"🏦 Tasfiyedeki fondan borsa dışı alım{price} · {link('KAP', x['url'])}"))
    labels = {'cb': '⛔ Pay bazında devre kesici', 'spk': '⚠️ SPK tedbir kararı', 'reports': '📄 Yeni finansal rapor',
              'funds3': '📈 Fon %3 eşiğini aştı'}
    market = load('market-events.json', {'events': {}})['events']
    fund_stakes.mark(market.values())
    for idx, x in market.items():
        kind = x.get('kind')
        if kind == 'funds3' and not x.get('cross'):      # a fall below 3%, or a level already known
            continue
        for c in ok(x.get('codes', [])):
            if day(x.get('date')) < since:
                continue
            if kind in labels:
                extra = f" · {html.escape(x.get('holder', ''))} %{num(x['pct'])}" if kind == 'funds3' and x.get('pct') else ''
                out.append((f'ev:{idx}:{c}', c, f"{labels[kind]}{extra} · {link('KAP', x['url'])}"))
            elif kind == 'dividends' and x.get('decision') == 'dağıtım':
                gross = f" · brüt {num(x['grossPerShare'])} TL" if x.get('grossPerShare') else ''
                out.append((f'ev:{idx}:{c}', c, f"💰 Nakit kâr payı kararı{gross} · {link('KAP', x['url'])}"))
            elif kind == 'capital' and x.get('type'):
                label = ' + '.join(x.get('parts') or [x['type']])
                pct = f" %{num(x['bonusPct'])}" if x.get('bonusPct') else ''
                end = {'withdrawn': ', başvuru geri çekildi', 'refused': ', SPK onaylamadı', 'struck': ', başvuru işlemden kaldırıldı'}.get(x.get('ended'), '')
                out.append((f'ev:{idx}:{c}', c, f"🧩 Sermaye: {html.escape(label)}{pct}{end} · {link('KAP', x['url'])}"))
    for a in load('spk-actions.json', {'actions': []})['actions']:
        if a['code'] in watch and (a.get('date') or '') >= since:
            out.append((f"spkb:{a['bulletin']}:{a['code']}:{a['type']}", a['code'],
                        f"🚨 SPK bülteni: {html.escape(a['type'])}, {a['persons']} kişi · {link('Bülten', a['url'])}"))
    for key, x in load('broker-scorecard.json', {'ideas': {}})['ideas'].items():
        if x['code'] not in watch:
            continue
        if x['date'] >= since:
            out.append((f'idea:{key}', x['code'], f"🎯 {x['date'][8:10]}.{x['date'][5:7]} {html.escape(x['broker'])} stoplu öneri: giriş {num(x['entry'])}, hedef {num(x['target'])}, stop {num(x['stop'])} · {link('Rapor', x['url'])}"))
        if x.get('outcome') in ('hedef', 'stop') and (x.get('end') or '') >= since:
            mark = '✅ hedefe ulaştı' if x['outcome'] == 'hedef' else '❌ stop oldu'
            res = f" ({'+' if (x.get('result') or 0) >= 0 else ''}{num(x['result'], 1)}%)" if x.get('result') is not None else ''
            out.append((f"idea-end:{key}", x['code'], f"{html.escape(x['broker'])} önerisi {mark}{res}"))
    # İş Yatırım's page sometimes shows a target for a few hours and reverts it; a
    # target-only move under 5% with the same recommendation is treated as noise,
    # and only the latest change per code is sent.
    latest = {}
    for ch in load('broker-reports.json', {'changes': []}).get('changes', []):
        if ch['code'] in watch and ch['seen'] >= since:
            latest[ch['code']] = ch
    for ch in latest.values():
        a, b = ch['from'].get('target') or 0, ch['to'].get('target') or 0
        if ch['from'].get('rec') == ch['to'].get('rec') and a and b and abs(b / a - 1) < 0.05:
            continue
        out.append((f"isy:{ch['code']}:{ch['seen']}", ch['code'],
                    f"🏷 İş Yatırım: {html.escape(str(ch['from'].get('rec')))} {num(ch['from'].get('target') or 0)} → {html.escape(str(ch['to'].get('rec')))} {num(ch['to'].get('target') or 0)} TL"))
    takas = load('takas.json', {'days': {}})['days']
    for d, v in takas.items():
        if d < since:
            continue
        for c, x in v['rows'].items():
            if c in watch and x.get('d'):
                t = x['d']
                out.append((f'tk:{d}:{c}', c, f"🏛 {d[8:10]}.{d[5:7]} kurumsal takas {'+' if t['t'] >= 0 else ''}{num(t['t'], 1)} mn TL (yabancı {num(t['y'], 1)}, fon {num(t['f'], 1)})"))
    live, market = load('live.json', {}), {m['code']: m for m in load('market-latest.json', {'companies': []})['companies']}
    for c, p in (live.get('prices') or {}).items():
        base = market.get(c, {}).get('price')
        if c in watch and base:
            chg = (p['p'] / base - 1) * 100
            if abs(chg) >= MOVE:
                # The bar time (HHMM, Istanbul) keys the alert: an intraday move is sent once per bar, not per run.
                bar = p.get('b')
                stamp = datetime.fromtimestamp(p['t'], ISTANBUL).strftime('%Y-%m-%d') + (f':{bar:04d}' if bar else '')
                when = f'{bar // 100:02d}:{bar % 100:02d}' if bar else ''
                out.append((f"px:{c}:{stamp}:{'up' if chg > 0 else 'down'}", c,
                            f"{'🚀' if chg > 0 else '📉'} Fiyat {num(p['p'])} TL ({'+' if chg > 0 else ''}{num(chg, 1)}%, son kapanışa göre{', ' + when if when else ''})"))
    return out


def market_note(since):
    lines = []
    fund = [((x.get('targets') or x['codes'])[0]) for x in load('fund-transfers.json', {'items': {}})['items'].values()
            if x.get('kind') == 'purchase' and (x['date'] or '')[:10] >= since]
    if fund:
        lines.append('🏦 Fondan borsa dışı alım: ' + ', '.join(sorted(set(fund))[:12]))
    takas = load('takas.json', {'days': {}})['days']
    if takas:
        day = max(takas)
        rows = sorted(((c, x['d']['t']) for c, x in takas[day]['rows'].items() if x.get('d')), key=lambda kv: -kv[1])
        if rows:
            lines.append(f"🏛 Takas ({day[8:10]}.{day[5:7]}): giriş {', '.join(c for c, _ in rows[:3])} · çıkış {', '.join(c for c, _ in rows[-3:][::-1])}")
    health = load('health.json', {})
    bad = [c['label'] for c in health.get('checks', []) if not c['ok']]
    if bad:
        lines.append('⚠️ Gecikmede: ' + ', '.join(bad))
    return lines


def send(token, chat, text, dry):
    if dry:
        print('--- mesaj ---\n' + re.sub(r'<[^>]+>', '', text))
        return True
    body = urlencode({'chat_id': chat, 'text': text, 'parse_mode': 'HTML', 'disable_web_page_preview': 'true'}).encode()
    for attempt in range(3):
        try:
            with urlopen(Request(f'https://api.telegram.org/bot{token}/sendMessage', data=body), timeout=30) as r:
                return json.load(r).get('ok', False)
        except OSError as e:
            if attempt == 2:
                # Never print the URL: it contains the token.
                print('Telegram gönderimi başarısız:', type(e).__name__)
                return False
            time.sleep(3)


def chunks(header, lines, limit=3800):
    out, cur = [], header
    for line in lines:
        if len(cur) + len(line) + 1 > limit:
            out.append(cur)
            cur = header + ' (devam)'
        cur += '\n' + line
    out.append(cur)
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--watch', help='Override TELEGRAM_WATCHLIST (for testing)')
    parser.add_argument('--market', action='store_true', help='Include the market-wide note (normally only after the close)')
    args = parser.parse_args()
    token = os.environ.get('TELEGRAM_BOT_TOKEN', '').strip()
    chat = os.environ.get('TELEGRAM_CHAT_ID', '').strip()
    if not args.dry_run and not (token and chat):
        print('Telegram ayarlı değil (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID); bildirim atlanıyor.')
        return
    watch = {c for c in re.split(r'[\s,;]+', (args.watch or os.environ.get('TELEGRAM_WATCHLIST', '')).upper()) if c}
    salt = hashlib.sha256(('mercek' + (token or 'dry')).encode()).hexdigest()
    h = lambda event_id: hashlib.sha256((salt + event_id).encode()).hexdigest()[:20]
    state = load('notify-state.json', {'sent': {}})
    first = not state['sent'] or state.get('salt') != salt[:8]
    if first:
        state = {'sent': {}, 'salt': salt[:8]}
    today = datetime.now(ISTANBUL)
    since = (today - timedelta(days=LOOKBACK_DAYS)).strftime('%Y-%m-%d')
    found = events(watch, since)
    new = [(i, c, line) for i, c, line in found if h(i) not in state['sent']]
    for i, _, _ in found:
        state['sent'].setdefault(h(i), today.strftime('%Y-%m-%d'))
    messages = []
    if first:
        messages.append(f"✅ <b>Mercek bildirimleri kuruldu</b>\nİzlenen: {html.escape(', '.join(sorted(watch)) or 'yok (TELEGRAM_WATCHLIST boş)')}\n"
                        f"Son {LOOKBACK_DAYS} günde {len(found)} olay var; eskiler gönderilmedi, bundan sonrakiler gelecek.\n{link('Siteyi aç', SITE)}")
    elif new:
        by_code = {}
        for _, c, line in new:
            by_code.setdefault(c, []).append(line)
        lines = []
        for c in sorted(by_code):
            lines.append(f"\n<b>{link(c, SITE + '#' + c)}</b>")
            lines += ['• ' + l for l in by_code[c]]
        messages += chunks(f"🔔 <b>Mercek</b> · {today.strftime('%d.%m %H:%M')}", lines)
    market = args.market or os.environ.get('TELEGRAM_MARKET') == '1' and today.hour >= 18
    if market and not first:
        key = h('market:' + today.strftime('%Y-%m-%d'))
        if key not in state['sent']:
            note = market_note(since)
            if note:
                messages.append(f"📊 <b>Günün özeti</b> · {today.strftime('%d.%m')}\n" + '\n'.join(note) + f"\n{link('Siteyi aç', SITE)}")
            state['sent'][key] = today.strftime('%Y-%m-%d')
    sent = all(send(token, chat, m, args.dry_run) for m in messages) if messages else True
    cutoff = (today - timedelta(days=30)).strftime('%Y-%m-%d')
    state['sent'] = {k: v for k, v in state['sent'].items() if v >= cutoff}
    if sent and not args.dry_run:
        STATE.write_text(json.dumps(state, separators=(',', ':')) + '\n')
    print(f'{len(watch)} izlenen hisse · {len(found)} olay · {len(new)} yeni · {len(messages)} mesaj' + (' (deneme)' if args.dry_run else ''))


if __name__ == '__main__':
    main()
