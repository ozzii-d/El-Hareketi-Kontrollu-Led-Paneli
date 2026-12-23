# El-Hareketi-Kontrollu-Led-Paneli
Marmara Üniversitesi Bilgisayar Mühendisliği BLM3007 Mikrodenetleyici dersinin projesi.

## Karşılaşılan Sorunlar

1) Web server kurulumunda ESPAsyncWebServer kütüphanesi güncelliğini
kaybettiği için değiştirilmiştir.

2) ESP32 ile bağlantı kaybı yaşanmıştır.
    Normalde bağlantı, mobil bir cihazın ağına hem bilgisayarın hem de ESP32'nin bağlanması ile oluşturulur.
    Yapılan son denemede ESP32'ye erişilememiştir. Bu nedenden ötürü, mobil cihaz aradan çıkarılmış ve bilgisayarın ortak erişimi kullanılmıştır.

    Aşağıdaki değişiklikleri Arduino IDE'de Arduino_WebServer dosyası için uygulayın:
    ssid: Bilgisayarın mobil etkin nokta ayarlarındaki ağ adı
    password: Bilgisayarın mobil etkin nokta ayarlarındaki ağ parolası    

3) Model ve Mediapipe dosyalarının açılamaması sorunu ortaya çıkmıştır.
    Bilgisayar ağına geçildikten sonra gerçekleşmiştir. 
    
    Sorunu çözmek için:
        
        1 - Klasörlerden projenin bulunduğu dosya dizinine gelin (ComputerVision.py bulunmalı)
        
        2 - Adres çubuğuna cmd yazarak cmd'yi bu dosya dizininde açın
        
        3 - Aşağıdaki kodu cmd'ye yapıştırın.
                mkdir assets\wasm
                curl.exe -L -o assets\vision_bundle.mjs https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.4.0/vision_bundle.mjs
                curl.exe -L -o assets\wasm\vision_wasm_internal.js https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.4.0/wasm/vision_wasm_internal.js
                curl.exe -L -o assets\wasm\vision_wasm_internal.wasm https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.4.0/wasm/vision_wasm_internal.wasm
                py ComputerVision.py
        
        4 - ComputerVision.py'ı tekrar çalıştırın. Sorun çözülmüş olmalı
