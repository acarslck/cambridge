# CamBridge

CamBridge, kameranızın görüntüsünü aynı yerel ağdaki başka bir Windows
bilgisayarda izlemenizi sağlar. İnternet bağlantısı gerekmez.

## Başlatma

GitHub Releases sayfasında yayımlandığında her iki bilgisayara da `CamBridge.exe`
dosyasını indirin ve çalıştırın. Python kurmanız gerekmez.

Windows Güvenlik Duvarı izin isterse CamBridge'e yalnızca **Özel ağlarda**
erişim verin. Genel ağlarda izin vermeyin.

## Görüntüyü gönderme

1. Kamera bağlı bilgisayarda **Gönderici** sekmesini açın.
2. Listeden kameranızı seçin. Listeyi tazelemek için **Cihazları Yenile**'ye basın.
3. İsterseniz çözünürlük, FPS ve port ayarlarını değiştirin.
4. **Yayını Başlat**'a basın. Ekranda yeni bir bağlantı PIN'i görünür.
   **IP'yi Kopyala** düğmesiyle bu bilgisayarın adresini kopyalayın.
   60 FPS seçildiğinde kamera seçili çözünürlükte bunu sağlayamazsa CamBridge
   veya bilgisayar görüntüyü yeterince hızlı işleyemezse CamBridge otomatik
   olarak 480p'ye geçer.

## Görüntüyü izleme

1. Diğer bilgisayarda **Alıcı** sekmesini açın.
2. Göndericiden aldığınız IP adresini ve göndericide görünen 6 haneli PIN'i
   girin. Port iki bilgisayarda da aynı olmalı; varsayılan değer `5000`'dir.
3. **Bağlan**'a basın. Bağlantı durumu ve görüntü pencerede gösterilir.
4. İzlemeyi bitirince **Bağlantıyı Kes**'e basın. Gönderici bilgisayarda
   **Yayını Durdur** ile yayını kapatın.

İki bilgisayar aynı Wi-Fi veya kablolu yerel ağa bağlı olmalıdır. Göndericinin
IP adresini alıcıya elle girmeniz gerekir. PIN koruması için iki bilgisayarda da
CamBridge'in güncel sürümü yüklü olmalıdır.

## Sanal kamera ve telefon kullanımı

OBS gibi bir sanal kamerayı veya telefonu kullanmak için önce ilgili uygulama
ya da telefon özelliğiyle aygıtı Windows'a kamera olarak bağlayın. Sonra CamBridge
üzerinde **Cihazları Yenile**'ye basıp listeden aygıt adını seçin. Yardım için
**Telefon / sanal kamera** düğmesine basın. Windows'un kamera olarak tanımadığı
aygıtlar listede görünmez.

## Sorun giderme

- **Kamera listede yok:** Windows kamera izinlerini kontrol edin, kamerayı
  kullanan diğer uygulamaları kapatın ve **Cihazları Yenile**'ye basın.
- **Alıcı bağlanamıyor:** İki bilgisayarın aynı yerel ağda olduğunu, IP adresinin
  doğru olduğunu ve portların eşleştiğini kontrol edin. Güvenlik duvarında
  CamBridge'e Özel ağlar için izin verin.
- **Görüntü gelmiyor:** Göndericide durumun yayın başladığını gösterdiğini
  doğrulayın; gerekirse yayını durdurup yeniden başlatın.

## Gizlilik

PIN, her yayın başlatıldığında yenilenir ve yalnızca PIN'i bilen cihazların
bağlanmasına izin verir. Görüntü aktarımı şifrelenmez; CamBridge'i yalnızca
güvendiğiniz yerel ağlarda kullanın.

Gizlilik politikası: https://cambridge.kontrolde.com/privacy
