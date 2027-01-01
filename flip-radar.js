// Flip Radar. Market multiples, filings and historical outcomes never enter the direction rule.
(function () {
'use strict';
const frames = {15:'15 dk',60:'1 sa',240:'4 sa',D:'Gün',W:'Hafta'};
const esc = x => String(x ?? '—').replace(/[&<>"']/g, c => '&#'+c.charCodeAt(0)+';');
const fmt = v => Number.isFinite(v) ? v.toLocaleString('tr-TR',{maximumFractionDigits:2}).replace('-','−') : '—';
const short = s => s ? s.replace(/^(....)-(..)-(..)/,'$3.$2.$1') : '—';

const link = (url, text) => /^https:\/\/(www\.)?kap\.org\.tr\//.test(url || '') ?
  '<a target="_blank" rel="noopener" href="'+esc(url)+'">'+text+'</a>' : text;
function prepare(rows, doc) {
  const latest = {D:doc.day};
  for (const r of rows) for (const k of Object.keys(frames)) {
    const t = doc.items[r.c]?.[k]?.day;
    if (k !== 'D' && t && (!latest[k] || t > latest[k])) latest[k] = t;
  }
  const entries = rows.map(r => {
    const x = doc.items[r.c] || {}, f = x.filing, h = r.h, p = h?.p?.at(-1);
    const ni = p ? h.v?.netIncome?.[h.p.length-1] : null;
    const signals = {};
    for (const k of Object.keys(frames)) if (x[k] && x[k].day === latest[k]) signals[k] = x[k];
    return {r,signals,raw:x,f,p,ni,history:doc.history?.[r.c]};
  });
  return {entries, latest};
}
function matches(item,k,filter,q) {
  const {r,signals} = item, s = signals[k];
  if (q && !(r.c+' '+r.n+' '+(r.s||'')).toLocaleLowerCase('tr').includes(q.toLocaleLowerCase('tr')) &&
      !r.c.toLowerCase().includes(q.toLowerCase())) return false;
  if (filter === 'all') return true;
  if (!s) return false;
  if (filter === 'any') return s.ago === 0;
  return s.dir === (filter.endsWith('up') ? 1 : -1) && (!filter.startsWith('new') || s.ago === 0);
}
function rates(h) {
  if (!h?.periods) return '—';
  const pct = a => a.n ? '%'+Math.round(100*a.w/a.n)+' · '+a.n : '—';
  const [a,b,c] = h.periods;
  if (!a.n) return '—';
  return '<details><summary>'+pct(a)+'</summary><div>Son veri '+short(h.asof)+'<br>2025 öncesi '+pct(b)+
    '<br>2025’ten beri '+pct(c)+'<br>Ort. net %, düşük / baz / yüksek maliyetle<br>'+a.means.map(fmt).join(' / ')+
    '<br>Piyasaya göre ortalama '+fmt(a.over)+' puan'+(Number.isFinite(a.t)?'<br>NW t '+fmt(a.t)+' · BH q '+fmt(a.q):'')+'</div></details>';
}
// What the rule gave beside the market on the same days, in one sentence; a measured difference needs |t| >= 2.
function verdict(study) {
  const [a,,late] = study || [];
  if (!a?.n || !Number.isFinite(a.t)) return '';
  const pct = v => (v<0?'−':'')+'%'+fmt(Math.abs(v)), sure = Math.abs(a.t) >= 2;
  return a.from.slice(0,4)+'’den beri günlük mumlarda yeşile dönünce alıp kırmızıya dönünce satmak işlem başına ortalama net '+pct(a.net)+' getirdi ('+a.n.toLocaleString('tr-TR')+' işlem); aynı günlerde bütün hisselerin ortalaması '+pct(a.market)+
    (sure ? '; fark ölçülebilir ('+(a.net>a.market?'yöntem önde':'yöntem geride')+')' : '; belirgin bir fark ölçülmedi')+(late?.n ? '. 2025’ten beri bu yöntem '+pct(late.net)+', hisselerin ortalaması '+pct(late.market) : '')+'.';
}
function arrow(s,old) {
  if (!s && old) return '<td><span class="fr-stale" title="Eski veri · '+esc(short(old.day))+'">'+(old.dir===1?'△':'▽')+'</span></td>';
  if (!s) return '<td>—</td>';
  const up = s.dir === 1, label = (up?'Yeşil':'Kırmızı')+(s.ago===0?' · yeni':'')+' · '+short(s.day);
  return '<td><span class="fr-'+(up?'up':'down')+(s.ago===0?' fr-fresh':'')+'" title="'+esc(label)+'" aria-label="'+esc(label)+'">'+(up?'▲':'▼')+'</span></td>';
}
function render(el, rows, doc, prefix='') {
  const {entries, latest} = prepare(rows, doc);
  const framesList = Object.keys(frames);
  const filters = {newup:'Yeni yeşil',newdown:'Yeni kırmızı',any:'Yeni dönüş, iki yön',up:'Yeşil trend',down:'Kırmızı trend',all:'Tüm hisseler'};
  el.innerHTML = '<h2>Flip Radar</h2><p class="fr-sub">52 mumluk üstel ortalaması (EMA 52) yön değiştiren hisseler. Al-sat sinyali değildir.</p>'+
    '<div class="fr-controls"><select aria-label="Periyot">'+framesList.map(k=>'<option value="'+k+'" '+(k==='D'?'selected':'')+'>'+frames[k]+'</option>').join('')+'</select>'+
    '<input type="search" aria-label="Hisse veya sektör" placeholder="Hisse / sektör"><button class="fr-csv">CSV indir</button></div>'+
    '<div class="fr-filters"></div><div class="fr-note" role="status"></div>' +
    (Object.keys(doc.history||{}).length ? '' : '<p class="fr-sub">Başarı oranları için günlük işlem geçmişi bekleniyor.</p>') +
    '<div class="fr-scroll" tabindex="0" aria-label="Sinyal tablosu"><table><thead></thead><tbody></tbody></table></div>'+
    (verdict(doc.study) ? '<p class="fr-sub fr-verdict">'+esc(verdict(doc.study))+'</p>' : '')+
    '<details class="fr-help"><summary>Yön, veriler ve geçmiş başarı nasıl okunur?</summary>'+
    '<p>▲ Yeşil, ▼ kırmızı. Zeminli ok o mumdaki dönüşü gösterir. EMA 52 iki mum önceki değerine eşit veya üzerindeyse yön yeşildir. İlk 54 mumda yön gösterilmez. Filtre, seçilen sütunun en son mumunu esas alır. İçi boş ok önceki veriyi gösterir ve filtreye girmez. Çizgi, veri eksik demektir.</p>'+
    '<p>Günlük kapanış ve çarpanlar '+short(doc.day)+' tarihli. Haftalık sütun tamamlanan haftayı gösterir. Gün içi saatler mum başlangıcıdır (TSİ). Gün içi sütunlar son tamamlanan seansa kadardır; süren seansın gecikmeli verisinde boşluklar olduğu için kullanılmaz. 15 dakikalık mumlar 10.00’dan, 1 ve 4 saatlik mumlar 09.30’dan başlar. KAP tarihi son finansal bildirimi açar. Net kâr milyon TL cinsindendir.</p>'+
    '<p>Kârlı işlem sütunu, günlük mumlarda kapanan işlemlerin kârlı işlem oranı ve işlem sayısıdır. Ayrıntı için orana bas. Temettü düzeltilmiş seride yeşil dönüşten sonraki seans kapanışında alım, kırmızı sonrası satış modellenir. Tavanda veya işlemsiz günde alış iptal edilir. Tabanda veya işlemsiz günde satış bekler. Tek yönlü maliyet %0,10 / %0,20 / %0,40. Başarı baz maliyetle ölçülür. Açık işlemler sayılmaz. İki dönemi aşan işlemler yalnız toplamda yer alır. “Piyasaya göre”, işlemin net getirisinden aynı günlerde bütün hisselerin ortalama getirisini çıkarır. En az 30 işlemde bu fark için Newey–West t ve çoklu test düzeltmeli q gösterilir. Bugünkü şirket listesi geçmişte kapananları dışlar. Sonuçlar geleceği garanti etmez.</p></details>';
  const $ = q=>el.querySelector(q);
  let k='D', filter='newup', list=[];
  const starts=(x,q)=>q&&x.r.c.toLocaleLowerCase('tr').startsWith(q.toLocaleLowerCase('tr'))?1:0;   // the code typed comes first
  function draw() {
    const q=$('input').value.trim(), active=entries.filter(e=>e.signals[k]);
    list=entries.filter(x=>matches(x,k,filter,q)).sort((a,b)=>(starts(b,q)-starts(a,q))||
      (a.signals[k]?.ago??Infinity)-(b.signals[k]?.ago??Infinity)||a.r.c.localeCompare(b.r.c));
    $('.fr-filters').innerHTML=Object.entries(filters).map(([v,name])=>'<button data-filter="'+v+'" aria-pressed="'+(filter===v)+'">'+name+' <b>'+entries.filter(x=>matches(x,k,v,q)).length+'</b></button>').join('');
    $('.fr-note').textContent=frames[k]+' · '+short(latest[k])+'  |  '+active.length+' / '+entries.length+' güncel · '+(entries.length-active.length)+' eski veya eksik · '+list.length+' sonuç';
    $('thead').innerHTML='<tr><th>Hisse</th>'+framesList.map(t=>'<th title="'+esc(short(latest[t]))+'" class="'+(t===k?'fr-active':'')+'">'+frames[t]+'</th>').join('')+
      '<th>Son dönüş</th><th>Kaç mum önce</th><th>Kapanış ₺</th><th>Kârlı işlem · sayı</th><th>F/K</th><th>PD/DD</th><th>Net kâr (mn ₺)</th><th>KAP</th></tr>';
    $('tbody').innerHTML=list.map(({r,signals,raw,p,ni,f,history})=>{
      const s=signals[k], url=prefix+'#'+encodeURIComponent(r.c);
      return '<tr><td><a href="'+url+'" title="'+esc(r.n)+'">'+esc(r.c)+'</a></td>'+framesList.map(t=>arrow(signals[t],raw[t])).join('')+
        '<td>'+short(s?.last)+'</td><td>'+(s?.ago??'—')+'</td><td>'+fmt(r.px)+'</td><td>'+rates(history)+'</td>'+
        '<td>'+(Number.isFinite(r.pe)?'<a href="'+url+'/degerleme">'+fmt(r.pe)+'</a>':'—')+'</td><td>'+fmt(r.pb)+'</td><td><a href="'+url+'/tablolar">'+fmt(ni)+'</a> <small>'+esc(p)+'</small></td>'+
        '<td>'+link(f?.url,esc(short(f?.kapPub?.slice(0,10))))+' <a href="'+url+'/kap">Dosya</a></td></tr>';
    }).join('') || '<tr><td colspan="14">Bu filtrede eşleşme yok.'+(filter!=='all'&&entries.some(x=>matches(x,k,'all',q))?' <button data-filter="all">Tüm hisselerde göster</button>':'')+'</td></tr>';
    $('.fr-csv').disabled=!list.length;
  }
  $('select').onchange=e=>{k=e.target.value;draw();};
  $('input').oninput=draw;
  $('.fr-filters').onclick=e=>{const v=e.target.closest('button')?.dataset.filter;if(v){filter=v;draw();$('.fr-filters [aria-pressed=true]').focus({preventScroll:true});}};
  $('tbody').onclick=e=>{if(e.target.dataset.filter){filter='all';draw();$('.fr-filters [aria-pressed=true]').focus({preventScroll:true});}};
  $('.fr-csv').onclick=()=>{
    const csv=[['Hisse','Periyot','Mum',...framesList.map(t=>frames[t]),'Son dönüş','Mum önce','Kapanış','F/K','PD/DD','Dönem','Net kâr mn TL','KAP','Kârlı','İşlem'],
      ...list.map(({r,signals,p,ni,f,history})=>[r.c,frames[k],signals[k]?.day,...framesList.map(t=>signals[t]?.dir),signals[k]?.last,signals[k]?.ago,r.px,r.pe,r.pb,p,ni,f?.kapPub,history?.periods[0].w,history?.periods[0].n])];
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob(['\ufeff'+csv.map(row=>row.map(v=>'"'+String(v??'').replace(/"/g,'""')+'"').join(';')).join('\r\n')],{type:'text/csv;charset=utf-8'}));
    a.download='Flip-'+k+'-'+doc.day+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  };
  draw();
}
async function mount(el,rows,day) {
  if (el.dataset.loaded) return;
  el.dataset.loaded='1'; el.textContent='Dönüşler yükleniyor…';
  try {
    const doc=await (await fetch('flip.json',{cache:'no-store'})).json();
    if (doc.day!==day) throw Error('date');
    render(el,rows,doc);
  } catch {
    delete el.dataset.loaded;
    el.innerHTML='Tarama ve piyasa verileri birlikte yüklenemedi. <button>Yeniden dene</button>';
    el.querySelector('button').onclick=()=>mount(el,rows,day);
  }
}
const api={prepare,matches,verdict,render,mount};
globalThis.FlipRadar=api;
})();
