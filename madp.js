'use strict';
const names = ['Geçmiş oran', 'Momentum', 'Ters yön', 'Markov', 'Üçlü dizi', 'Rejim + Markov',
  'Teknik lojistik', 'Karma lojistik', 'Ağaçlar', 'İlk sürüm', 'KNN', 'DTW', 'GARCH', 'EGARCH', 'Birleşik'];
const days = [1,3,5,10,20];
const states = ['Sert düşüş','Düşüş','Yatay','Yükseliş','Sert artış'];
const direction = ['Düşüş','Yatay','Yükseliş'];
const CODE = /^[A-Z0-9.-]{1,14}$/;
const PAGE = 50;
const num = (x,k=1) => Number.isFinite(x) ? x.toLocaleString('tr-TR',{minimumFractionDigits:k,maximumFractionDigits:k}) : '—';
const pct = (x,k=1) => Number.isFinite(x) ? (x<0?'−':'')+'%'+num(Math.abs(x)*100,k) : '—';
const date = x => x ? x.split('-').reverse().join('.') : '—';
const esc = s => String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const skill = r => r ? r.brier[0]-r.brier.at(-1) : null;
const significant = r => Number.isFinite(r?.q) && r.q<=.05 && skill(r)>0;
// Index row per horizon: [final down, flat, up, base down, flat, up] per thousand, skill, q.
const rowProbs = (row,base=false) => row ? row.slice(base?3:0,base?6:3).map(v=>v/1000) : [NaN,NaN,NaN];
const rowSignificant = row => Number.isFinite(row?.[7]) && row[7]<=.05 && row[6]>0;
const table = (head,rows) => '<table><thead><tr>'+head.map(t=>'<th scope="col">'+t+'</th>').join('')+'</tr></thead><tbody>'+rows.join('')+'</tbody></table>';
function row(values,active=false) {
  return '<tr'+(active?' class="active"':'')+'>'+values.map((v,i)=>i?'<td>'+v+'</td>':'<th scope="row">'+v+'</th>').join('')+'</tr>';
}
/** madp@2/@3 snapshots (full detail per stock) as a madp@4 index, so the page works until CI refreshes. */
function toIndex(data) {
  if (data.version==='madp@4') return data;
  const companies={};
  for (const [code,c] of Object.entries(data.companies||{})) {
    if (!CODE.test(code)) continue;
    companies[code]={m:c.market,d:c.date,n:c.rows,q:c.quote,h:c.horizons.map(h=>[...h.forecasts.at(-1),...h.forecasts[0]].map(v=>Math.round(v*1000)).concat([skill(h.test),h.test?.q??null]))};
  }
  return {...data,companies,markets:{},ledger:null,legacy:data.companies};
}
function ledgerRows(summaries,prefix) {
  if (!summaries || typeof summaries!=='object') return [];
  return Object.entries(summaries).filter(([k,s])=>k.startsWith(prefix)&&Array.isArray(s?.horizons))
    .flatMap(([k,s])=>s.horizons.map(r=>({kind:k,market:k.split('-').at(-1),first:s.first,last:s.last,count:s.count,minimum:s.minimum,confirm:s.confirm,...r})));
}
function ledgerTable(summaries,prefix) {
  const rows = ledgerRows(summaries,prefix);
  const kinds = [...new Set(rows.map(r=>r.kind))].map(k=>summaries[k]);
  if (!rows.length || !kinds.some(s=>s.count)) return '<p>Defter henüz başlamadı. İlk kayıt bir sonraki planlı çalışmada yazılır.</p>';
  const total = kinds.reduce((a,s)=>a+(s.count||0),0), first = kinds.map(s=>s.first).filter(Boolean).sort()[0], last = kinds.map(s=>s.last).filter(Boolean).sort().at(-1);
  return '<p>'+date(first)+' – '+date(last)+' arasında '+num(total,0)+' kayıt donduruldu. Sonuç, vadeden sonra '+(kinds[0].confirm??5)+' seans daha geçince bir kez yazılır. Pencerede %40 ya da daha büyük günlük hareket varsa ya da hisse seriden çıktıysa kayıt geçersiz sayılır ve puanlanmaz. Test için en az '+(kinds[0].minimum??60)+' tahmin günü gerekir; q, tüm defterlerin vadeleri için Benjamini–Hochberg düzeltmelidir.</p>'+
    table(['Piyasa','Vade','Sonuçlanan','Bekleyen','Geçersiz','Brier · geçmiş oran','Brier · model','İsabet · geçmiş oran','İsabet · model','q'],rows.map(r=>row([
      esc(r.market),r.h+' gün',num(r.n,0),num(r.pending,0),num(r.void??0,0),num(r.brier?.[0],4),num(r.brier?.[1],4),pct(r.hit?.[0]),pct(r.hit?.[1]),Number.isFinite(r.q)?num(r.q,4):'—'])));
}
function pooledTable(markets,idx) {
  const rows = Object.entries(markets||{}).flatMap(([m,v])=>(v.pooled||[]).filter(Boolean).map((r,i)=>({m,i,fresh:v.fresh,...r})));
  if (!rows.length) return '<p>Havuz testi bir sonraki planlı çalışmada hesaplanır.</p>';
  return table(['Piyasa','Vade','Hisse','Gün','Brier · geçmiş oran','Brier · ilk sürüm','Brier · birleşik','t','q','İlk sürüme göre q'],rows.map(r=>row([
    esc(r.m)+(r.fresh===false?' (eski)':''),r.h+' gün',num(r.stocks,0),num(r.days,0),num(r.brier[0],4),num(r.brier[9],4),num(r.brier.at(-1),4),num(r.t?.at(-1),2),num(r.q,4),num(r.qOld,4)],r.i===idx)));
}
function modelTable(pooled) {
  if (!pooled) return '';
  return table(['Model','Brier','Geçmiş orana göre t','q'],names.map((n,k)=>row([n,num(pooled.brier[k],4),k?num(pooled.t[k],2):'—',k&&k<names.length-1?num(pooled.qModels?.[k],4):k?num(pooled.q,4):'—'],k===names.length-1)));
}
function ranked(latest,idx,n) {
  const items = Object.entries(latest||{}).filter(([k,v])=>CODE.test(k)&&Array.isArray(v?.p?.[idx])&&Array.isArray(v?.b?.[idx]))
    .map(([code,v])=>({code,p:v.p[idx],b:v.b[idx],score:v.p[idx][2]-v.p[idx][0]}))
    .filter(x=>Number.isFinite(x.score));
  items.sort((a,b)=>b.score-a.score||a.code.localeCompare(b.code));
  return {count:items.length,top:items.slice(0,n),bottom:items.slice(Math.max(n,items.length-n)).reverse()};
}
/** Codes of the index filtered by market and significance, sorted. */
function listing(companies,{market='Tümü',only=false,sort='up',idx=2,query=''}) {
  const q = query.trim().toUpperCase();
  const value = k => sort==='skill' ? (companies[k].h[idx]?.[6] ?? -Infinity) : (companies[k].h[idx]?.[2] ?? -Infinity);
  const out = Object.keys(companies).filter(k=>CODE.test(k)&&(market==='Tümü'||companies[k].m===market)&&(!only||rowSignificant(companies[k].h[idx]))&&(!q||k.startsWith(q)));
  out.sort((a,b)=>sort==='code'?a.localeCompare(b):(value(b)-value(a))||a.localeCompare(b));
  return out;
}
function candles(bars) {
  const high = Math.max(...bars.map(b=>b[2])), low = Math.min(...bars.map(b=>b[3]));
  const y = x => 12+186*(high-x)/(high-low||1);
  let lines = '';
  for(let i=0;i<4;i++){
    const v=low+(high-low)*i/3;
    lines+='<path d="M0 '+y(v)+'h478" stroke="var(--line)"/><text x="546" y="'+(y(v)+5)+'" text-anchor="end" fill="var(--muted)" font-size="15">'+num(v,2)+'</text>';
  }
  return '<svg role="img" aria-label="Son 90 seansın düzeltilmiş fiyatları" viewBox="0 0 550 211">'+lines+bars.map(([d,o,h,l,c],i)=>{
    const x=(i+.5)*476/bars.length, color=c>=o?'var(--up)':'var(--down)';
    return '<g stroke="'+color+'" fill="'+color+'"><title>'+date(d)+' · '+num(c,2)+'</title><path d="M'+x+' '+y(h)+'V'+y(l)+'"/><rect x="'+(x-1.42)+'" y="'+y(Math.max(o,c))+'" width="2.84" height="'+Math.max(.7,Math.abs(y(o)-y(c)))+'"/></g>';
  }).join('')+'</svg>';
}
function quoteFor(c,external) {
  const localDate = t=>new Date(t*1000).toLocaleDateString('sv-SE',{
    timeZone:c.market==='BIST'?'Europe/Istanbul':'America/New_York'
  });
  const valid = q=>Number.isFinite(q?.p)&&q.p>0&&Number.isFinite(q.t)&&q.t>0&&q.t*1000<=Date.now()+60000&&localDate(q.t)>=c.date;
  return [c.quote, c.market==='BIST'?external:null].filter(valid).sort((a,b)=>b.t-a.t)[0];
}
function clock(ms) {
  return new Date(ms).toLocaleString('tr-TR',{timeZone:'Europe/Istanbul',day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit'});
}
function boot(raw) {
  const el=id=>document.getElementById(id);
  const html=(id,v)=>{el(id).innerHTML=v;};
  if (!['madp@2','madp@3','madp@4'].includes(raw?.version)) throw Error('missing data');
  const data=toIndex(raw), companies=data.companies, codes=Object.keys(companies).filter(k=>CODE.test(k)).sort();
  if (!codes.length) throw Error('missing data');
  const v4=data.version==='madp@4';
  document.querySelector('h1').textContent='Markov yön araştırması · '+(v4?'V4':data.version==='madp@3'?'V3':'V2');
  if (data.version==='madp@2' && el('blend')) el('blend').insertAdjacentText('afterbegin','Gösterilen sonuçlar V2 ile hesaplandı; bu birleşim bir sonraki planlı çalışmadan itibaren kullanılır. ');
  let idx=2, live={}, panel=null, shown=PAGE, detail=null, code=null;
  const cache={};
  const requested=(window.location.hash||'').slice(1).toUpperCase();
  html('codes',codes.map(k=>'<option value="'+k+'">').join(''));
  code = codes.includes(requested) ? requested : (codes.includes('THYAO')?'THYAO':codes[0]);
  el('ticker').value=code;
  function setTheme(light){
    document.documentElement.classList.toggle('light',light);
    el('theme').textContent=light?'Koyu tema':'Açık tema';
  }
  try { setTheme(JSON.parse(localStorage.getItem('mercek.theme'))==='light'); } catch {}
  el('theme').onclick=()=>{
    const light=!document.documentElement.classList.contains('light');
    setTheme(light);
    try { localStorage.setItem('mercek.theme',JSON.stringify(light?'light':'dark')); } catch {}
  };
  el('desk').hidden=false;
  if (window.location.protocol==='file:' || window.MADP_DATA) el('home').removeAttribute('href');
  function load(k) {
    if (data.legacy) return Promise.resolve(data.legacy[k]);
    if (!cache[k]) cache[k]=fetch('madp/'+encodeURIComponent(k)+'.json',{cache:'no-store'}).then(r=>r.ok?r.json():null).catch(()=>null);
    return cache[k];
  }
  function select(k) {
    if (!companies[k]) return;
    code=k; el('ticker').value=k;
    detail=null;
    drawStock();
    load(k).then(d=>{ if(code===k){ detail=d?.horizons&&(data.legacy||d.date===companies[k].d)?d:false; drawStock(); } });
  }
  const counts=['BIST','ABD'].map(m=>[m,codes.filter(k=>companies[k].m===m).length]).filter(x=>x[1]);
  function drawStatus() {
    const skipped=Object.keys(data.skipped||{}).length;
    el('status').textContent=(data.archive?'Arşiv çalışması. Canlı sinyal kapalı. ':'Araştırma tahmini. ')+counts.map(([m,n])=>m+' '+num(n,0)+' hisse').join(', ')+'. '+
      (skipped?num(skipped,0)+' seri dışarıda (kısa geçmiş, eksik ya da şüpheli veri). ':'')+(!data.archive&&data.fetchedAt?'Hesaplama '+clock(Date.parse(data.fetchedAt))+' TSİ. Olasılıklar her hissenin son tamamlanmış seansına aittir.':'');
  }
  function drawStock() {
    const entry=companies[code], ixrow=entry.h[idx];
    const old = Date.now()-Date.parse(entry.d+'T20:00:00Z')>4*86400000;
    el('stamp').textContent='Son kapanış '+date(entry.d)+'  /  '+num(entry.n,0)+' seans'+(old?' · veri eski':'');
    html('periods',days.map((k,i)=>'<button data-idx="'+i+'" aria-pressed="'+(idx===i)+'">'+k+' gün</button>').join(''));
    html('symbol','<span class="symbol">'+code+'</span> &nbsp; '+esc(entry.m)+' · Son 90 seans');
    const forecast=rowProbs(ixrow);
    el('oddsTitle').textContent=days[idx]+' günlük yön olasılıkları';
    html('odds','<div class="prob">'+[2,1,0].map((j,i)=>'<div>'+direction[j]+'<strong class="'+['up','','down'][i]+'">'+pct(forecast[j])+'</strong></div>').join('')+'</div><div class="bar">'+[2,1,0].map((j,i)=>'<i style="background:var(--'+['up','flat','down'][i]+');width:'+100*forecast[j]+'%"></i>').join('')+'</div>');
    const c=detail;
    if (!c) {
      const msg = c===false ? '<p>Bu hissenin ayrıntısı yüklenemedi.</p>' : '<p>Ayrıntı yükleniyor…</p>';
      for (const id of ['chart','matches','closest','experts','matrix','quality','history','costs','calibration']) html(id,msg);
      html('context',table(['Vade','Yükseliş','Yatay','Düşüş'],entry.h.map((a,i)=>row([days[i]+' gün',...rowProbs(a).slice().reverse().map(v=>pct(v))],i===idx))));
      el('price').textContent=''; html('quote',''); el('volatility').textContent=''; el('source').textContent='';
      return;
    }
    const h=c.horizons[idx], r=h.test;
    const regime=['Düşük','Orta','Yüksek'][c.regime.indexOf(Math.max(...c.regime))];
    const quote=quoteFor(c,live[code]);
    const currency=c.market==='BIST'?' TL':' USD';
    el('price').textContent=quote ? 'Son fiyat '+num(quote.p,2)+currency+' · '+clock(quote.t*1000)+' TSİ · gecikmeli' : 'Düzeltilmiş kapanış '+num(c.bars.at(-1)[4],2)+currency;
    html('chart',candles(c.bars));
    html('quote','<span>'+date(c.bars[0][0])+'</span><span class="num">Kapanış '+num(c.bars.at(-1)[4],2)+currency+'</span><span>'+date(c.date)+'</span>');
    html('context',table(['Vade','Yükseliş','Yatay','Düşüş','Skor'],c.horizons.map((a,i)=>row([a.h+' gün',...a.forecasts.at(-1).slice().reverse().map(v=>pct(v)),num(a.score)],i===idx)))+
      '<p>'+regime+' oynaklık. '+days[idx]+' günlük yatay bant '+pct(Math.expm1(-h.band))+' ile +'+pct(Math.expm1(h.band))+'. Skor, 50’ye yükseliş ve düşüş olasılıkları farkının 50 katını ekler.</p>');
    el('matchTitle').textContent='Benzer hareketlerden '+h.h+' seans sonra';
    html('matches',table(['Yöntem','Örnek','Yükseliş','Ortalama','Ortanca'],h.neighbours.map((n,j)=>
      row([names[10+j],n.n,pct(n.up),pct(n.mean,2),pct(n.median,2)]))));
    html('closest',h.neighbours.map((n,j)=>table([names[10+j]+' bitiş','Vade sonu','Getiri'],n.first.map(([a,b,v])=>row([date(a),date(b),pct(v,2)])))).join(''));
    el('expertTitle').textContent=h.h+' günlük model tahminleri';
    const weight=j=>j===14?1:!h.blend?(j===0?null:j===9?.5:.5*h.weights[j-10]):j===0?h.blend[0]:j===9?h.blend[1]:h.blend[2]*h.weights[j-10];
    html('experts',table(['Model','Yükseliş','Yatay','Düşüş','Ağırlık'],[0,9,10,11,12,13,14].map(j=>
      row([names[j],...h.forecasts[j].slice().reverse().map(v=>pct(v)),pct(weight(j))],j===14))));
    el('volatility').textContent='Bir sonraki seans için tahmini oynaklık GARCH modelinde '+pct(c.sigma[0],2)+', EGARCH modelinde '+pct(c.sigma[1],2)+'. Bu değerler getirinin ne kadar dalgalanabileceğini gösterir.';
    html('matrix',table(['Bugün / Yarın','S1','S2','S3','S4','S5'],c.matrix.map((a,i)=>'<tr class="'+(c.state===i?'active':'')+'"><th scope="row">S'+(i+1)+' '+states[i]+'</th>'+a.map((v,j)=>'<td title="'+c.counts[i][j]+' geçiş" style="background:color-mix(in srgb,var(--'+['down','down','flat','up','up'][j]+') '+Math.min(35,v*75)+'%,var(--pane))">'+pct(v,0)+'</td>').join('')+'</tr>'))+
      '<p>Son durum <b class="gold">S'+(c.state+1)+' '+states[c.state]+'</b>. Bu durumdan sonra '+h.support+' adet '+days[idx]+' günlük sonuç var. Son üç durumun tam sırası '+h.triples+' kez gözlendi. Her satır yarının olası durumlarını gösterir.</p>');
    const metrics=(stats,ids)=>stats?table(['Model','İsabet','Brier','Log kaybı'],ids.map(j=>row([names[j],pct(stats.hit[j]),num(stats.brier[j],4),num(stats.log[j],4)],j===14))):'<p>Yeterli gözlem yok.</p>';
    const q=ixrow?.[7];
    html('quality',metrics(r,[0,3,6,9,14])+(r?'<p>'+date(h.first)+' – '+date(h.last)+' arasında '+r.n+' tahmin. Üç sınıftan en olası olanın isabeti ölçülür. Brier ve log kaybında küçük değer daha iyidir.</p><p class="gold">'+(rowSignificant(ixrow)?'Bu hissede geçmiş orana göre anlamlı iyileşme.':'Bu hissede istatistiksel olarak doğrulanmış iyileşme yok.')+' q = '+num(q,4)+' ('+num(codes.length*5,0)+' hisse-vade testi arasında düzeltilmiş).</p><p>İlk sürüme göre Brier farkı '+num(r.brier[9]-r.brier[14],5)+'. Pozitif değer daha düşük hatayı gösterir. Tek hissede güç düşüktür; asıl test aşağıdaki havuz testidir.</p>':''));
    el('historyTitle').textContent=code+' · '+h.h+' günlük son 10 sonuç';
    html('history',table(['Tahmin tarihi','Yükseliş','Yatay','Düşüş','Gerçekleşen'],h.recent.slice(-10).reverse().map(([d,a,b,u,y])=>row([date(d),pct(u),pct(b),pct(a),direction[y]]))));
    const sc=h.scenario,sim=c.simulation?.[h.h-1],dist=h.distribution;
    html('costs',(dist?'<p>Aynı başlangıç durumundaki geçmiş '+h.h+' günlük getirilerin ortalaması '+pct(dist[0]) +', ortancası '+pct(dist[2])+'. 5. ve 95. yüzdelikler '+pct(dist[1])+' ile '+pct(dist[3])+'.</p>':'')+(sc?'<p>2025 sonrası tek hisse denemesi. Yükseliş olasılığı en az %50, düşüşe farkı en az 15 puansa sonraki seansta kapanıştan giriş. '+h.h+' seans elde tutma. Aynı anda tek pozisyon, nakit getirisi sıfır. BIST tavanında alım iptal, tabanında satış ertelenir. Likidite ve vergi etkileri ayrıca modellenmedi.</p><p>'+sc.trades+' giriş, '+sc.rejected+' iptal, '+sc.delayed+' gecikme, '+sc.unsold+' açık pozisyon. Açık pozisyonlar son fiyattan değerlenir.</p>'+table(['Tek yön maliyeti','Net birikimli getiri'],['low','base','high'].map((k,i)=>row([['%0,10','%0,20','%0,40'][i],pct(sc.net[k],2)],i===1)).concat(row(['Al ve tut (%0,20)',pct(sc.hold,2)]))):'')+
      (sim?'<p>'+h.h+' günlük 10.000 Markov benzetiminde 5., 50. ve 95. yüzdelikler '+sim.map(v=>pct(v)).join(' / ')+'. Geçişler sabit, getiriler geçmişteki karşılık gelen durumdan örneklenir. Bu aralık doğrulanmış bir güven aralığı değildir.</p>':''));
    html('calibration','<p>2025 ve sonrası</p>'+metrics(r,names.map((_,i)=>i))+'<p>2025 öncesi</p>'+metrics(h.pre,names.map((_,i)=>i))+'<p>2025 ve sonrasında yükseliş olasılığının kalibrasyonu</p>'+table(['Aralık','Adet','Tahmin','Gerçek'],h.bins.map(([k,n,v,y])=>row(['%'+k*10+'–'+(k+1)*10,n,pct(v),pct(y)]))));
    const url=/^https:\/\/github\.com\/[A-Za-z0-9._/-]+$/.test(c.source);
    el('source').innerHTML='Seri başlangıcı '+date(c.start)+'. '+(url?'<a rel="noopener" href="'+c.source+'">Günlük fiyat arşivi</a>. Düzeltmeler bağımsız doğrulanmadı.':'Veri kaynağı '+esc(c.source)+'; temettüler Mercek düzeltmesiyle getiriye eklenir.')+' İşlemsiz satırlar çıkarılır. Vadeler işlem görülen gözlemler üzerinden sayılır.';
  }
  function drawList() {
    const filtered=listing(companies,{market:el('market').value,only:el('only').checked,sort:el('sort').value,idx,query:el('filter').value});
    el('listTitle').textContent=days[idx]+' günlük hisse karşılaştırması';
    html('list',filtered.length?'<p>'+num(filtered.length,0)+' hisse. </p>'+table(['Hisse','Piyasa','Yükseliş','Yatay','Düşüş','Hata azalması','q','Son veri'],filtered.slice(0,shown).map(k=>{
      const a=companies[k].h[idx];
      return row(['<button data-code="'+k+'">'+k+'</button>',esc(companies[k].m),...rowProbs(a).slice().reverse().map(v=>pct(v)),num(a?.[6],4),num(a?.[7],4),date(companies[k].d)],k===code);
    }))+(filtered.length>shown?'<p><button id="more">'+num(Math.min(PAGE,filtered.length-shown),0)+' hisse daha göster</button></p>':'')+'<p>Hata azalması, 2025 sonrasında geçmiş oranların Brier değerinden birleşik modelin değerini çıkarır. Pozitif sonuç daha düşük hata gösterir. q, tüm hisse ve vadeler için düzeltilmiştir; tek tek hisselerde anlamlılık beklenmez.</p>':'<p>Bu filtreyle eşleşen hisse yok.</p>');
  }
  function drawPooled() {
    html('pooled',pooledTable(data.markets,idx)+'<p>Her gün, o gün test satırı olan tüm hisselerin Brier kaybı ortalanır; günlük farklar Newey–West ile sınanır (gecikme en az 5 ya da vadenin iki katı). q, iki piyasa ve beş vade için Benjamini–Hochberg düzeltmelidir. Aynı tarihteki hisseler bağımsız sayılmaz. 2025 sonrası geliştirme sırasında incelendiği için bu tablo da keşif niteliğindedir; temiz sınama tahmin defteridir.</p>');
    const m=companies[code]?.m;
    const pooled=data.markets?.[m]?.pooled?.[idx];
    html('models',pooled?'<p>'+esc(m)+' · '+days[idx]+' gün · tüm modeller (keşif amaçlı, q '+(names.length-2)+' model × beş vade × iki piyasa için düzeltilmiş)</p>'+modelTable(pooled):'<p>Bu piyasa için havuz testi yok.</p>');
    html('ledger',ledgerTable(data.ledger,'stock-'));
  }
  function drawPanel() {
    const m=companies[code]?.m, p=panel?.markets?.[m];
    if(!p) { el('panelBox').hidden=true; return; }
    const k=p.horizons.findIndex(a=>a.h===days[idx]), a=p.horizons[k];
    if(!a) return;
    el('panelBox').hidden=false;
    el('panelTitle').textContent='Havuz modeli · likit '+m+' · '+days[idx]+' gün';
    const r=ranked(p.latest,k,10);
    const list=items=>table(['Hisse','Yükseliş','Yatay','Düşüş','Geçmiş oran yükseliş'],items.map(x=>row([x.code,pct(x.p[2]),pct(x.p[1]),pct(x.p[0]),pct(x.b[2])])));
    html('panelStats','<p>Son kapanış '+date(p.date)+'. Her seansta en likit '+p.top+' hisse, toplam '+num(p.stocks,0)+' seri. '+r.count+' hissenin bugünkü tahmini var.</p>'+
      table(['Vade','Gözlem','Tahmin günü','Brier · geçmiş oran','Brier · Markov','Brier · havuz','İsabet · geçmiş oran','İsabet · havuz','q'],p.horizons.map((b,i)=>{
        const t=b.test;
        return row([b.h+' gün',num(t?.n,0),num(t?.days,0),num(t?.brier[0],4),num(t?.brier[1],4),num(t?.brier[2],4),pct(t?.hit[0]),pct(t?.hit[2]),num(t?.q,4)],i===k);
      }))+'<p>2025 ve sonrası, her tahmin o gün bilinen verilerle. Brier farkı tarih başına ortalanır, Newey–West testi uygulanır; q beş vade arasında Benjamini–Hochberg düzeltmelidir.</p>');
    html('panelTop','<h3>En yüksek yükseliş − düşüş farkı</h3>'+list(r.top));
    html('panelBottom','<h3>En düşük yükseliş − düşüş farkı</h3>'+list(r.bottom));
    const sp=a.spread;
    html('panelMore',(sp?'<p>Sıralama tanısı: her seansta havuz skoru en yüksek beşte birlik ile en düşük beşte birlik arasındaki ortalama '+a.h+' seanslık log getiri farkı '+pct(sp.mean,2)+' ('+sp.days+' seans, t = '+num(sp.t,2)+'). Giriş sonraki seans kapanışı. Brüttür; maliyet, tavan/taban ve kapasite yoktur. İşlem simülasyonu değildir.</p>':'')+
      '<p>Yükseliş olasılığının kalibrasyonu (2025 ve sonrası)</p>'+table(['Aralık','Adet','Tahmin','Gerçek'],a.bins.map(([b,n,v,y])=>row(['%'+b*10+'–'+(b+1)*10,num(n,0),pct(v),pct(y)]))));
    html('panelLedger',ledgerTable(data.ledger,'panel-'+m));
  }
  function draw() { drawStatus(); drawStock(); drawList(); drawPooled(); drawPanel(); }
  for(const id of ['market','sort','only']) el(id).onchange=()=>{shown=PAGE;drawList();};
  el('filter').oninput=()=>{shown=PAGE;drawList();};
  el('ticker').onchange=()=>{const k=el('ticker').value.trim().toUpperCase(); if(companies[k]){select(k);drawList();drawPooled();drawPanel();}};
  el('periods').onclick=e=>{if(e.target.dataset.idx!==undefined){idx=Number(e.target.dataset.idx);draw();el('periods').children[idx].focus();}};
  el('list').onclick=e=>{
    if(e.target.id==='more'){shown+=PAGE;drawList();return;}
    if(e.target.dataset.code){select(e.target.dataset.code);drawList();drawPooled();drawPanel();el('ticker').focus();window.scrollTo(0,0);}
  };
  draw();
  select(code);
  if(!data.archive && !window.MADP_DATA){
    fetch('madp-panel.json',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(d=>{
      if(d?.version==='madp-panel@2'&&d.markets){panel=d;drawPanel();}
    }).catch(()=>{});
    fetch('live.json',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(d=>{
      if(d?.prices){live=d.prices;drawStock();}
    }).catch(()=>{});
  }
}
if(typeof module!=='undefined') module.exports={skill,significant,pct,candles,quoteFor,ledgerRows,ranked,ledgerTable,toIndex,listing,rowProbs,rowSignificant,pooledTable,esc};
else (window.MADP_DATA?Promise.resolve(window.MADP_DATA):fetch('madp.json',{cache:'no-store'}).then(r=>r.json())).then(boot).catch(()=>{document.getElementById('status').textContent='Araştırma verisi yüklenemedi. Mercek menüsüne dönebilirsiniz.';});
