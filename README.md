# El-Hareketi-Kontrollu-Led-Paneli
Marmara Üniversitesi Bilgisayar Mühendisliği BLM3007 Mikrodenetleyici dersinin projesi.

Kamera ile algılanan açık parmaklar, ESP32'ye bağlı 5 LED'i Wi-Fi üzerinden yakar. Alınan veriler, örüntü takip oyununda kullanılır.

## Çalışma Mantığı

1. Tarayıcı, MediaPipe ile hangi parmakların açık olduğunu algılar.
2. `ComputerVision.py`, bu bilgiyi HTTP istekleriyle ESP32'ye iletir.
3. ESP32 ilgili LED'leri yakar veya söndürür.

## Gereksinimler

- ESP32 geliştirme kartı, 5 LED ve dirençleri
- Arduino IDE (ESP32 kart paketi kurulu)
- Python 3.9 veya üzeri (ek paket gerekmez)
- Güncel Chrome veya Edge
- Kamera

## LED Bağlantıları

| Parmak    | GPIO |
|-----------|------|
| Başparmak |  27  |
| İşaret    |  26  |
| Orta      |  25  |
| Yüzük     |  33  |
| Serçe     |  32  |

## Proje Yapısı

```
├── Arduino_WebServer.ino    ESP32 web sunucusu
├── ComputerVision.py        Yerel sunucu ve ESP32 iletişimi
├── hand_landmarker.task     El algılama modeli
├── assets/                  MediaPipe dosyaları
└── web/
    ├── index.html           Arayüz
    ├── style.css            Görünüm
    ├── app.js               Kamera ve parmak algılama
    └── game.js              Örüntü takip oyunu
```

Sunucu yalnızca `ComputerVision.py` içindeki `PAGES` sözlüğünde yazan web dosyalarını sunar. Yeni bir dosya eklendiği taktirde buraya da yazılması lazım.

## Kurulum ve Çalıştırma

1. `Arduino_WebServer.ino` içindeki `ssid` ve `password` değerlerini kendi ağınıza göre değiştirin.
2. Kodu ESP32'ye yükleyin (Arduino IDE içinde yüklemeyi yapabilirsiniz).
3. Seri monitörü **115200 baud** ile açın, karttaki EN tuşuna basın ve yazan IP adresini not edin.
   Alternatif olarak Ayarlar -> Ağ ve İnternet -> Mobil Etkin Nokta bölümünden de bağlı cihazların IP'lerini görebilirsiniz (Aracı cihaz olmadan direkt bilgisayar üzerinden bağlı ise).
4. Bilgisayarı ESP32 ile aynı ağa bağlayın.
5. Proje klasöründe `py ComputerVision.py` komutunu çalıştırın.
6. Açılan sayfada IP adresini girip **Kamerayı aç** düğmesine basın.

IP alanı boş bırakılırsa sistem ESP32 olmadan yalnızca ekrandaki ışıklarla denenebilir.

## Örüntü Takip Oyunu

1. Kamera açıldıktan sonra **Oyunu başlat** düğmesine basın.
2. Ekranda "izle" yazarken LED'lerin yanma sırasını takip edin.
3. Her adımdan önce yumruk yapın, ardından ilgili parmakları açıp yaklaşık yarım saniye sabit tutun.
4. Yanlış işarette veya süre dolduğunda oyun biter.

Varsayılan olarak 4 aşama vardır. Aşamalar ilerledikçe örüntü uzar, LED'ler hızlanır ve aynı anda yanan LED sayısı 1'den 2'ye çıkar. Bu ayarlar `web/game.js` içindeki `LEVELS` listesinden değiştirilebilir.

## Karşılaşılan Sorunlar

### 1) Web sunucusu kütüphanesi

ESPAsyncWebServer kütüphanesi güncelliğini kaybettiği için yerine `WebServer` kütüphanesi kullanılmıştır.

### 2) ESP32 ile bağlantı kaybı

Normalde bilgisayar ve ESP32, mobil bir cihazın ağına bağlanır. Son denemede bu şekilde ESP32'ye erişilememiş, mobil cihaz aradan çıkarılarak bilgisayarın mobil etkin noktası kullanılmıştır.

- Windows'ta mobil etkin noktayı açın ve bandı **2.4 GHz** seçin (ESP32 5 GHz ağlara bağlanamaz).
- `Arduino_WebServer.ino` içinde `ssid` ve `password` değerlerine etkin noktanın ağ adını ve parolasını yazıp kodu yeniden yükleyin.
- Bağlantıyı denemek için tarayıcıda `http://ESP32_IP/led/thumb/on` adresini açın (`ESP32_IP` yerine seri monitördeki adresi yazın). Bağlantı varsa baş parmak için olan led yanacaktır. Alternatif olarak cmd'den ilgili IP adresine ping atmayı da deneyebilirsiniz.

### 3) Model ve MediaPipe dosyalarının açılamaması

Bilgisayar ağına geçildikten sonra ortaya çıkmıştır. Çözmek için:

1. `ComputerVision.py` dosyasının bulunduğu klasöre gidin.
2. Adres çubuğuna `cmd` yazıp Enter'a basın.
3. Aşağıdaki komutları çalıştırın:

```bat
mkdir assets\wasm
curl.exe -L -o assets\vision_bundle.mjs https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.4.0/vision_bundle.mjs
curl.exe -L -o assets\wasm\vision_wasm_internal.js https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.4.0/wasm/vision_wasm_internal.js
curl.exe -L -o assets\wasm\vision_wasm_internal.wasm https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.4.0/wasm/vision_wasm_internal.wasm
```

4. `py ComputerVision.py` ile programı tekrar çalıştırın.

## Notlar

"RTX 5070 doğrulanamadı" uyarısı, bilgisayarda bu ekran kartı yoksa veya tarayıcı onu kullanmıyorsa görünür. Programın çalışmasına engel değildir.