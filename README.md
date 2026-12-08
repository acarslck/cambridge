# CamBridge

Aynı yerel ağdaki iki Windows bilgisayar arasında kameranın canlı görüntüsünü
TCP üzerinden JPEG kareleri olarak aktarır. Uygulama varsayılan olarak basit
PySide6 masaüstü arayüzünü açar; gönderici/alıcı için IP, port, durum, önizleme
ve başlat/durdur kontrolleri içerir. Kamera ve ağ işleri arka plan thread'lerinde
çalışır.

## Mimari ve dosyalar

- `core/camera.py`: OpenCV kamera yakalama thread'i; yalnızca en yeni kareyi tutar.
- `core/devices.py`: Windows Media Foundation ve DirectShow üzerinden kamera adlarını,
  aygıt bilgilerini ve OpenCV seçim bilgilerini listeler.
- `core/protocol.py`: Her JPEG karesini 4 baytlık ağ-sıralı uzunluk başlığıyla
  okuyup yazan TCP protokolü.
- `core/sender.py`: TCP sunucusu ve istemci başına aktarım thread'i; kareleri
  kuyruklamak yerine en güncel JPEG karesini yayınlar.
- `core/receiver.py`: Komut satırı alıcısı ve OpenCV penceresi.
- `ui/main_window.py`: Gönderici ve alıcı sekmeleri, bağlantı alanları ve önizleme.
- `ui/workers.py`: Arayüzü bloklamadan kamera/ağ aktarımını yürüten işler.
- `utils/network.py`: Yerel IP adresi bilgisi.
- `assests/images/camBridge.png` / `camBridge.ico`: Uygulama ve EXE ikonları.
- `main.py`: Masaüstü arayüzü ve isteğe bağlı komut satırı giriş noktası.

## Kurulum

Her iki Windows bilgisayarda Python 3.11+ kurulu olmalıdır. Depoyu indirdikten
sonra PowerShell'de proje klasörüne geçin ve sanal ortam oluşturup bağımlılıkları
kurun:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

PowerShell betik çalıştırma ilkesi etkin değilse sanal ortamı etkinleştirmeden
`.venv\Scripts\python.exe` ve `.venv\Scripts\pip.exe` komutlarını kullanın.

## Arayüzle iki bilgisayarda kullanma

1. İki bilgisayarı da aynı yerel ağa bağlayın. Gönderici bilgisayarda kameranın
   kullanılabilir olduğundan emin olun. İki bilgisayarda da uygulamayı açın:

   ```powershell
   python main.py
   ```

2. Göndericide **Gönderici** sekmesinden kamera aygıt adını, çözünürlüğü, FPS,
   JPEG kalitesini ve portu seçip **Yayını Başlat**'a basın. Cihazlar Yenile
   ile Windows kamera listesi tekrar taranabilir. Bu bilgisayarın
   alıcıya girilecek yerel IP adresi ekranda gösterilir.
3. Alıcıda **Alıcı** sekmesine geçin, göndericide gösterilen IP adresini ve
   aynı portu girip **Bağlan**'a basın. **Bağlantıyı Kes** veya **Yayını
   Durdur** ile aktarımı kapatabilirsiniz. Pencereleri başlık çubuğundaki **X**
   ile de kapatabilirsiniz.

Varsayılan seçim ilk bulunan kamera aygıtıdır; görüntü ayarları `1280x720`,
`30 FPS`, port `5000` ve JPEG kalitesi `80`'dir. Kamera açılmazsa veya bağlantı
kurulamazsa arayüz durum alanında hata gösterilir.

OBS gibi sanal kameralar ile telefonlar, ilgili uygulama/sürücü Windows'a
kamera aygıtı olarak tanıtıldıktan sonra listede cihaz adlarıyla görünür.
Arayüzdeki **Telefon / sanal kamera** düğmesi bu bağlantı adımlarını açıklar.

## İsteğe bağlı komut satırı kullanımı

Arayüz yerine eski komut satırı kipleri de kullanılabilir:

```powershell
python main.py send --camera 1 --width 640 --height 480 --fps 15 --quality 70
python main.py receive 192.168.1.25
```

Komut satırı önizleme/alıcı pencereleri **X**, `q` veya `Esc` ile kapatılabilir.

## Ağ ve güvenlik duvarı

Windows Güvenlik Duvarı ilk bağlantıda izin sorarsa Python için yalnızca
**Özel ağlar** erişimine izin verin. Soru görünmezse Windows Güvenlik Duvarı
ayarlarında Python'a veya kullandığınız TCP portuna (varsayılan `5000`) Özel
profil için gelen bağlantı izni verin. Bilgisayarların birbirini görebildiğini
ve aynı yerel ağda olduğunu doğrulayın.

Bu MVP'de keşif veya PIN doğrulaması yoktur. Göndericiye erişebilen ağdaki
istemciler görüntüyü alabilir; yalnızca güvendiğiniz yerel ağda çalıştırın.

## GitHub Releases

Kullanıcılar Releases bölümündeki `CamBridge.exe` dosyasını indirip çalıştırabilir;
Python kurulumu gerekmez. Her GitHub Release ayrıca kaynak kodu `.zip` ve `.tar.gz`
arşivleri sunar. Windows'taki yerel geliştirme ortamında EXE üretmek için:

```powershell
python -m pip install -r requirements-build.txt
pyinstaller --noconfirm --clean --onefile --windowed --name CamBridge --icon assests/images/camBridge.ico --add-data "assests;assests" --collect-all cv2_enumerate_cameras main.py
```

Yeni bir sürüm yayımlamak için `v1.0.0` biçiminde bir git etiketi gönderin:

```powershell
git tag v1.0.0
git push origin v1.0.0
```

GitHub Actions etiketi derleyip `CamBridge.exe` dosyasını Release'e ekler.
Kaynak kodu arşivlerini GitHub otomatik sağlar. Proje MIT lisanslıdır; lisans
metni [LICENSE](./LICENSE) dosyasındadır. Release ayrıca bağımlılık lisansları
için [THIRD_PARTY_NOTICES.md](./THIRD_PARTY_NOTICES.md) dosyasını ekler.

Kaynak kodu göndermeyi ve isteğe bağlı Release etiketini etkileşimli olarak
yönetmek için PowerShell'de `.\publish.ps1` çalıştırın. Script, göndermeden önce
onay ister; etiket sorusunu boş bırakırsanız yalnızca `main` dalını gönderir.

## Kapsam

Bu sürümde otomatik UDP keşfi, PIN doğrulaması, otomatik yeniden bağlanma,
ekran görüntüsü ve MP4 kaydı henüz yoktur. Göndericiye erişebilen ağdaki
istemciler görüntüyü alabileceğinden yalnızca güvendiğiniz yerel ağda çalıştırın.
