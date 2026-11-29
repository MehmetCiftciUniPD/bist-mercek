# Telegram bildirimleri

Zamanlanmış iş akışı her çalıştığında (seans içinde yaklaşık saatte bir, kapanıştan
sonra ve gece) izleme listesindeki hisseler için yeni olayları Telegram'a gönderir:
KAP geri alım, yönetici/ortak işlemi, fondan alım, temettü ve sermaye kararları,
finansal rapor, devre kesici, SPK kayıtları, aracı kurum stoplu önerileri ve
sonuçları, İş Yatırım tavsiye değişiklikleri, kurumsal takas ve %5'ten büyük
fiyat hareketleri. Kod: `research/notify.py`.

## Kurulum

1. Telegram'da **@BotFather**'a yazın, `/newbot` deyin, bota bir ad verin.
   Size bir **token** verir. Bu token'ı kimseyle (sohbet dahil) paylaşmayın.
2. Yeni botunuzu açıp **Başlat**'a basın (bot size ancak böyle yazabilir).
3. Telegram'da **@userinfobot**'a yazın; size **Id** numaranızı söyler.
4. GitHub'da depo → **Settings → Secrets and variables → Actions**:
   - **Secrets** sekmesi → *New repository secret*:
     `TELEGRAM_BOT_TOKEN` = 1. adımdaki token,
     `TELEGRAM_CHAT_ID` = 3. adımdaki Id.
   - **Variables** sekmesi → *New repository variable*:
     `TELEGRAM_WATCHLIST` = izlenecek kodlar, virgülle (sitede izleme
     listenizi oluşturup "★ İzleme listesini kopyala" düğmesiyle alabilirsiniz),
     isteğe bağlı `TELEGRAM_MARKET` = `1` (kapanıştan sonra kısa piyasa özeti).
5. Bir sonraki çalışmada "Mercek bildirimleri kuruldu" mesajı gelir. Eski
   olaylar gönderilmez; sonrakiler gelir. İzleme listesini değiştirmek için
   yalnızca `TELEGRAM_WATCHLIST` değişkenini güncelleyin.

Gönderilen olaylar `data/notify-state.json` içinde token'dan türetilen tuzla
karıştırılmış kimliklerle tutulur; açık depoda izleme listesi görünmez.
Ayarlar boşsa adım hiçbir şey yapmaz.
