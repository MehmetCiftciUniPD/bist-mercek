'use strict';
// Filter panel for the BIST list: screens grouped under headings, each with a line on what it is for, the number of
// companies it finds and a checkbox. Selected filters combine (a company must pass all of them) and show above the
// list as removable tags. Layout follows IBM Carbon's filtering pattern: categories stacked vertically, a clear action
// per category and one for all, and the closed panel's button shows how many filters are on.
(function () {
const GROUP_HELP = {
  'Şirket olayları': 'Şirketin ya da yöneticilerinin son kararları: haber akışını takip etmek için.',
  'Kurum ve yabancı akışı': 'Kurumların ve yabancıların para akışı: büyük oyuncuların yönünü görmek için.',
  'Temel sağlamlık': 'Kârlılık ve bilanço: sağlam şirketleri zayıflardan ayırmak için.',
  'Faktör ve likidite': 'Sayısal skorlar ve işlem hacmi: aday listesini daraltmak ve alınıp satılabilirliği kontrol etmek için.',
  'Smart money · yukarı yönlü': 'Yukarı yönlü yapı işaretleri. Alım sinyali değildir: BIST’te yeni kırılımlar izleyen haftada ortalamanın gerisinde kaldı, dip süpürmesinden sonra fark ölçülmedi.',
  'Smart money · aşağı yönlü': 'Aşağı yönlü yapı işaretleri: elinizdeki hissede zayıflamayı erken görmek için. BIST’te yeni aşağı dönüşlerden sonra hisseler izleyen ayda ortalamanın gerisinde kaldı; tepe süpürmesinden sonra fark ölçülmedi.',
  'Literatür · teknik': 'Akademik makalelerdeki fiyat kuralları; BIST sonuçları Literatür sayfasında.',
  'Literatür · temel': 'Akademik makalelerdeki bilanço kuralları; BIST sonuçları Literatür sayfasında.',
  'Literatür · olay': 'Akademik makalelerdeki olay kuralları; BIST sonuçları Literatür sayfasında.',
  'İndikatör işaretleri': 'İndikatör Lab’deki işaretler; geçmiş başarıları o sayfada.',
  'Risk ve uyarılar': 'Dikkat gerektiren hisseler: kaçınmak ya da ayrıca incelemek için.',
  'Listem': 'Kendi izleme listeniz ve hazır analizler.',
};
const HELP = {
  watch: 'Yıldızladığınız hisseler (bu tarayıcıda saklanır).',
  ai: 'Yapay zekâ özeti hazır olan şirketler.',
  bb: 'Son bir ayda kendi payını geri alanlar: yönetimin hisseyi ucuz bulduğuna dair bir işaret olabilir.',
  bbdd: 'Geri alım yapan ve zirvesinden %30’dan fazla düşmüş olanlar.',
  fund: 'Tasfiyedeki fonlardan borsa dışında pay alanlar.',
  cand: 'Tasfiyedeki fonlarda payı olup henüz alım bildirmeyenler.',
  ins: 'Son 30 günde yönetici ve hakim ortakların net alım yaptığı şirketler.',
  div: 'Nakit kâr payı dağıtım kararı alanlar (kayıtlar Temmuz 2026’dan beri): temettü geliri arayanlar için.',
  bonus: 'Bedelsiz sermaye artırımı kararı alanlar (kayıtlar Temmuz 2026’dan beri; vazgeçenler hariç).',
  ipo: 'Son bir yılda borsaya gelenler.',
  f3: 'Aynı kurucunun fonlarının toplam payı, kurucunun son KAP bildirimine göre %3 ve üzerinde olanlar.',
  tk: 'En son takas raporunda kurumsal girişi olanlar.',
  fr: 'Yabancı payı bu hafta en az 0,5 puan artan ya da 5 gün ve üzeri art arda yükselenler.',
  streak: 'Son beş yılın her birinde kâr edenler: istikrarlı şirketleri bulmak için.',
  pscore: 'Son 12 ayda kâr eden ve kârı ana işinden gelenler: F/K’sı daha güvenilir okunur.',
  psother: 'Kârının çoğu yatırım, parasal kazanç ya da vergi gelirinden gelenler: F/K olduğundan düşük görünebilir.',
  netcash: 'Nakdi ve kısa vadeli yatırımları borcundan fazla olanlar: borç riski düşük şirketler.',
  equity: 'Varlıklarının en az yarısı özkaynakla finanse edilenler.',
  loss: 'Son 12 ayın toplamında zarar edenler.',
  fhigh: 'Piotroski F-skoru 7 ve üstü: finansal durumu iyileşen şirketler.',
  zsafe: 'Altman Z skoruna göre iflas riski düşük bölgede olanlar.',
  qsn: 'Sektörüne göre birleşik faktör skoru 80 ve üstü, işlem hacmi yeterli olanlar.',
  qc: 'Birleşik faktör skoru 80 ve üstü (yöntem Faktörler sayfasında).',
  liq: 'Günlük işlem hacmi 50 milyon TL’nin üstünde: kolay alınıp satılanlar.',
  qlb: 'Endeksle birlikte hareketi zayıf olanlar (beta < 0,7). Oynaklığı düşük demek değildir.',
  beat: 'Son bir yılda BIST 100’den iyi getiri sağlayanlar.',
  risk: 'Kayyım, yakın izleme pazarı, SPK yaptırımı ya da tedbir gibi yüksek risk işareti olanlar.',
  spk: 'Son bir yılda SPK’dan suç duyurusu ya da işlem yasağı alanlar.',
  cb: 'Son 30 günde 5 kez ya da daha sık devre kesiciye takılanlar: aşırı oynak hisseler.',
  warn: 'Verisinde tutarsızlık işareti olanlar: rakamları kaynaktan kontrol edin.',
  lit_hi52: '52 haftalık zirvesine yakın olanlar: güçlü eğilimi süren hisseler.',
  lit_mom: 'Son 12 ayda (son ay hariç) en çok yükselenler: momentum stratejisi.',
  lit_minervini: 'Uzun vadeli yükseliş eğiliminin tüm koşullarını sağlayanlar.',
  lit_golden: '50 günlük ortalaması son 10 günde 200 günlüğü yukarı kesenler.',
  lit_sma200: 'Fiyatı 200 günlük ortalamanın üstünde olanlar: uzun vadeli eğilim yukarı.',
  lit_rsi2: '200 günlük ortalamanın üstündeyken kısa süreli sert geri çekilenler.',
  lit_donchian: 'Fiyatı son 20 günün zirvesini aşanlar: kırılım takibi.',
  lit_pocket: 'Yükselişte hacmin son düşüş günlerini aştığı hisseler.',
  lit_hivol: 'Son 5 günün hacmi ortalamanın iki katını aşan ve yükselenler: ilgi artışı.',
  lit_squeeze: 'Bollinger bantları daralanlar: sert hareket öncesi sıkışma.',
  lit_nr7: 'Son günkü fiyat aralığı son yedi günün en darı olanlar.',
  lit_darvas: 'Yatay kutudan yukarı çıkanlar.',
  lit_adx: 'ADX’e göre güçlü yükseliş eğiliminde olanlar.',
  lit_lowvol: 'Oynaklığı düşük olanlar: daha sakin fiyat hareketi.',
  lit_beta: 'Piyasa hareketlerinden en az etkilenenler (düşük beta).',
  lit_max: 'Son ayda tek günlük aşırı yükselişi olanlar: piyango etkisi, dikkat.',
  lit_dogs: 'En büyük 30 likit hisse içinde temettü verimi en yüksek 10 hisse.',
  lit_piotroski: 'Piotroski F-skoru 8 ve üstü: bilançosu güçlenenler.',
  lit_magic: 'Greenblatt sihirli formülü: hem ucuz hem kârlı olanlar.',
  lit_altman: 'Altman Z’’ skoruna göre güvenli bölgede olanlar.',
  lit_beneish: 'Beneish M-skoru kâr makyajı riski gösterenler: dikkat.',
  lit_gp: 'Varlıklarına göre brüt kârı yüksek olanlar.',
  lit_accrual: 'Kârı nakit akışıyla desteklenenler (düşük tahakkuk).',
  lit_issue: 'Son yılda halka arz ya da bedelliyle nakit toplayanlar: dikkat.',
  lit_graham: 'Graham’ın ucuzluk ölçütlerini (F/K, PD/DD, cari oran) sağlayanlar.',
  lit_buyback: 'Son ayda geri alım yapan ve PD/DD’si piyasanın ucuz %40’ında olanlar.',
  lit_insider: 'İçeriden kişilerin net alım yaptığı şirketler.',
};

if (typeof SmcFilters !== 'undefined') Object.assign(HELP, SmcFilters.HELP);   // smcfilters.js, loaded before this file

const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
// Turkish-insensitive search: lower case, dotted and dotless i alike, accents dropped.
const fold = s => String(s ?? '').toLocaleLowerCase('tr').replace(/ı/g, 'i').normalize('NFD').replace(/[\u0300-\u036f]/g, '');

// groups: [[title, keys]], screens: [[key, name]]. Keys with no screen are left out, empty groups too.
function build(groups, screens) {
  const name = new Map(screens.map(s => [s[0], s[1]]));
  return groups.map(([title, keys]) => ({ title, help: GROUP_HELP[title] || '', items: keys.filter(k => name.has(k)).map(k => ({ k, name: name.get(k), help: HELP[k] || '' })) }))
    .filter(g => g.items.length);
}

// Panel body. selected: Set of keys, count(k): companies a filter finds, q: search text (matches name or help).
function panel(groups, { selected = new Set(), count = () => null, q = '' } = {}) {
  const fq = fold(q.trim());
  const hit = it => !fq || fold(it.name + ' ' + it.help).includes(fq);
  let any = false;
  const html = groups.map((g, i) => {
    const items = g.items.filter(hit);
    if (!items.length) return '';
    any = true;
    const on = g.items.filter(it => selected.has(it.k)).length;
    // The group's purpose sits in the summary, so it reads before the group is opened.
    return `<details class="fp-g" data-g="${i}"${on || fq ? ' open' : ''}><summary><span class="fp-gh"><span class="fp-gt">${esc(g.title)}</span>${on ? `<span class="fp-on">${on} seçili</span>` : ''}<span class="fp-gn">${g.items.length}</span>${g.help ? `<small class="fp-gd">${esc(g.help)}</small>` : ''}</span></summary>
      ${items.map(it => { const n = count(it.k); return `<label class="fp-i"><input type="checkbox" data-k="${esc(it.k)}"${selected.has(it.k) ? ' checked' : ''}><span class="fp-t"><b>${esc(it.name)}</b>${it.help ? `<small>${esc(it.help)}</small>` : ''}</span><span class="n num">${n === null || n === undefined ? '' : n}</span></label>`; }).join('')}
      ${on ? `<button type="button" class="linkbtn fp-clear" data-clear="${i}">Bu gruptaki seçimleri temizle</button>` : ''}
    </details>`;
  }).join('');
  return any ? html : '<p class="note">Bu aramaya uyan filtre yok.</p>';
}

// Removable tags for the selected filters, in the order they were chosen.
function tags(selected, screens) {
  const name = new Map(screens.map(s => [s[0], s[1]]));
  const ks = [...selected].filter(k => name.has(k));
  if (!ks.length) return '';
  return ks.map(k => `<button type="button" class="ftag" data-untag="${esc(k)}" aria-label="${esc(name.get(k))} filtresini kaldır">${esc(name.get(k))}<span aria-hidden="true">×</span></button>`).join('')
    + (ks.length > 1 ? '<button type="button" class="linkbtn" data-untag="*">Tümünü temizle</button>' : '');
}

const MercekFilters = { GROUP_HELP, HELP, fold, build, panel, tags };
if (typeof window !== 'undefined') window.MercekFilters = MercekFilters;
if (typeof module !== 'undefined') module.exports = MercekFilters;
})();
