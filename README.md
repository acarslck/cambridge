# CamBridge 🌉📷
**Yerel Ağ Üzerinden Kamera Görüntüsü Aktarımı**<br />
*Windows bilgisayarınızdaki web kamerasını aynı yerel ağdaki başka bir Windows bilgisayarda izleyin.*

<p align="center">
  <img src="assests/images/camBridge.png" alt="CamBridge logosu" width="130" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Platform-Windows%2010%20%7C%2011-0078d4?style=for-the-badge&logo=windows" alt="Windows 10 ve 11" />
  <img src="https://img.shields.io/badge/Arayüz-PySide6-41cd52?style=for-the-badge&logo=qt" alt="PySide6 arayüzü" />
  <img src="https://img.shields.io/badge/Görüntü-OpenCV-5c3ee8?style=for-the-badge&logo=opencv" alt="OpenCV görüntü işleme" />
  <img src="https://img.shields.io/badge/Aktarım-TCP%20%7C%20JPEG-2ea44f?style=for-the-badge" alt="TCP ve JPEG aktarımı" />
  <img src="https://img.shields.io/badge/Ağ-Yerel%20ağ-orange?style=for-the-badge" alt="Yerel ağ bağlantısı" />
</p>

---

## 📌 Genel Bakış

**CamBridge**, bilgisayarınıza bağlı web kamerasının görüntüsünü aynı yerel ağdaki başka bir Windows bilgisayara aktarır. Görüntüyü gönderen bilgisayarda **Gönderici**, izleyen bilgisayarda **Alıcı** sekmesini kullanın; alıcıya göndericinin IP adresini ve o yayın için oluşturulan 6 haneli PIN'i girin.

Aktarım TCP üzerinden JPEG kareleriyle yapılır. Kamera görüntüsü internet üzerinden bir servise gönderilmez; bağlantı için iki bilgisayarın erişilebilir bir yerel ağda olması gerekir.

---

## ✨ Öne Çıkan Özellikler

- 📷 **Kamera seçimi ve önizleme:** Windows'un tanıdığı kameraları listeler; canlı yerel önizleme ve aygıt bilgilerini gösterir.
- 🎥 **Esnek görüntü ayarları:** `480p`, `720p` veya `1080p` çözünürlük ile `15`, `24`, `30` ya da `60 FPS` hedefi seçin.
- ⚡ **Güncel kare aktarımı:** Eski kareleri kuyrukta biriktirmek yerine en yeni kareyi tutarak gecikme birikmesini sınırlar.
- 🔄 **60 FPS için otomatik uyarlama:** Kamera veya bilgisayar seçilen çözünürlükte 60 FPS sağlayamazsa CamBridge 480p'yi dener. 480p'de de yeterli hız sağlanamazsa hata bildirir.
- 🔐 **Yayın başına PIN:** Her yayın başlatıldığında yeni bir 6 haneli PIN oluşturulur. PIN doğrulaması olmayan bağlantılara görüntü gönderilmez.
- 📊 **Alıcı durumu ve FPS bilgisi:** Bağlantı durumunu ve alınan görüntünün yaklaşık FPS değerini arayüzde takip edin.
- 📱 **Telefon ve sanal kamera desteği:** Windows'un kamera aygıtı olarak tanıdığı telefon kameralarını ve OBS gibi uygulamaların sanal kameralarını kullanın.

---

## 🚀 Hızlı Başlangıç

Görüntüyü gönderecek ve alacak iki bilgisayarda da CamBridge'in güncel sürümünü açın.

### Görüntüyü gönderme

1. Kameranın bağlı olduğu bilgisayarda **Gönderici** sekmesini açın.
2. Kameranızı seçin. Kamera listede görünmüyorsa **Cihazları Yenile**'ye basın.
3. Çözünürlük, hedef FPS ve TCP portunu ayarlayın. Varsayılan port `5000`'dir.
4. **Yayını Başlat**'a basın. Ekrandaki IP adresini ve yeni PIN'i alıcı bilgisayara iletin. İsterseniz **IP'yi Kopyala** ve **PIN'i Kopyala** düğmelerini kullanın.

### Görüntüyü izleme

1. Diğer bilgisayarda **Alıcı** sekmesini açın.
2. Göndericide gösterilen IP adresini, aynı portu ve 6 haneli PIN'i girin.
3. **Bağlan**'a basın. Görüntü ve bağlantı FPS'i pencerede gösterilir.
4. İşiniz bittiğinde alıcıda **Bağlantıyı Kes**, göndericide **Yayını Durdur** düğmesine basın.

İlk bağlantıda Windows Güvenlik Duvarı izin isterse CamBridge'e yalnızca **Özel ağlarda** erişim verin. Genel ağlarda erişime izin vermeyin.

### Discord'da kamera olarak kullanma (isteğe bağlı)

CamBridge açılışında Discord için OBS kurulum sihirbazı gösterilir. CamBridge görüntüsünü Discord'da kamera kaynağı olarak yayınlamak için **OBS Studio'yu alıcı bilgisayara** kurun ve şu adımları izleyin:

1. CamBridge'de **Alıcı** sekmesine geçip **OBS Önizlemesini Aç** düğmesine tıklayın. Bağlantı kurulduğunda pencere otomatik açılsa da bu düğme onu öne getirir.
2. OBS **Kaynaklar** bölümünde **+ > Pencere Yakalama** ekleyin. Pencere olarak **CamBridge - Kamera Önizlemesi**'ni seçin; ana CamBridge arayüzünü seçmeyin.
3. Kaynağın **Özellikler** bölümünde **Pencere Eşleştirme Önceliği (Window Match Priority)** ayarını mutlaka **Pencere başlığı eşleşmeli (Window title must match)** olarak seçin. Bu ayar, OBS'nin aynı uygulamadaki ana CamBridge penceresi yerine kamera önizlemesini yakalamasını sağlar.
4. OBS'de **Sanal Kamerayı Başlat**'a basın. Discord kamera ayarlarında **OBS Virtual Camera**'yı seçin.

Önizleme penceresini kapatırsanız Alıcı sekmesindeki **OBS Önizlemesini Aç** düğmesiyle yeniden açın. Yalnızca ekran paylaşımı yapacaksanız OBS gerekmez. Gönderici bilgisayara OBS kurulması gerekmez.

---

## 🎛️ Ayarlar

| Ayar | Seçenekler / Varsayılan | Açıklama |
| :--- | :--- | :--- |
| **Kamera aygıtı** | Windows'un tanıdığı aygıtlar | Kullanılacak fiziksel kamera, telefon kamerası veya sanal kamera. |
| **Çözünürlük** | `720p` varsayılan; `480p`, `1080p` | Kameradan alınan ve JPEG olarak aktarılan kare boyutu. |
| **Hedef FPS** | `30` varsayılan; `15`, `24`, `60` | Kameradan istenen kare hızı. 60 FPS için gerekirse çözünürlük 480p'ye düşürülür. |
| **TCP portu** | `5000` | Gönderici ve alıcıda aynı olmalıdır. Portu değiştirirseniz güvenlik duvarı kuralını da kontrol edin. |

### Telefon veya sanal kamera kullanımı

Telefonu USB ya da Wi-Fi webcam uygulamasıyla (ör. Windows Phone Link, DroidCam veya Iriun), sanal kamerayı ise ilgili uygulamasından başlatıp Windows'a kamera aygıtı olarak tanıtın. Ardından CamBridge'de **Cihazları Yenile**'ye basıp listeden seçin. Yalnızca Windows'un kamera olarak sunduğu aygıtlar görünür.

---

## 🛠️ Sorun Giderme

- **Kamera listede yok:** Windows kamera izinlerini kontrol edin, kamerayı kullanan diğer uygulamaları kapatın ve **Cihazları Yenile**'ye basın.
- **Alıcı bağlanamıyor:** Bilgisayarların aynı yerel ağda ve IP adresinin doğru olduğunu kontrol edin. Port iki tarafta aynı olmalı; güvenlik duvarında CamBridge'e Özel ağ erişimi verin.
- **PIN kabul edilmiyor:** Göndericideki mevcut yayının PIN'ini kullanın. Yayını yeniden başlatmak PIN'i değiştirir.
- **Görüntü gelmiyor veya yavaş:** Gönderici durumunun yayının açık olduğunu doğrulayın; çözünürlüğü düşürüp yeniden deneyin. 60 FPS seçiliyse, kameranın 480p'de de yeterli FPS sağlayıp sağlayamadığını kontrol edin.
- **Telefon veya sanal kamera görünmüyor:** Önce ilgili uygulamada kamerayı başlatın ve Windows'un aygıtı kamera olarak gördüğünü doğrulayın.

---

## 🔒 Gizlilik ve Ağ Güvenliği

Görüntü aktarımı doğrudan iki bilgisayar arasında yerel ağ üzerinden yapılır; CamBridge görüntüyü şifrelemez. PIN, yayın sırasında istemcinin kimliğini doğrulamak için kullanılır ancak aktarımı şifreli hale getirmez. Bu nedenle CamBridge'i yalnızca güvendiğiniz ağlarda kullanın ve Windows Güvenlik Duvarı'nda **Genel ağlara** erişim vermeyin.

Gizlilik politikası: [cambridge.kontrolde.com/privacy](https://cambridge.kontrolde.com/privacy)

## 📜 Lisans ve Katkı

CamBridge, [MIT Lisansı](LICENSE) kapsamında yayımlanır. Üçüncü taraf bileşenlerin lisansları için [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) dosyasına bakın. Hata bildirimleri ve katkılar için [GitHub deposunu](https://github.com/acarslck/cambridge) ziyaret edebilirsiniz.
