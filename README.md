# Mercek | BIST Araştırma

Borsa İstanbul'daki 607 şirketi, halka açık verilerle tek ekranda inceleyen ücretsiz araştırma sitesi.
Üyelik, reklam ve sunucu yok; izleme listesi, uyarılar ve portföy yalnızca kendi tarayıcınızda durur.

**Site:** https://mehmetciftciunipd.github.io/bist-mercek/
&nbsp;·&nbsp; **Kardeş proje:** [ABD Mercek](https://github.com/MehmetCiftciUniPD/abd-mercek) (S&P 500 ve Nasdaq)

## Neler var?

| Bölüm | İçerik |
|---|---|
| Hisseler | 607 şirket; süzgeçler, seçilebilir sütunlar, sektör ısı haritası, yan yana karşılaştırma |
| Şirket dosyası | Teknik grafik ve çizim araçları, mali tablolar (yayımlandığı gibi ya da son dönemin parasıyla), skor kartı, düzenlenebilir değerleme, KAP olayları |
| Akış | Geri alımlar, yönetici ve ortak işlemleri, SPK bültenleri, devre kesiciler, kurum önerileri |
| Araştırma | Literatür taramaları, indikatör laboratuvarı, olay çalışması, faktörler, strateji kurucu, portföy laboratuvarı |
| [Kripto](https://mehmetciftciunipd.github.io/bist-mercek/kripto.html) | Coin listesi, canlı fiyat ve grafik, yeni coinler, kurucular |
| [Eğitim](https://mehmetciftciunipd.github.io/bist-mercek/egitim.html) | Göstergeler, mali tablolar ve risk üzerine Türkçe dersler |

## Veriye nasıl yaklaşıyoruz?

- **Eksik değer boş kalır.** Tahmin edilmez, sıfır yazılmaz; eksik girdiden oran ya da skor çıkmaz.
- **KAP önceliklidir.** Mali tablolar KAP bildirimleriyle karşılaştırılır; her şirkette 8 veri kontrolünden kaçının geçtiği ve geçmeyenler yazılır.
- **Enflasyon hesaba katılır.** Yıllar karşılaştırılmadan önce TÜFE ile aynı paraya getirilir (TMS 29).
- **Geçmiş testleri geleceği görmez.** Bir bilanço, KAP'ta yayımlandığı günün ertesinden itibaren kullanılır;
  işlem maliyeti, tavan ve taban günleri sayılır. Çok sayıda denemenin yarattığı şans payı düzeltilir.
- **Sınırlar sayfada yazar.** Borsadan çıkmış şirketlerin eksikliği (hayatta kalanlar yanlılığı) gibi.

Yöntemlerin ayrıntısı: [docs/METHODOLOGY.md](docs/METHODOLOGY.md).
Kaynakların tam listesi: [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md) (KAP, İş Yatırım, Yahoo Finance, TCMB EVDS, FRED, SPK ve ötekiler).

Fiyatlar gecikmelidir. Buradaki hiçbir şey yatırım tavsiyesi değildir.

## Nasıl çalışıyor?

Python betikleri (`research/`) kaynaklardan veri toplar ve `data/` altına JSON yazar. `research/site.py` bunlardan
statik siteyi kurar. GitHub Actions bunu zamanlanmış olarak yapar, testlerden geçerse yayımlar.

Kendi bilgisayarınızda (Python 3.12):

```bash
python3 research/site.py
```

```bash
python3 -m http.server 8000 --directory site/dist
```

Sonra tarayıcıda `http://localhost:8000` adresini açın. Testler:

```bash
python3 -m pytest -q tests
```

Mimari: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Depoda ayrıca eski, özel bir Next.js uygulaması durur; açık
siteyle ilgisi yoktur ([kurulum notları](docs/PRIVATE_APP_STARTER.md)).

## Katkı

Yanlış bir rakam ya da çalışmayan bir yer görürseniz
[bir kayıt açın](https://github.com/MehmetCiftciUniPD/bist-mercek/issues); şirketin kodunu ve dönemi yazmanız yeter.
Projeyi beğendiyseniz yıldız verebilirsiniz.

Üçüncü taraf bileşenler: Lightweight Charts ve KLineChart (Apache 2.0) ile `research/vendor/quantdinger/` (bkz. içindeki NOTICE).
