"""Desktop interface for CamBridge."""

import sys
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QCloseEvent, QIcon, QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.protocol import validate_pin
from ui.workers import CameraListWorker, ReceiverWorker, SenderWorker
from utils.network import local_ip


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("CamBridge")
        self.setFixedSize(760, 600)
        icon_path = (
            Path(__file__).resolve().parents[1]
            / "assests"
            / "images"
            / "camBridge.ico"
        )
        app_icon = QIcon(str(icon_path))
        if app_icon.isNull():
            raise RuntimeError(f"Uygulama ikonu yüklenemedi: {icon_path}")
        self.setWindowIcon(app_icon)
        application = QApplication.instance()
        if application is not None:
            application.setWindowIcon(app_icon)
        self._camera_worker: CameraListWorker | None = None
        self._sender_worker: SenderWorker | None = None
        self._receiver_worker: ReceiverWorker | None = None

        tabs = QTabWidget()
        tabs.addTab(self._build_sender_tab(), "Gönderici")
        tabs.addTab(self._build_receiver_tab(), "Alıcı")
        self.setCentralWidget(tabs)

        self._preview_timer = QTimer(self)
        self._preview_timer.timeout.connect(self._update_previews)
        self._preview_timer.start(16)
        QTimer.singleShot(0, self._refresh_cameras)

    def _build_sender_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()

        camera_row = QHBoxLayout()
        self.camera_select = QComboBox()
        self.camera_select.addItem("Kameralar aranıyor…", None)
        self.camera_select.currentIndexChanged.connect(self._show_camera_details)
        camera_row.addWidget(self.camera_select, stretch=1)
        self.refresh_cameras_button = QPushButton("Cihazları Yenile")
        self.refresh_cameras_button.clicked.connect(self._refresh_cameras)
        camera_row.addWidget(self.refresh_cameras_button)
        self.show_camera_help_button = QPushButton("Telefon / sanal kamera")
        self.show_camera_help_button.clicked.connect(self._show_camera_help)
        camera_row.addWidget(self.show_camera_help_button)
        form.addRow("Kamera aygıtı:", camera_row)

        self.camera_details = QLabel("Cihaz bilgisi bekleniyor.")
        self.camera_details.setWordWrap(True)
        form.addRow("Aygıt bilgisi:", self.camera_details)

        self.resolution = QComboBox()
        self.resolution.addItem("480p (640 × 480)", (640, 480))
        self.resolution.addItem("720p (1280 × 720)", (1280, 720))
        self.resolution.addItem("1080p (1920 × 1080)", (1920, 1080))
        self.resolution.setCurrentIndex(1)
        form.addRow("Çözünürlük:", self.resolution)

        self.sender_fps = QComboBox()
        self.sender_fps.addItems(["15", "24", "30", "60"])
        self.sender_fps.setCurrentText("30")
        form.addRow("Hedef FPS:", self.sender_fps)

        self.sender_port = QSpinBox()
        self.sender_port.setRange(1, 65535)
        self.sender_port.setValue(5000)
        form.addRow("TCP portu:", self.sender_port)
        layout.addLayout(form)

        address_row = QHBoxLayout()
        address_section = QVBoxLayout()
        address_section.setContentsMargins(0, 0, 0, 0)
        address_section.addWidget(QLabel("Alıcıda kullanılacak IP adresi:"))
        self.local_address = QLineEdit(local_ip())
        self.local_address.setReadOnly(True)
        self.local_address.setFixedHeight(42)
        address_controls = QHBoxLayout()
        address_controls.addWidget(self.local_address)
        self.copy_address_button = QPushButton("IP'yi Kopyala")
        self.copy_address_button.setFixedSize(110, 42)
        self.copy_address_button.clicked.connect(
            lambda: QApplication.clipboard().setText(self.local_address.text())
        )
        address_controls.addWidget(self.copy_address_button)
        address_section.addLayout(address_controls)
        address_row.addLayout(address_section, stretch=1)

        pin_section = QVBoxLayout()
        pin_section.setContentsMargins(0, 0, 0, 0)
        pin_section.addWidget(QLabel("Bağlantı PIN'i:"))
        pin_controls = QHBoxLayout()
        self.sender_pin = QLineEdit("------")
        self.sender_pin.setReadOnly(True)
        self.sender_pin.setMaxLength(6)
        self.sender_pin.setFixedSize(150, 42)
        self.sender_pin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sender_pin.setStyleSheet("font-size: 18px; font-weight: bold;")
        pin_controls.addWidget(self.sender_pin)
        self.copy_pin_button = QPushButton("PIN'i Kopyala")
        self.copy_pin_button.setFixedSize(110, 42)
        self.copy_pin_button.setEnabled(False)
        self.copy_pin_button.clicked.connect(
            lambda: QApplication.clipboard().setText(self.sender_pin.text())
        )
        pin_controls.addWidget(self.copy_pin_button)
        pin_section.addLayout(pin_controls)
        address_row.addSpacing(12)
        address_row.addLayout(pin_section)
        layout.addLayout(address_row)

        self.sender_status = QLabel("Hazır. Yayını başlatmak için butona basın.")
        self.sender_status.setWordWrap(True)
        layout.addWidget(self.sender_status)

        buttons = QHBoxLayout()
        self.start_button = QPushButton("Yayını Başlat")
        self.start_button.setEnabled(False)
        self.start_button.clicked.connect(self._start_sender)
        self.stop_button = QPushButton("Yayını Durdur")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self._stop_sender)
        buttons.addWidget(self.start_button)
        buttons.addWidget(self.stop_button)
        layout.addLayout(buttons)

        self.sender_preview = self._make_preview("Yerel kamera önizlemesi")
        layout.addWidget(self.sender_preview, stretch=1)
        layout.addWidget(
            QLabel(
                "İpucu: Gönderici ve alıcı aynı yerel ağda olmalı. "
                "Güvenlik duvarı sorarsa Özel ağlara izin verin."
            )
        )
        return page

    def _build_receiver_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()

        self.receiver_host = QLineEdit()
        self.receiver_host.setPlaceholderText("Örn. 192.168.1.25")
        form.addRow("Gönderici IP adresi:", self.receiver_host)

        self.receiver_port = QSpinBox()
        self.receiver_port.setRange(1, 65535)
        self.receiver_port.setValue(5000)
        form.addRow("TCP portu:", self.receiver_port)
        self.receiver_pin = QLineEdit()
        self.receiver_pin.setMaxLength(6)
        self.receiver_pin.setEchoMode(QLineEdit.EchoMode.Password)
        self.receiver_pin.setPlaceholderText("6 haneli PIN")
        form.addRow("Gönderici PIN'i:", self.receiver_pin)
        layout.addLayout(form)

        self.receiver_hint = QLabel(
            "Bağlanmak için göndericinin IP adresi ve ekranda görünen PIN gerekir. "
            "Varsayılan port 5000; iki bilgisayarda da aynı olmalı."
        )
        self.receiver_hint.setWordWrap(True)
        layout.addWidget(self.receiver_hint)
        self.receiver_status = QLabel("Bağlı değil.")
        self.receiver_status.setWordWrap(True)
        layout.addWidget(self.receiver_status)
        self.receiver_fps = QLabel("FPS: —")
        layout.addWidget(self.receiver_fps)

        buttons = QHBoxLayout()
        self.connect_button = QPushButton("Bağlan")
        self.connect_button.clicked.connect(self._start_receiver)
        self.disconnect_button = QPushButton("Bağlantıyı Kes")
        self.disconnect_button.setEnabled(False)
        self.disconnect_button.clicked.connect(self._stop_receiver)
        buttons.addWidget(self.connect_button)
        buttons.addWidget(self.disconnect_button)
        layout.addLayout(buttons)

        self.receiver_preview = self._make_preview("Alınan görüntü")
        layout.addWidget(self.receiver_preview, stretch=1)
        return page

    @staticmethod
    def _make_preview(text: str) -> QLabel:
        label = QLabel(text)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setMinimumSize(480, 270)
        label.setStyleSheet("QLabel { background: #202020; color: #eeeeee; }")
        return label

    def _refresh_cameras(self) -> None:
        if self._camera_worker is not None and self._camera_worker.isRunning():
            return
        self.camera_select.clear()
        self.camera_select.addItem("Kameralar aranıyor…", None)
        self.start_button.setEnabled(False)
        self.refresh_cameras_button.setEnabled(False)
        self.camera_details.setText("Kamera aygıtları taranıyor…")

        self._camera_worker = CameraListWorker()
        self._camera_worker.devices_found.connect(self._cameras_found)
        self._camera_worker.failed.connect(self._camera_list_failed)
        self._camera_worker.finished.connect(self._camera_list_finished)
        self._camera_worker.start()

    def _cameras_found(self, devices: list) -> None:
        self.camera_select.clear()
        if not devices:
            self.camera_select.addItem("Kamera bulunamadı", None)
            self.camera_details.setText(
                "Kamera bulunamadı. Aygıtın Windows'ta etkin olduğunu doğrulayıp "
                "Cihazları Yenile'ye basın."
            )
            self.sender_status.setText("Kamera bulunamadı.")
            return

        for device in devices:
            backend_name = cv2.videoio_registry.getBackendName(device.backend)
            details = [f"Bağlantı: {backend_name}"]
            if device.vid is not None or device.pid is not None:
                vid = device.vid if device.vid is not None else "—"
                pid = device.pid if device.pid is not None else "—"
                details.append(f"VID: {vid} / PID: {pid}")
            if device.path:
                details.append(f"Aygıt yolu: {device.path}")
            self.camera_select.addItem(
                f"{device.name} ({backend_name})",
                device,
            )
            self.camera_select.setItemData(
                self.camera_select.count() - 1,
                "\n".join(details),
                Qt.ItemDataRole.ToolTipRole,
            )

        self.start_button.setEnabled(True)
        self.sender_status.setText(f"{len(devices)} kamera aygıtı bulundu.")
        self._show_camera_details(self.camera_select.currentIndex())

    def _camera_list_failed(self, message: str) -> None:
        self.camera_select.clear()
        self.camera_select.addItem("Kamera listesi alınamadı", None)
        self.camera_details.setText(f"Kamera tarama hatası: {message}")
        self.sender_status.setText("Kamera aygıtları taranamadı.")

    def _camera_list_finished(self) -> None:
        self.refresh_cameras_button.setEnabled(True)
        self._camera_worker = None

    def _show_camera_details(self, index: int) -> None:
        device = self.camera_select.itemData(index)
        if device is None:
            return
        details = [
            f"Aygıt: {device.name}",
            f"Bağlantı: {cv2.videoio_registry.getBackendName(device.backend)}",
        ]
        if device.vid is not None or device.pid is not None:
            vid = device.vid if device.vid is not None else "—"
            pid = device.pid if device.pid is not None else "—"
            details.append(f"VID: {vid} / PID: {pid}")
        self.camera_details.setText(" | ".join(details))

    def _show_camera_help(self) -> None:
        QMessageBox.information(
            self,
            "Telefon ve sanal kamera",
            "Sanal kamera: OBS gibi uygulamalarda sanal kamerayı başlatın.\n\n"
            "Telefon: Telefonu USB veya Wi-Fi webcam uygulamasıyla (ör. "
            "Windows Phone Link, DroidCam ya da Iriun) Windows'a bağlayın.\n\n"
            "Windows kamerayı aygıt olarak tanıdıktan sonra Cihazları Yenile'ye "
            "basın ve listeden adını seçin. Yalnızca Windows'un kamera olarak "
            "sunduğu aygıtlar burada görünür.",
        )

    def _start_sender(self) -> None:
        if self._sender_worker is not None and self._sender_worker.isRunning():
            return

        device = self.camera_select.currentData()
        if device is None:
            self.sender_status.setText("Önce kullanılabilir bir kamera aygıtı seçin.")
            return
        self.sender_pin.setText("------")
        width, height = self.resolution.currentData()
        self._sender_worker = SenderWorker(
            camera_index=device.index,
            width=width,
            height=height,
            fps=int(self.sender_fps.currentText()),
            quality=80,
            port=self.sender_port.value(),
            camera_backend=device.backend,
            camera_name=device.name,
        )
        self._sender_worker.pin_changed.connect(self._sender_pin_ready)
        self._sender_worker.resolution_changed.connect(
            self._sender_resolution_changed
        )
        self._sender_worker.status_changed.connect(self.sender_status.setText)
        self._sender_worker.failed.connect(
            lambda message: self.sender_status.setText(f"Hata: {message}")
        )
        self._sender_worker.finished.connect(self._sender_finished)
        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.sender_status.setText("Kamera başlatılıyor…")
        self._sender_worker.start()

    def _sender_pin_ready(self, pin: str) -> None:
        self.sender_pin.setText(pin)
        self.copy_pin_button.setEnabled(True)
        QMessageBox.information(
            self,
            "Yayın başladı",
            f"Bağlantı PIN'iniz: {pin}\n\n"
            "Alıcı bilgisayarda bu PIN'i girin.",
        )

    def _sender_resolution_changed(self, width: int, height: int) -> None:
        for index in range(self.resolution.count()):
            if self.resolution.itemData(index) == (width, height):
                self.resolution.setCurrentIndex(index)
                return

    def _stop_sender(self) -> None:
        if self._sender_worker is not None and self._sender_worker.isRunning():
            self._sender_worker.requestInterruption()
            self.stop_button.setEnabled(False)

    def _sender_finished(self) -> None:
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.sender_pin.setText("------")
        self.copy_pin_button.setEnabled(False)
        self.sender_preview.setPixmap(QPixmap())
        self.sender_preview.setText("Yerel kamera önizlemesi")
        self._sender_worker = None

    def _start_receiver(self) -> None:
        if self._receiver_worker is not None and self._receiver_worker.isRunning():
            return
        host = self.receiver_host.text().strip()
        if not host:
            self.receiver_status.setText("Bağlanmak için göndericinin IP adresini girin.")
            self.receiver_host.setFocus()
            return
        pin = self.receiver_pin.text().strip()
        try:
            validate_pin(pin)
        except ValueError as error:
            self.receiver_status.setText(str(error))
            self.receiver_pin.setFocus()
            return

        self._receiver_worker = ReceiverWorker(
            host,
            self.receiver_port.value(),
            pin,
        )
        self._receiver_worker.status_changed.connect(self.receiver_status.setText)
        self._receiver_worker.failed.connect(
            lambda message: self.receiver_status.setText(f"Bağlantı hatası: {message}")
        )
        self._receiver_worker.fps_changed.connect(
            lambda fps: self.receiver_fps.setText(f"FPS: {fps:.1f}")
        )
        self._receiver_worker.finished.connect(self._receiver_finished)
        self.connect_button.setEnabled(False)
        self.disconnect_button.setEnabled(True)
        self.receiver_status.setText("Bağlanılıyor…")
        self._receiver_worker.start()

    def _stop_receiver(self) -> None:
        if self._receiver_worker is not None and self._receiver_worker.isRunning():
            self._receiver_worker.stop()
            self.disconnect_button.setEnabled(False)

    def _receiver_finished(self) -> None:
        self.connect_button.setEnabled(True)
        self.disconnect_button.setEnabled(False)
        self.receiver_preview.setPixmap(QPixmap())
        self.receiver_preview.setText("Alınan görüntü")
        self.receiver_fps.setText("FPS: —")
        self._receiver_worker = None

    def _update_previews(self) -> None:
        if self._sender_worker is not None:
            self._show_frame(self.sender_preview, self._sender_worker.take_latest_frame())
        if self._receiver_worker is not None:
            self._show_frame(
                self.receiver_preview,
                self._receiver_worker.take_latest_frame(),
            )

    @staticmethod
    def _show_frame(label: QLabel, frame: np.ndarray | None) -> None:
        if frame is None:
            return
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        height, width, channels = rgb.shape
        image = QImage(
            rgb.data,
            width,
            height,
            channels * width,
            QImage.Format.Format_RGB888,
        ).copy()
        pixmap = QPixmap.fromImage(image).scaled(
            label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        label.setPixmap(pixmap)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._camera_worker is not None and self._camera_worker.isRunning():
            self._camera_worker.wait()
        if self._sender_worker is not None and self._sender_worker.isRunning():
            self._sender_worker.requestInterruption()
            self._sender_worker.wait()
        if self._receiver_worker is not None and self._receiver_worker.isRunning():
            self._receiver_worker.stop()
            self._receiver_worker.wait()
        event.accept()


def run_app() -> int:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()
