'use strict';
const names = ['Geçmiş oran', 'Momentum', 'Ters yön', 'Markov', 'Üçlü dizi', 'Rejim + Markov',
  'Teknik lojistik', 'Karma lojistik', 'Ağaçlar', 'İlk sürüm', 'KNN', 'DTW', 'GARCH', 'EGARCH', 'Birleşik V2'];
const days = [1,3,5,10,20];
const states = ['Sert düşüş','Düşüş','Yatay','Yükseliş','Sert artış'];
const direction = ['Düşüş','Yatay','Yükseliş'];
const num = (x,k=1) => Number.isFinite(x) ? x.toLocaleString('tr-TR',{minimumFractionDigits:k,maximumFractionDigits:k}) : '—';
const pct = (x,k=1) => Number.isFinite(x) ? (x<0?'−':'')+'%'+num(Math.abs(x)*100,k) : '—';
const date = x => x ? x.split('-').reverse().join('.') : '—';
const skill = r => r ? r.brier[0]-r.brier.at(-1) : null;
const significant = r => Number.isFinite(r?.q) && r.q<=.05 && skill(r)>0;
const table = (head,rows) => '<table><thead><tr>'+head.map(t=>'<th scope="col">'+t+'</th>').join('')+'</tr></thead><tbody>'+rows.join('')+'</tbody></table>';
function row(values,active=false) {
  return '<tr'+(active?' class="active"':'')+'>'+values.map((v,i)=>i?'<td>'+v+'</td>':'<th scope="row">'+v+'</th>').join('')+'</tr>';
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
function boot(data) {
  const el=id=>document.getElementById(id);
  const html=(id,v)=>{el(id).innerHTML=v;};
  const companies = data.companies, codes = Object.keys(companies).filter(k=>/^[A-Z0-9.-]{1,14}$/.test(k));
  if (!codes.length || data.version!=='madp@2') throw Error('missing data');
  let idx=2, live={};
  const requested=(window.location.hash||'').slice(1).toUpperCase();
  html('ticker',codes.map(k=>'<option>'+k+'</option>').join(''));
  if(codes.includes(requested)) el('ticker').value=requested;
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
  function draw() {
    const code=el('ticker').value,c=companies[code],h=c.horizons[idx],r=h.test,forecast=h.forecasts.at(-1);
    const old = Date.now()-Date.parse(c.date+'T20:00:00Z')>4*86400000;
    const regime=['Düşük','Orta','Yüksek'][c.regime.indexOf(Math.max(...c.regime))];
    el('status').textContent=(data.archive?'Arşiv çalışması. Canlı sinyal kapalı. ':old?'Veri eski. Canlı sinyal kapalı. ':'Araştırma tahmini. ')+codes.length+' hisse incelendi. '+(Object.keys(data.skipped).length?'Verisi yetersiz olanlar — '+Object.keys(data.skipped).join(', '):'');
    el('stamp').textContent='Son kapanış '+date(c.date)+'  /  '+num(c.rows,0)+' seans';
    html('periods',days.map((k,i)=>'<button data-idx="'+i+'" aria-pressed="'+(idx===i)+'">'+k+' gün</button>').join(''));
    html('symbol','<span class="symbol">'+code+'</span> &nbsp; '+c.market+' · Son 90 seans');
    const quote=quoteFor(c,live[code]);
    const currency=c.market==='BIST'?' TL':' USD';
    el('price').textContent=quote ? 'Son fiyat '+num(quote.p,2)+currency+' · '+clock(quote.t*1000)+' TSİ · gecikmeli' : 'Düzeltilmiş kapanış '+num(c.bars.at(-1)[4],2)+currency;
    if(!data.archive && data.fetchedAt) el('status').textContent+=' Veri çekimi '+clock(Date.parse(data.fetchedAt))+' TSİ. Olasılıklar son tamamlanmış seansa aittir.';
    html('chart',candles(c.bars));
    html('quote','<span>'+date(c.bars[0][0])+'</span><span class="num">Kapanış '+num(c.bars.at(-1)[4],2)+(c.market==='BIST'?' TL':' USD')+'</span><span>'+date(c.date)+'</span>');
    el('oddsTitle').textContent=h.h+' günlük yön olasılıkları';
    el('listTitle').textContent=h.h+' günlük hisse karşılaştırması';
    html('odds','<div class="prob">'+[2,1,0].map((j,i)=>'<div>'+direction[j]+'<strong class="'+['up','','down'][i]+'">'+pct(forecast[j])+'</strong></div>').join('')+'</div><div class="bar">'+[2,1,0].map((j,i)=>'<i style="background:var(--'+['up','flat','down'][i]+');width:'+100*forecast[j]+'%"></i>').join('')+'</div>');
    html('context',table(['Vade','Yükseliş','Yatay','Düşüş','Skor'],c.horizons.map((a,i)=>row([a.h+' gün',...a.forecasts.at(-1).slice().reverse().map(v=>pct(v)),num(a.score)],i===idx)))+
      '<p>'+regime+' oynaklık. '+days[idx]+' günlük yatay bant '+pct(Math.expm1(-h.band))+' ile +'+pct(Math.expm1(h.band))+'. Skor, 50’ye yükseliş ve düşüş olasılıkları farkının 50 katını ekler.</p>');
    el('matchTitle').textContent='Benzer hareketlerden '+h.h+' seans sonra';
    html('matches',table(['Yöntem','Örnek','Yükseliş','Ortalama','Ortanca'],h.neighbours.map((n,j)=>
      row([names[10+j],n.n,pct(n.up),pct(n.mean,2),pct(n.median,2)]))));
    html('closest',h.neighbours.map((n,j)=>table([names[10+j]+' bitiş','Vade sonu','Getiri'],n.first.map(([a,b,r])=>row([date(a),date(b),pct(r,2)])))).join(''));
    el('expertTitle').textContent=h.h+' günlük model tahminleri';
    html('experts',table(['Model','Yükseliş','Yatay','Düşüş','Ağırlık'],[9,10,11,12,13,14].map(j=>
      row([names[j],...h.forecasts[j].slice().reverse().map(v=>pct(v)),j===14?'%100':pct(j===9 ? .5 : .5*h.weights[j-10])],j===14))));
    el('volatility').textContent='Bir sonraki seans için tahmini oynaklık GARCH modelinde '+pct(c.sigma[0],2)+', EGARCH modelinde '+pct(c.sigma[1],2)+'. Bu değerler getirinin ne kadar dalgalanabileceğini gösterir.';
    html('matrix',table(['Bugün / Yarın','S1','S2','S3','S4','S5'],c.matrix.map((a,i)=>'<tr class="'+(c.state===i?'active':'')+'"><th scope="row">S'+(i+1)+' '+states[i]+'</th>'+a.map((v,j)=>'<td title="'+c.counts[i][j]+' geçiş" style="background:color-mix(in srgb,var(--'+['down','down','flat','up','up'][j]+') '+Math.min(35,v*75)+'%,var(--pane))">'+pct(v,0)+'</td>').join('')+'</tr>'))+
      '<p>Son durum <b class="gold">S'+(c.state+1)+' '+states[c.state]+'</b>. Bu durumdan sonra '+h.support+' adet '+days[idx]+' günlük sonuç var. Son üç durumun tam sırası '+h.triples+' kez gözlendi. Her satır yarının olası durumlarını gösterir.</p>');
    function metrics(stats,ids){
      return stats?table(['Model','İsabet','Brier','Log kaybı'],ids.map(j=>row([names[j],pct(stats.hit[j]),num(stats.brier[j],4),num(stats.log[j],4)],j===14))):'<p>Yeterli gözlem yok.</p>';
    }
    html('quality',metrics(r,[0,3,6,9,14])+(r?'<p>'+date(h.first)+' – '+date(h.last)+' arasında '+r.n+' tahmin. Üç sınıftan en olası olanın isabeti ölçülür. Brier ve log kaybında küçük değer daha iyidir.</p><p class="gold">'+(significant(r)?'Referansa göre anlamlı iyileşme.':'İstatistiksel olarak doğrulanmış iyileşme yok.')+' q = '+num(r.q,4)+'</p><p>İlk sürüme göre Brier farkı '+num(r.brier[9]-r.brier[14],5)+' (q = '+num(r.qOld,4)+'). Pozitif değer daha düşük hatayı gösterir.</p>':''));
    const filtered=codes.filter(k=>(el('market').value==='Tümü'||companies[k].market===el('market').value)&&(!el('only').checked||significant(companies[k].horizons[idx].test)));
    const value=k=>{const a=companies[k].horizons[idx];return el('sort').value==='skill'?(skill(a.test)??-Infinity):a.forecasts.at(-1)[2];};
    filtered.sort((a,b)=>el('sort').value==='code'?a.localeCompare(b):value(b)-value(a));
    html('list',filtered.length?table(['Hisse','Piyasa','Yükseliş','Yatay','Düşüş','Hata azalması','q','Son veri'],filtered.map(k=>{
      const a=companies[k].horizons[idx];
      return row(['<button data-code="'+k+'">'+k+'</button>',companies[k].market,...a.forecasts.at(-1).slice().reverse().map(v=>pct(v)),num(skill(a.test),4),num(a.test?.q,4),date(companies[k].date)],k===code);
    }))+'<p>Hata azalması, geçmiş oranların Brier değerinden birleşik modelin değerini çıkarır. Pozitif sonuç daha düşük hata gösterir.</p>':'<p>Bu filtreyle eşleşen hisse yok.</p>');
    el('historyTitle').textContent=code+' · '+h.h+' günlük son 10 sonuç';
    html('history',table(['Tahmin tarihi','Yükseliş','Yatay','Düşüş','Gerçekleşen'],h.recent.slice(-10).reverse().map(([d,a,b,u,y])=>row([date(d),pct(u),pct(b),pct(a),direction[y]]))));
    const sc=h.scenario,sim=c.simulation?.[h.h-1];
    const dist=h.distribution;
    html('costs',(dist?'<p>Aynı başlangıç durumundaki geçmiş '+h.h+' günlük getirilerin ortalaması '+pct(dist[0]) +', ortancası '+pct(dist[2])+'. 5. ve 95. yüzdelikler '+pct(dist[1])+' ile '+pct(dist[3])+'.</p>':'')+(sc?'<p>2025 sonrası tek hisse denemesi. Yükseliş olasılığı en az %50, düşüşe farkı en az 15 puansa sonraki seansta kapanıştan giriş. '+h.h+' seans elde tutma. Aynı anda tek pozisyon, nakit getirisi sıfır. BIST tavanında alım iptal, tabanında satış ertelenir. Likidite ve vergi etkileri ayrıca modellenmedi.</p><p>'+sc.trades+' giriş, '+sc.rejected+' iptal, '+sc.delayed+' gecikme, '+sc.unsold+' açık pozisyon. Açık pozisyonlar son fiyattan değerlenir.</p>'+table(['Tek yön maliyeti','Net birikimli getiri'],['low','base','high'].map((k,i)=>row([['%0,10','%0,20','%0,40'][i],pct(sc.net[k],2)],i===1)).concat(row(['Al ve tut (%0,20)',pct(sc.hold,2)]))):'')+
      (sim?'<p>'+h.h+' günlük 10.000 Markov benzetiminde 5., 50. ve 95. yüzdelikler '+sim.map(v=>pct(v)).join(' / ')+'. Geçişler sabit, getiriler geçmişteki karşılık gelen durumdan örneklenir. Bu aralık doğrulanmış bir güven aralığı değildir.</p>':''));
    html('calibration','<p>2025 ve sonrası</p>'+metrics(r,names.map((_,i)=>i))+'<p>2025 öncesi</p>'+metrics(h.pre,names.map((_,i)=>i))+'<p>2025 ve sonrasında yükseliş olasılığının kalibrasyonu</p>'+table(['Aralık','Adet','Tahmin','Gerçek'],h.bins.map(([k,n,v,y])=>row(['%'+k*10+'–'+(k+1)*10,n,pct(v),pct(y)]))));
    const url=/^https:\/\/github\.com\/[A-Za-z0-9._/-]+$/.test(c.source);
    html('source','Seri başlangıcı '+date(c.start)+'. '+(url?'<a rel="noopener" href="'+c.source+'">Günlük fiyat arşivi</a>. Düzeltmeler bağımsız doğrulanmadı.':'Veri kaynağı '+(data.archive?'yerel CSV':'Yahoo Finance ve Mercek temettü düzeltmesi')+'.')+' Seçilmiş hisseler tüm piyasayı temsil etmez. İşlemsiz satırlar çıkarılır. Vadeler işlem görülen gözlemler üzerinden sayılır.');
  }
  for(const id of ['ticker','market','sort','only']) el(id).onchange=draw;
  el('periods').onclick=e=>{if(e.target.dataset.idx!==undefined){idx=Number(e.target.dataset.idx);draw();el('periods').children[idx].focus();}};
  el('list').onclick=e=>{if(e.target.dataset.code){el('ticker').value=e.target.dataset.code;draw();el('ticker').focus();window.scrollTo(0,0);}};
  draw();
  if(!data.archive && !window.MADP_DATA){
    fetch('live.json',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(d=>{
      if(d?.prices){live=d.prices;draw();}
    }).catch(()=>{});
  }
}
if(typeof module!=='undefined') module.exports={skill,significant,pct,candles,quoteFor};
else (window.MADP_DATA?Promise.resolve(window.MADP_DATA):fetch('madp.json',{cache:'no-store'}).then(r=>r.json())).then(boot).catch(()=>{document.getElementById('status').textContent='Araştırma verisi yüklenemedi. Mercek menüsüne dönebilirsiniz.';});
