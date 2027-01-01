// Frontend smoke test for the built site (site/dist served at BASE_URL).
// Exits 1 on any failure; run by .github/workflows/tests.yml after `python research/site.py`.
const { chromium } = require('playwright');
const BASE = process.env.BASE_URL || 'http://127.0.0.1:8799';
const failures = [];
const fail = msg => { failures.push(msg); console.log('FAIL', msg); };

// About six months of synthetic daily bars in the shape research/smc.py writes.
function smcFixture() {
  const d0 = Math.floor(Date.now() / 864e5) - 140, n = 130, bars = { d: [], o: [], h: [], l: [], c: [], v: [] };
  for (let i = 0; i < n; i++) {
    const c = 300 + 20 * Math.sin(i / 9) + i * 0.2, o = c - 2 * Math.cos(i);
    bars.d.push(d0 + i); bars.o.push(+o.toFixed(2)); bars.c.push(+c.toFixed(2));
    bars.h.push(+(Math.max(o, c) + 3).toFixed(2)); bars.l.push(+(Math.min(o, c) - 3).toFixed(2)); bars.v.push(1e6 + i * 1000);
  }
  return { trend: 1, events: [{ k: 'BOS', dir: 1, level: 310, from: d0 + 50, d: d0 + 60 }], range: { hi: 330, lo: 290, eq: 310, pos: 0.6, zone: 'premium' },
    zones: { demand: [], supply: [], fvgUp: [], fvgDown: [], liqAbove: [], liqBelow: [], inside: [] }, last: bars.c[n - 1], atr: 5, bars };
}
(async () => {
  const b = await chromium.launch();
  // The parts share nothing (each page has its own context), so they run side by side: first the two main walks, the
  // failed request and the education page, then the accessibility views in four groups.
  const main = async ([name, vp]) => {
    // Service workers blocked: a worker's own fetch skips page.route, so the routed test files below would not apply.
    const p = await b.newPage({ viewport: vp, serviceWorkers: 'block' });
    p.on('pageerror', e => fail(`${name}: page error ${e.message}`));
    await p.goto(BASE + '/');
    await p.waitForSelector('#register tbody tr', { timeout: 20000 });
    const rows = await p.locator('#register tbody tr').count();
    if (rows < 50) fail(`${name}: only ${rows} list rows`);
    // Rows are built as the reader reaches them (lazylist.js): few at first, every one of them by the end of the list.
    const all = await p.evaluate(() => Number(document.getElementById('count').textContent.replace(/\D/g, '')));
    if (rows > 250) fail(`${name}: ${rows} rows built at once`);
    if (await p.getAttribute('#register table', 'aria-rowcount') !== String(all + 1)) fail(`${name}: the table does not say how many rows it has`);
    await p.locator('#register tbody tr').first().focus();
    await p.keyboard.press('End');
    if (await p.locator('#register tbody tr').count() !== all || !await p.evaluate(() => document.activeElement === document.querySelector('#register tbody').lastElementChild)) fail(`${name}: End did not reach the last of ${all} rows`);
    await p.reload();
    await p.waitForSelector('#register tbody tr', { timeout: 20000 });
    await p.evaluate(() => { const r = document.getElementById('register'); (r.scrollHeight > r.clientHeight + 1 ? r : document.getElementById('main')).scrollTo({ top: 1e6, behavior: 'instant' }); });
    await p.waitForTimeout(500);
    if (await p.locator('#register tbody tr').count() !== all) fail(`${name}: scrolling to the end did not build every row`);
    await p.reload();
    await p.waitForSelector('#register tbody tr', { timeout: 20000 });
    const sw = await p.evaluate(() => document.documentElement.scrollWidth);
    if (sw > vp.width) fail(`${name}: page scrolls sideways (${sw}px)`);
    // Market strip (marketstrip.js): weekly closes said to be weekly and not real-time, breadth adds up to the list.
    await p.waitForSelector('#viewList:not([data-boot])', { timeout: 10000 }).catch(() => fail(`${name}: list stayed hidden (data-boot)`));
    const strip = await p.evaluate(() => ({ cells: document.querySelectorAll('#mstrip .mi').length, note: document.querySelector('#mstrip .mnote')?.textContent || '',
      sum: [...document.querySelectorAll('#mstrip .mbt b')].reduce((a, x) => a + Number(x.textContent.replace(/\./g, '')), 0) }));
    if (strip.cells < 3) fail(`${name}: market strip shows ${strip.cells} instruments`);
    if (!/(günün|haftalık)/i.test(strip.note) || !/Yahoo Finance/.test(strip.note) || !/anlık değil|gecikmeli/i.test(strip.note)) fail(`${name}: market strip note does not say the basis / source / delay`);
    const listed = await p.evaluate(() => document.querySelectorAll('#register tbody tr').length);
    if (strip.sum < listed) fail(`${name}: breadth counts ${strip.sum} companies, the list has ${listed}`);
    if (name === 'phone') {
      // Bottom navigation: Piyasa, İzleme, Ara, Portföy, Menü; Ara opens the palette, which has a close button.
      const labels = await p.locator('#bnav button').allInnerTexts();
      if (labels.join(',') !== 'Piyasa,İzleme,Ara,Portföy,Menü') fail(`phone: bottom navigation is ${labels.join(',')}`);
      await p.click('#bnavSearch');
      await p.waitForSelector('#pal[open]', { timeout: 3000 }).catch(() => fail('phone: Ara did not open the palette'));
      await p.click('#palX');
      if (await p.locator('#pal[open]').count()) fail('phone: the palette close button did not close it');
    }
    if (name === 'desktop') {
      // Column views (columns.js): a preset changes the columns, a ticked column makes the stored custom view.
      await p.selectOption('#colView', 'temettu');
      if (!await p.locator('#register th[data-k="divY"]').count()) fail('column view: Temettü has no dividend column');
      // Teknik analiz: the 52-week price line loads for rows on screen only.
      // Every last break in the list shows its direction and kind, also the ones that fell back (a class name once hid them).
      await p.selectOption('#colView', 'smart');
      // Found and measured in one step: a list drawn again in between left 60 removed rows without a style (2027-01-01).
      const breaks = await p.evaluate(() => [...document.querySelectorAll('#register td .trend')].filter(e => /CHoCH|BOS/.test(e.textContent)).map(e => getComputedStyle(e).display));
      if (!breaks.length || breaks.some(d => d !== 'inline')) fail(`last break column: ${breaks.filter(d => d !== 'inline').length} of ${breaks.length} not drawn in line`);
      await p.selectOption('#colView', 'teknik');
      await p.waitForSelector('#register .psk svg', { timeout: 8000 }).catch(() => fail('column view: no 52-week price line in Teknik analiz'));
      const pskN = await p.evaluate(() => document.querySelectorAll('#register .psk svg, #register .psk .none').length);
      if (pskN > 120) fail(`column view: ${pskN} price lines loaded, expected only rows near the screen`);
      await p.selectOption('#colView', 'temettu');
      await p.click('#colPick summary');
      await p.check('#cp-beta1');
      if (await p.inputValue('#colView') !== 'ozel' || !await p.locator('#register th[data-k="beta1"]').count()) fail('column view: ticking a column did not make the custom view');
      const stored = await p.evaluate(() => JSON.parse(localStorage.getItem('mercek.cols.v1') || '{}'));
      if (stored.preset !== 'ozel' || !stored.custom?.includes('beta1')) fail(`column view: not stored (${JSON.stringify(stored)})`);
      await p.keyboard.press('Escape');
      await p.selectOption('#colView', 'genel');
      if (!await p.locator('#register th[data-k="pe"]').count() || await p.locator('#register th[data-k="beta1"]').count()) fail('column view: overview did not come back');
      // Benim ekranım (screens.js): column view, sector and sort come back together from one saved chip.
      await p.selectOption('#colView', 'temettu');
      const sec = await p.evaluate(() => [...document.querySelectorAll('#sector option')].map(o => o.value).find(v => v));
      await p.selectOption('#sector', sec);
      await p.click('#saveScreen');
      const chip = p.locator('#savedBox [data-saved]').last();
      if (!/Temettü/.test(await chip.innerText())) fail('screen: saved chip is not named after the view');
      await p.selectOption('#colView', 'genel'); await p.selectOption('#sector', '');
      await chip.click();
      if (await p.inputValue('#colView') !== 'temettu' || await p.inputValue('#sector') !== sec) fail('screen: column view or sector did not come back');
      await p.locator('#savedBox [data-unsave]').last().click();
      await p.selectOption('#colView', 'genel'); await p.selectOption('#sector', '');
      // Market map (heatmap.js): Sektörler draws a tile per company with a market value; a tile opens the company.
      await p.evaluate(() => document.querySelector('[data-view="sectors"]').click());
      await p.waitForSelector('#tmBox .tm-t', { timeout: 8000 }).catch(() => fail('market map: no tiles in Sektörler'));
      const tm = await p.evaluate(() => ({ n: document.querySelectorAll('#tmBox .tm-t').length, leg: document.getElementById('tmLeg')?.textContent || '' }));
      if (tm.n < 100) fail(`market map: ${tm.n} tiles`);
      if (!/Alan: piyasa değeri/.test(tm.leg) || !/%5 ve üstü/.test(tm.leg)) fail('market map: legend does not state area and colour clip');
      await p.click('[data-tmp="ytd"]');
      if (!/%60 ve üstü/.test(await p.locator('#tmLeg').innerText())) fail('market map: period switch did not change the clip');
      const tcode = await p.locator('#tmBox .tm-t').first().getAttribute('data-open');
      await p.locator('#tmBox .tm-t').first().click();
      await p.waitForFunction(c => location.hash === '#' + c, tcode, { timeout: 5000 }).catch(() => fail('market map: a tile did not open its company'));
      // Command palette (palette.js): Ctrl+K, a company code opens its file; a column view runs from it; Esc closes.
      await p.keyboard.press('Control+K');
      await p.waitForSelector('#pal[open]', { timeout: 3000 }).catch(() => fail('palette: Ctrl+K did not open it'));
      await p.fill('#palQ', 'thyao');
      if ((await p.locator('#palList [aria-selected="true"] b').innerText().catch(() => '')) !== 'THYAO') fail('palette: THYAO is not the first result');
      if (!/^\d+ sonuç$/.test(await p.locator('#palStat').innerText().catch(() => ''))) fail('palette: the result count is not announced');
      await p.keyboard.press('Enter');
      if (await p.locator('#pal[open]').count()) fail('palette: Enter did not close it');
      await p.waitForFunction(() => location.hash === '#THYAO' && document.body.classList.contains('open'), null, { timeout: 5000 }).catch(() => fail('palette: THYAO did not open'));
      await p.keyboard.press('Control+K');
      await p.fill('#palQ', 'risk');
      await p.locator('#palList li[role=option]').filter({ hasText: 'Sütun görünümü' }).filter({ hasText: 'Risk' }).first().click();
      if (await p.inputValue('#colView') !== 'risk') fail('palette: the Risk column view did not apply');
      await p.keyboard.press('Control+K');
      await p.keyboard.press('Escape');
      if (await p.locator('#pal[open]').count()) fail('palette: Esc did not close it');
      if (!await p.evaluate(() => document.body.classList.contains('open'))) fail('palette: Esc also closed the company file');
      await p.selectOption('#colView', 'genel');
      // Comparison: up to five companies, each with its own series colour; a sixth replaces the first.
      const six = await p.evaluate(() => [...document.querySelectorAll('#register tbody tr[data-c]')].slice(0, 6).map(tr => tr.dataset.c));
      await p.evaluate(() => document.querySelector('[data-view="compare"]').click());
      for (const c of six) { await p.fill('#cmpInput', c); await p.click('#cmpForm button[type=submit]'); }
      const heads = await p.locator('#viewCompare thead .legend-dot').count();
      if (heads !== 5) fail(`comparison: ${heads} companies, expected 5`);
      if (await p.locator(`#viewCompare thead th:has-text("${six[0]}")`).count()) fail('comparison: the sixth company did not replace the first');
      const colours = await p.locator('#viewCompare thead .legend-dot').evaluateAll(ds => new Set(ds.map(d => getComputedStyle(d).backgroundColor)).size);
      if (colours !== 5) fail(`comparison: ${colours} distinct colours for 5 companies`);
      await p.evaluate(() => { localStorage.removeItem('mercek.compare'); document.querySelector('[data-view="list"]').click(); });
      // Filter panel: every filter's count equals the list count when it is the only one on; a tag appears and
      // removing it clears the filter.
      await p.click('#fOpen');
      await p.waitForSelector('#fpanel:not([hidden]) #chips input[data-k]', { state: 'attached' });
      await p.evaluate(() => document.querySelectorAll('#chips details').forEach(d => { d.open = true; }));
      const keys = await p.locator('#chips input[data-k]').evaluateAll(els => els.map(e => e.dataset.k));
      for (const k of keys) {
        if (k === 'watch') continue;
        const box = p.locator(`#chips input[data-k="${k}"]`);
        await box.check();
        const n = (await p.locator('#count').innerText()).split(' ')[0];
        const badge = (await p.locator(`#chips label:has(input[data-k="${k}"]) .n`).innerText()).replace(/\./g, '');
        if (n.replace(/\./g, '') !== badge) fail(`filter ${k}: count ${badge} but list ${n}`);
        // A smart money filter shows its event in the list, the newest first (smcfilters.js); without it the column goes again.
        if (k.startsWith('smc')) {
          const [title, ages] = await p.evaluate(() => { const h = [...document.querySelectorAll('#register th')], i = h.findIndex(t => t.dataset.k === 'smcB');
            return [h[i]?.getAttribute('aria-sort'), [...document.querySelectorAll('#register tbody tr[data-c]')].map(t => t.cells[i]?.innerText.match(/son seans|(\d+) seans önce/)).filter(Boolean).map(m => Number(m[1] || 0))]; });
          if (+badge && title !== 'descending') fail(`filter ${k}: not sorted by its event`);
          if (ages.some((x, i) => i && x < ages[i - 1])) fail(`filter ${k}: newest not first (${ages.slice(0, 12)})`);
        }
        await p.locator(`#chips input[data-k="${k}"]`).uncheck();
        if (k === 'smcNewUp' && await p.locator('#register th[data-k="smcB"]').count()) fail('smart money: event column stays without its filter');
      }
      console.log(`filters checked: ${keys.length}`);
      // A saved screen with a smart money filter comes back in its own order (screens.js keeps the filters in `keys`).
      const order = () => p.evaluate(() => [document.querySelector('#register th[aria-sort]')?.dataset.k, document.querySelector('#register th[aria-sort]')?.getAttribute('aria-sort')].join(' '));
      await p.locator('#chips input[data-k="smcNewUp"]').check();
      await p.evaluate(() => document.querySelector('#saveScreen').click());
      await p.locator('#chips input[data-k="smcNewUp"]').uncheck();
      if ((await order()).startsWith('smcB')) fail('smart money: order stays without its filter');
      await p.evaluate(() => [...document.querySelectorAll('#savedBox [data-saved]')].at(-1).click());
      if (await order() !== 'smcB descending') fail(`saved smart money screen: order ${await order()}`);
      await p.evaluate(() => [...document.querySelectorAll('#savedBox [data-unsave]')].at(-1).click());
      await p.locator('#chips input[data-k="smcNewUp"]').uncheck();
      await p.locator('#chips input[data-k="bb"]').check();
      await p.click('#fpShow');
      if (!(await p.locator('#fpanel').isHidden())) fail('filter panel did not close');
      if (await p.locator('#ftags .ftag').count() !== 1) fail('no tag for the selected filter');
      if ((await p.locator('#activeCount').innerText()).trim() !== '1') fail('filter button shows no count');
      await p.click('#ftags .ftag');
      if (await p.locator('#ftags .ftag').count() !== 0) fail('removing the tag kept the filter');
    }
    for (const hash of ['#/akis', '#/takvim', '#/sektorler', '#/haftalik', '#/faktorler', '#/literatur', '#/flip-radar', '#/indikator-lab', '#/portfoy-lab', '#/karsilastir', '#/strateji', '#/olay-calismasi']) {
      await p.goto(BASE + '/' + hash);
      await p.waitForTimeout(1200);
      const w = await p.evaluate(() => document.documentElement.scrollWidth);
      if (w > vp.width) fail(`${name} ${hash}: page scrolls sideways (${w}px)`);
      const text = await p.locator('main').innerText();
      if (text.trim().length < 50) fail(`${name} ${hash}: view is empty`);
      const raw = text.match(/(^|\s)(null|undefined|NaN|\[object)(\s|$)/m);
      if (raw) fail(`${name} ${hash}: raw value in the text: ${raw[0].trim()}`);
    }
    // Strategy builder: the default rule runs on the default stock and reports a result table.
    await p.goto(BASE + '/#/strateji');
    await p.waitForTimeout(1200);
    await p.click('#stRun');
    await p.waitForSelector('#stOut table', { timeout: 15000 }).catch(() => fail(`${name}: strategy builder produced no result`));
    // Stock file: header, statement history from co/<CODE>.json, AI text from ai/<CODE>.json.
    await p.goto(BASE + '/#THYAO');
    await p.waitForTimeout(2500);
    // Sticky tab bar carries the company line only once the header has scrolled away (workspace.js idLine).
    if (await p.evaluate(() => document.getElementById('file').classList.contains('stuck'))) fail(`${name}: company line shown while the header is in view`);
    await p.evaluate(() => { document.getElementById('file').scrollTop = 1200; window.scrollTo(0, 1600); });
    await p.waitForTimeout(400);
    const idl = await p.evaluate(() => document.getElementById('file').classList.contains('stuck') && document.querySelector('#file .tabid')?.textContent);
    if (!idl || !idl.includes('THYAO')) fail(`${name}: sticky tab bar has no company line after scrolling (${idl})`);
    await p.evaluate(() => { document.getElementById('file').scrollTop = 0; window.scrollTo(0, 0); });
    // Chart event marks (prochart.js placeMarks): THYAO's KAP statement dates are on the chart.
    const nMarks = await p.evaluate(() => Number(document.querySelector('#proBox .pc')?.dataset.marks || 0));
    if (nMarks < 1) fail(`${name}: THYAO chart has no event marks`);
    // Research snapshot (snapshot.js): six lines above the chart, no NaN / undefined, links open their tab.
    const snap = await p.evaluate(() => { const s = document.querySelector('#tab-ozet .snapshot'); return s && { n: s.querySelectorAll('.snap-l').length,
      bad: /NaN|undefined|null/.test(s.textContent), first: s.nextElementSibling?.id, figs: s.querySelectorAll('.snap-l dd b').length }; });
    if (!snap) fail(`${name}: THYAO has no research snapshot`);
    else if (snap.n !== 6 || snap.bad || snap.first !== 'proBox' || snap.figs < 8) fail(`${name}: research snapshot wrong ${JSON.stringify(snap)}`);
    else {
      await p.click('#tab-ozet [data-snap-tab="score"]');
      const t = await p.evaluate(() => document.querySelector('#file .tab[aria-selected="true"]')?.dataset.tab);
      if (t !== 'score') fail(`${name}: snapshot link opened ${t}`);
      await p.click('#file .tab[data-tab="ozet"]');
    }
    // Veri ve yöntem (provenance.js): every row names a source; links are https; the method document is linked.
    const prov = await p.evaluate(() => { const d = document.querySelector('#tab-ozet details.prov'); return d && { n: d.querySelectorAll('.prov-l > div').length,
      empty: [...d.querySelectorAll('.prov-l dd')].filter(dd => !dd.querySelector('.src')?.textContent.trim()).length,
      bad: [...d.querySelectorAll('a')].filter(a => !a.href.startsWith('https://')).length, method: /yöntem belgesi/.test(d.textContent) }; });
    if (!prov) fail(`${name}: THYAO has no Veri ve yöntem fold`);
    else if (prov.n < 4 || prov.empty || prov.bad || !prov.method) fail(`${name}: Veri ve yöntem fold incomplete ${JSON.stringify(prov)}`);
    await p.click('#file .tab[data-tab="file"]');   // statement history lives in the "Mali tablolar" tab
    const file = await p.locator('#file').innerText();
    if (!file.includes('THYAO')) fail(`${name}: THYAO file did not open`);
    if (!/Milyon TL/.test(file)) fail(`${name}: statement history did not load`);
    if (/yüklenemedi/i.test(file)) fail(`${name}: a detail file failed to load`);
    if (/bugünkü|taşındı/i.test(await p.locator('#tab-file h3 ~ .note').first().innerText()) || await p.locator('#tab-file [data-money]').count()) fail(`${name}: THYAO (no inflation accounting) offers a purchasing-power switch`);
    // An industrial company that restates: the switch changes the older years, keeps the newest one and the focus.
    const restates = await p.evaluate(async () => (await (await fetch('data.json')).json()).companies.find(r => r.h?.m === 'tms29' && r.sector !== 'Bankacılık' && r.h.k?.filter(Boolean).length > 3)?.c);
    if (!restates) fail(`${name}: no company with a purchasing-power basis in data.json`);
    else {
      await p.evaluate(c => { location.hash = '#' + c; }, restates);
      await p.waitForFunction(c => document.querySelector('#file h2')?.textContent.includes(c) && document.querySelector('#tab-file [data-money]'), restates, { timeout: 15000 }).catch(() => fail(`${name}: ${restates} has no purchasing-power switch`));
      if (await p.locator('#tab-file').isHidden()) await p.click('#file .tab[data-tab="file"]');
      const rowOf = () => p.locator('#tab-file tr', { hasText: 'Özkaynaklar' }).first().locator('td').allInnerTexts();
      const real = await rowOf();
      await p.click('#tab-file [data-money="filed"]');
      const filed = await rowOf();
      const whole = t => Math.round(+t.replace(/\./g, '').replace(',', '.').replace('−', '-'));   // carried figures have no decimals
      if (whole(real.at(-1)) !== whole(filed.at(-1)) || real.at(-2) === filed.at(-2)) fail(`${name}: money switch: ${real} | ${filed}`);
      if (await p.evaluate(() => document.activeElement?.dataset?.money) !== 'filed') fail(`${name}: money switch loses the keyboard focus`);
      await p.click('#tab-file [data-money="real"]');
      await p.evaluate(() => { location.hash = '#THYAO'; });
      await p.waitForFunction(() => document.querySelector('#file h2')?.textContent.includes('THYAO'));
    }
    // Valuation tab: the DCF renders a value per share and a reverse DCF line.
    await p.click('#file .tab[data-tab="deger"]');
    const val = await p.locator('#file').innerText();
    if (!/Pay başına değer/i.test(val)) fail(`${name}: valuation tab shows no value per share`);
    // Chart with drawing tools on the daily bars (synthetic smc file: a local build has no smc/ files)
    await p.route('**/smc/THYAO.json', r => r.fulfill({ contentType: 'application/json', body: JSON.stringify(smcFixture()) }));
    await p.route('**/intraday/THYAO.json', r => r.fulfill({ status: 404, body: '' }));
    await p.click('#file .tab[data-tab="ozet"]');   // the address keeps the open tab over a reload
    await p.reload();
    try {
      // The chart builds itself when it scrolls into view (no button); the five-year weekly line comes first.
      // The file re-renders as its data files arrive (live.json, ai/, co/ on the published site); wait for that to
      // settle and retry the scroll if the box is replaced under it.
      await p.waitForLoadState('networkidle').catch(() => {});
      for (let i = 0; ; i++) {
        try { await p.locator('#proBox').scrollIntoViewIfNeeded({ timeout: 5000 }); break; }
        catch (e) { if (i >= 3) throw e; await p.waitForTimeout(500); }
      }
      await p.waitForSelector('#proBox .pc-chart canvas', { timeout: 15000 });
      // TradingView-style chart: the whole history at first ('Tümü'), ranges pick the interval, intervals switch by hand.
      const pressed = sel => p.getAttribute(`#proBox ${sel}`, 'aria-pressed');
      if (await pressed('button[data-range="all"]') !== 'true') fail(`${name}: the chart does not open on the whole history`);
      await p.click('#proBox button[data-range="1y"]');
      if (await pressed('button[data-range="1y"]') !== 'true' || await pressed('button[data-iv="day"]') !== 'true') fail(`${name}: one year did not open on daily candles`);
      // Every interval sits in the grouped menu (the only interval control on a phone).
      const pickIv = async k => { await p.click('#proBox .pc-ivm summary'); await p.click(`#proBox .pc-ivl button[data-iv="${k}"]`); };
      await pickIv('week');
      if (await pressed('button[data-iv="week"]') !== 'true') fail(`${name}: weekly candles did not switch on`);
      await pickIv('quarter');
      if (await pressed('button[data-iv="quarter"]') !== 'true') fail(`${name}: quarterly candles did not switch on`);
      if (await p.locator('#proBox .pc-ivm[open]').count()) fail(`${name}: the interval menu stayed open`);
      // No intraday file here (the route answers 404, as for a stock Yahoo has no bars for): those intervals are off.
      if (!await p.locator('#proBox .pc-ivl button[data-iv="1h"][disabled]').count()) fail(`${name}: hourly candles offered without intraday data`);
      if (!await p.locator('#proBox button[data-range="1d"][disabled]').count()) fail(`${name}: one-session range offered without intraday data`);
      await pickIv('week');
      // A whole history that grew 20-fold opens on the log scale; the button toggles it either way.
      const logBefore = await pressed('button[data-scale="logarithm"]');
      await p.click('#proBox button[data-scale="logarithm"]');
      if (await pressed('button[data-scale="logarithm"]') === logBefore) fail(`${name}: log scale did not toggle`);
      await p.click('#proBox .pc-ind summary');
      await p.click('#proBox .pc-menu button[data-ind="RSI"]');
      if (await pressed('.pc-menu button[data-ind="RSI"]') !== 'true') fail(`${name}: RSI did not switch on`);
      // A custom indicator (indicators.js) on the price pane, and the usage notes of both below the chart.
      await p.click('#proBox .pc-menu button[data-ind="SUPERTREND"]');
      if (await pressed('.pc-menu button[data-ind="SUPERTREND"]') !== 'true') fail(`${name}: Supertrend did not switch on`);
      const noteTitles = await p.locator('#proBox .pc-notes .pc-note h4').allTextContents();
      if (!noteTitles.some(t => t.startsWith('RSI')) || !noteTitles.some(t => t.startsWith('Supertrend'))) fail(`${name}: indicator notes missing (${noteTitles.join(', ')})`);
      if (!await p.locator('#proBox .pc-notes a[href="egitim.html#g-SUPERTREND"]').count()) fail(`${name}: note does not link to the education page`);
      await p.click('#proBox .pc-sym');   // a click outside closes the indicator menu
      if (await p.locator('#proBox .pc-ind[open]').count()) fail(`${name}: the indicator menu stayed open`);
      await pickIv('day');
      // On a phone the drawing bar opens from the pencil button, so the chart keeps the full width.
      if (name === 'phone') {
        if (await p.locator('#proBox .pc-draw').isVisible()) fail(`${name}: the drawing bar takes the chart's width before the pencil is pressed`);
        await p.click('#proBox button[data-drawt]');
      }
      await p.click('#proBox button[data-tool="horizontalStraightLine"]');
      await p.locator('#proBox .pc-chart').scrollIntoViewIfNeeded();
      const cb = await p.locator('#proBox .pc-chart').boundingBox();
      if (!cb || cb.height < 300) fail(`${name}: drawing chart too small`);
      await p.mouse.click(cb.x + cb.width * 0.5, cb.y + cb.height * 0.3);
      await p.waitForTimeout(300);
      const saved = await p.evaluate(() => localStorage.getItem('mercek.cizim.THYAO') || '');
      if (!/horizontalStraightLine/.test(saved)) fail(`${name}: the drawing was not kept (${saved.slice(0, 60)})`);
      // Selecting the drawing opens its edit bar; a colour from the palette is kept with the drawing.
      await p.mouse.click(cb.x + cb.width * 0.5, cb.y + cb.height * 0.3);
      await p.waitForTimeout(200);
      if (!await p.locator('#proBox .pc-ed').isVisible()) fail(`${name}: selecting a drawing shows no edit bar`);
      else {
        await p.click('#proBox .pc-ed button[data-palette]');
        await p.click('#proBox .pc-ed button[data-color="#f23645"]');
        await p.click('#proBox .pc-ed button[data-dash]');
        const styled = await p.evaluate(() => localStorage.getItem('mercek.cizim.THYAO') || '');
        if (!/"color":"#f23645"/.test(styled) || !/"dashed":true/.test(styled)) fail(`${name}: the drawing style was not kept (${styled.slice(0, 120)})`);
      }
      await p.click('#proBox .pc-clear');
      if (await p.evaluate(() => localStorage.getItem('mercek.cizim.THYAO'))) fail(`${name}: clearing kept the drawing`);
      // Full screen covers the window (moved to <body>, above the ticker) and Escape brings it back.
      await p.click('#proBox button[data-fs]');
      const fsBox = await p.locator('body > .pc.pc-full .pc-chart').boundingBox();
      if (!fsBox || fsBox.height < vp.height * 0.6) fail(`${name}: full screen did not fill the window`);
      await p.keyboard.press('Escape');
      if (await p.locator('.pc.pc-full').count() || !(await p.locator('#proBox .pc').count())) fail(`${name}: Escape did not leave full screen`);
      const w = await p.evaluate(() => document.documentElement.scrollWidth);
      if (w > vp.width) fail(`${name}: drawing chart scrolls sideways (${w}px)`);
    } catch (e) { fail(`${name}: drawing chart did not open (${e.message.split('\n')[0]})`); }
    // Smart money tab (synthetic smc file): drawn only when opened, then it holds the candle chart.
    {
      const before = await p.evaluate(() => document.querySelectorAll('#tabSmc svg').length);
      await p.click('#file .tab[data-tab="smc"]');
      await p.waitForSelector('#tabSmc .smc svg', { timeout: 10000 }).catch(() => {});
      const after = await p.evaluate(() => document.querySelectorAll('#tabSmc .smc svg rect').length);
      if (before) fail(`${name}: Smart money chart drawn before its tab was opened`);
      if (after < 20) fail(`${name}: Smart money tab not drawn when opened (${after} candles)`);
      await p.click('#file .tab[data-tab="ozet"]');
    }
    // Workspace (workspace.js, desktop): Tablo gives the list the width, a row opens Odak, Escape returns with the
    // list where it was, the menu folds to icons, and the choice survives a reload.
    if (name === 'desktop') {
      try {
        await p.click('.wsw [data-ws="screener"]');
        const rw = (await p.locator('#register').boundingBox())?.width || 0;
        if (rw < vp.width * 0.7 || await p.locator('#file').isVisible()) fail(`${name}: Tablo mode did not give the list the width (${Math.round(rw)} px)`);
        if (await p.locator('#register th[data-k="pe"]').isHidden()) fail(`${name}: Tablo mode shows no extra columns`);
        // The mode change puts the list back in place on the next frame; a slow machine scrolled before it (CI, 2026-12-31).
        await p.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))));
        await p.evaluate(() => { document.getElementById('register').scrollTop = 400; });
        const code = await p.evaluate(() => { const r = document.getElementById('register'), top = r.getBoundingClientRect().top; return [...r.querySelectorAll('tr[data-c]')].find(tr => tr.getBoundingClientRect().top > top + 60)?.dataset.c; });
        await p.click(`#register tr[data-c="${code}"]`);
        if (!await p.evaluate(() => document.body.classList.contains('ws-focus'))) fail(`${name}: a row in Tablo mode did not open Odak`);
        if (!(await p.textContent('#fPos')).startsWith(code)) fail(`${name}: Odak shows the wrong company`);
        await p.click('#fbar [data-step="1"]');
        if ((await p.textContent('#fPos')).startsWith(code)) fail(`${name}: next company did not open`);
        await p.keyboard.press('Escape');
        await p.waitForTimeout(200);
        const top = await p.evaluate(() => document.getElementById('register').scrollTop);
        if (!await p.evaluate(() => document.body.classList.contains('ws-screener')) || top < 300) fail(`${name}: Escape did not return to the list in place (scroll ${top})`);
        await p.click('.railbtn');
        if (((await p.locator('#side').boundingBox())?.width || 999) > 80) fail(`${name}: the menu did not fold to icons`);
        await p.reload();
        await p.waitForTimeout(800);
        // The address names a company, so Tablo reopens it in Odak; the stored mode stays Tablo.
        const kept = await p.evaluate(() => [document.body.classList.contains('ws-rail'), JSON.parse(localStorage.getItem('mercek.ui.v1') || '{}').mode]);
        if (!kept[0] || kept[1] !== 'screener') fail(`${name}: workspace choice not kept after reload (${kept})`);
        if (await p.evaluate(() => document.body.classList.contains('ws-focus'))) await p.keyboard.press('Escape');
        await p.click('.wsw [data-ws="terminal"]'); await p.click('.railbtn');
      } catch (e) { fail(`${name}: workspace check failed (${e.message.split('\n')[0]})`); }
    }
    await p.close();
  };
  // A failed detail request must show a message, not break the page.
  // Service workers off: a request the worker makes itself would bypass the blocked route.
  const offline = async () => {
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  const p = await ctx.newPage();
  p.on('pageerror', e => fail(`offline detail: page error ${e.message}`));
  await p.route('**/co/*.json', r => r.abort());
  await p.goto(BASE + '/#ASELS');
  await p.waitForTimeout(2500);
  await p.click('#file .tab[data-tab="file"]');
  if (!/yüklenemedi/.test(await p.locator('#file').innerText())) fail('failed detail request shows no message');
  await ctx.close();
  };
  // Education page: indicator notes from indicators.js, read marks, a chart link (#g-KEY) opens its note.
  let axeSrc = null;
  try { axeSrc = require('fs').readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8'); } catch (e) { console.log('axe-core not installed: accessibility check skipped'); }
  const education = async ([name, vp]) => {
    const e = await b.newPage({ viewport: vp });
    e.on('pageerror', x => fail(`${name}: page error ${x.message}`));
    await e.goto(BASE + '/egitim.html#g-RSI');
    await e.waitForSelector('details.ind', { timeout: 10000 }).catch(() => fail(`${name}: indicator notes did not render`));
    if (await e.locator('details.ind').count() < 20) fail(`${name}: only ${await e.locator('details.ind').count()} indicator notes`);
    if (!await e.locator('#g-RSI[open]').count()) fail(`${name}: #g-RSI did not open its note`);
    await e.click('button[data-done="risk"]');
    if (!/1 \/ \d+/.test(await e.locator('#prog').innerText())) fail(`${name}: read mark not counted`);
    await e.reload(); await e.waitForSelector('details.ind');
    if (await e.getAttribute('button[data-done="risk"]', 'aria-pressed') !== 'true') fail(`${name}: read mark not kept`);
    // Command palette: an indicator opens its note, a topic is brought into view.
    await e.keyboard.press('Control+k'); await e.keyboard.type('supert'); await e.keyboard.press('Enter');
    if (!await e.locator('#g-SUPERTREND[open]').count()) fail(`${name}: the palette did not open the Supertrend note`);
    await e.keyboard.press('Control+k'); await e.keyboard.type('tavan'); await e.keyboard.press('Enter');
    if (!/Tavan/.test(await e.evaluate(() => document.activeElement.textContent))) fail(`${name}: the palette did not go to the topic`);
    const w = await e.evaluate(() => document.documentElement.scrollWidth);
    if (w > vp.width) fail(`${name}: page scrolls sideways (${w}px)`);
    if (!await e.locator('.mkt a[aria-current="page"]', { hasText: 'Eğitim' }).count()) fail(`${name}: market switcher does not mark Eğitim`);
    if (axeSrc) for (const theme of ['dark', 'light']) {
      if (theme === 'light') await e.click('#theme');
      await e.addScriptTag({ content: axeSrc });
      const found = await e.evaluate(async () => (await axe.run(document, { resultTypes: ['violations'] })).violations.map(x => [x.impact, x.id, x.nodes.length]));
      for (const [impact, id, n] of found) {
        if (impact === 'serious' || impact === 'critical') fail(`axe ${name} ${theme}: ${impact} ${id} (${n})`);
        else console.log(`axe note ${name} ${theme}: ${impact} ${id} (${n})`);
      }
    }
    await e.close();
  };
  await Promise.all([main(['desktop', { width: 1440, height: 900 }]), main(['phone', { width: 390, height: 844 }]), offline(),
    require('./live-update.cjs')(b, BASE, fail),   // a session with the live price agent
    education(['education desktop', { width: 1440, height: 900 }]).then(() => education(['education phone', { width: 390, height: 844 }]))]);
  // Links (urlstate.js): filters, column view, sort and search in the query, company and tab in the hash.
  {
    const q = await b.newPage({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
    q.on('pageerror', e => fail(`link: page error ${e.message}`));
    const ready = () => q.waitForSelector('#register tbody tr, #register .empty', { timeout: 20000 });
    await q.goto(BASE + '/?filtre=bb&gorunum=temel&sira=pe#THYAO/skor'); await ready(); await q.waitForTimeout(1500);
    const got = await q.evaluate(() => ({ n: document.getElementById('count').textContent, tags: document.getElementById('ftags').textContent, view: document.getElementById('colView').value,
      sort: document.querySelector('#register th[aria-sort]')?.dataset.k + document.querySelector('#register th[aria-sort]')?.getAttribute('aria-sort'), tab: document.querySelector('#file .tab[aria-selected=true]')?.dataset.tab,
      co: /THY/.test(document.getElementById('file').innerText), own: localStorage.getItem('mercek.cols.v1') }));
    if (got.n.startsWith('607') || !got.tags || got.view !== 'temel' || got.sort !== 'peascending' || got.tab !== 'score' || !got.co || got.own) fail(`link: opened as ${JSON.stringify(got)}`);
    await q.click('#file .tab[data-tab="file"]');
    if (!q.url().endsWith('#THYAO/tablolar')) fail(`link: a tab is not in the address (${q.url()})`);
    await q.fill('#q', 'yatırım'); await q.waitForTimeout(500);
    const url = new URL(q.url());
    if (url.searchParams.get('ara') !== 'yatırım' || url.searchParams.get('filtre') !== 'bb' || url.hash !== '#THYAO/tablolar') fail(`link: address after a search is ${q.url()}`);
    const before = await q.textContent('#count');
    await q.reload(); await ready();
    if (await q.textContent('#count') !== before || await q.inputValue('#q') !== 'yatırım') fail('link: a reload lost the list');
    await q.goto(BASE + '/?gorunum=ozel&sutun=constructor&sira=constructor&ara=%E0'); await ready();
    if (/yüklenemedi/.test(await q.textContent('#register'))) fail('link: a broken link breaks the list');
    await q.goto(BASE + '/?filtre=yokboyle'); await ready();
    if (!/filtre artık yok/.test(await q.locator('.toast').innerText().catch(() => ''))) fail('link: an unknown filter was dropped without a word');
    await q.waitForTimeout(500);
    if (new URL(q.url()).search) fail(`link: the plain list has a query (${q.url()})`);
    await q.close();
  }
  // A trustee read from KAP is a high-risk mark with its notice; a broker is valued on equity; no cash flow, no value.
  {
    const q = await b.newPage({ viewport: { width: 1440, height: 900 } });
    await q.goto(BASE + '/'); await q.waitForSelector('#register tbody tr');
    const [seized, broker] = await q.evaluate(async () => { const d = (await (await fetch('data.json')).json()).companies;
      return [d.find(r => r.risk?.some(f => f.level === 'kayyim'))?.c, d.find(r => r.s === 'Aracı Kurumlar' && r.px)?.c]; });
    const tab = async (code, slug) => { await q.goto(`${BASE}/?ara=${code}#${code}/${slug}`); await q.waitForTimeout(1800); return q.textContent('#file'); };
    if (seized) {
      const text = await tab(seized, 'ozet');
      if (!/Yüksek risk işareti[^]*kayyım/.test(text) || !await q.locator('#file .risk a[href*="kap.org.tr"]').count() || !await q.locator('#riskTop').isVisible()) fail(`trustee: ${seized} has no high-risk mark`);
    }
    if (broker && !/gerekçeli PD\/DD/.test(await tab(broker, 'degerleme'))) fail(`valuation: broker ${broker} is not valued on equity`);
    for (const code of ['ESCOM', 'ARENA']) if (/NaN|undefined/.test(await tab(code, 'degerleme'))) fail(`valuation: ${code} shows a raw value`);
    await q.close();
  }
  // Accessibility (axe-core): every view on desktop (light) and the main ones on a phone (dark).
  // Serious and critical violations fail; moderate and minor ones are printed. Skipped when axe-core is absent.
  if (axeSrc) {
    const views = ['', '#/akis', '#/takvim', '#/sektorler', '#/haftalik', '#/faktorler', '#/literatur', '#/flip-radar', '#/indikator-lab', '#/portfoy-lab', '#/karsilastir', '#/strateji', '#/olay-calismasi', '#THYAO'];
    const wide = { width: 1440, height: 900 };
    await Promise.all([...[0, 1, 2].map(k => ['desktop', wide, 'light', views.filter((_, i) => i % 3 === k)]), ['phone', { width: 390, height: 844 }, 'dark', ['', '#/akis', '#/takvim', '#/portfoy-lab', '#THYAO']]].map(async ([name, vp, scheme, list]) => {
      const page = await b.newPage({ viewport: vp, colorScheme: scheme });
      for (const v of list) {
        await page.goto(BASE + '/' + v);
        await page.waitForTimeout(2000);
        await page.addScriptTag({ content: axeSrc });
        const found = await page.evaluate(async () => (await axe.run(document, { resultTypes: ['violations'] })).violations.map(x => [x.impact, x.id, x.nodes.length]));
        for (const [impact, id, n] of found) {
          if (impact === 'serious' || impact === 'critical') fail(`axe ${name} ${v || '#/'}: ${impact} ${id} (${n})`);
          else console.log(`axe note ${name} ${v || '#/'}: ${impact} ${id} (${n})`);
        }
      }
      await page.close();
    }));
  }
  await b.close();
  console.log(failures.length ? `${failures.length} failure(s)` : 'smoke test passed');
  process.exit(failures.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
