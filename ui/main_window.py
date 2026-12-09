"""Desktop interface for CamBridge."""

import sys
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import QSize, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QCloseEvent,
    QDesktopServices,
    QIcon,
    QImage,
    QPixmap,
)
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
    QWizard,
    QWizardPage,
)

from core.protocol import validate_pin
from ui.workers import (
    CameraFpsWorker,
    CameraListWorker,
    ReceiverWorker,
    SenderWorker,
)
from utils.network import local_ip


class OBSSetupWizard(QWizard):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._warning_active = False
        self._on_warning_changed = None
        self._completion_warning = QLabel(
            "Uygulamayı kapatmadan önce sihirbazı tamamlayıp Tamam'a basın.",
            self,
        )
        self._completion_warning.setWordWrap(True)
        self._completion_warning.setMaximumWidth(500)
        self._completion_warning.setStyleSheet(
            "QLabel {"
            " padding: 8px 10px;"
            " border: 1px solid #d99b26;"
            " border-radius: 7px;"
            " background: #2e2618;"
            " color: #f6d58e;"
            " font-weight: 600;"
            "}"
        )
        self._completion_warning.hide()

    def attach_warning_to_current_page(self) -> None:
        if not self._warning_active:
            return
        page = self.currentPage()
        if page is None:
            return
        page_layout = page.layout()
        if isinstance(page_layout, QVBoxLayout):
            if page_layout.indexOf(self._completion_warning) < 0:
                page_layout.insertWidget(0, self._completion_warning)
            self._completion_warning.show()

    def _bring_to_front(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()
        QApplication.alert(self)

    def emphasize_completion(self) -> None:
        was_active = self._warning_active
        self._warning_active = True
        self.attach_warning_to_current_page()
        if not was_active and self._on_warning_changed is not None:
            self._on_warning_changed()
        self._bring_to_front()
        QTimer.singleShot(0, self._bring_to_front)

    def reject(self) -> None:
        # The setup wizard can be dismissed only from its Finish button.
        self.emphasize_completion()

    def closeEvent(self, event: QCloseEvent) -> None:
        event.ignore()
        self.emphasize_completion()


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
        self.setStyleSheet(self._minimal_stylesheet())
        self._camera_worker: CameraListWorker | None = None
        self._sender_worker: SenderWorker | None = None
        self._receiver_worker: ReceiverWorker | None = None
        self._camera_fps_probe_worker: CameraFpsWorker | None = None
        self._pending_camera_fps_probe: tuple[int, int, int, int, str] | None = None
        self._camera_fps_ready = False
        self._closing = False
        self.receiver_obs_preview: QLabel | None = None
        self._obs_setup_wizard: QWizard | None = None

        tabs = QTabWidget()
        tabs.addTab(self._build_sender_tab(), "Gönderici")
        tabs.addTab(self._build_receiver_tab(), "Alıcı")
        self.setCentralWidget(tabs)

        self._preview_timer = QTimer(self)
        self._preview_timer.timeout.connect(self._update_previews)
        self._preview_timer.start(16)
        QTimer.singleShot(0, self._refresh_cameras)

    @staticmethod
    def _minimal_stylesheet() -> str:
        image_dir = Path(__file__).resolve().parents[1] / "assests" / "images"
        down_arrow = (image_dir / "chevron-down.png").as_posix()
        up_arrow = (image_dir / "chevron-up.png").as_posix()
        return """
            QMainWindow, QWidget {
                background: #171a20;
                color: #e7eaf0;
                font-size: 13px;
            }
            QTabWidget::pane {
                border: 0;
            }
            QTabBar::tab {
                padding: 8px 18px;
                margin: 4px 2px 0 2px;
                border: 0;
                border-radius: 6px;
                color: #adb4c0;
            }
            QTabBar::tab:selected {
                background: #242933;
                color: #ffffff;
            }
            QLineEdit, QComboBox, QSpinBox {
                min-height: 38px;
                padding: 0 9px;
                border: 1px solid #343a46;
                border-radius: 7px;
                background: #20242c;
                selection-background-color: #4d78a8;
            }
            QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
                border-color: #6f9ac7;
            }
            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 26px;
                border-left: 1px solid #343a46;
                background: #242933;
                border-top-right-radius: 6px;
                border-bottom-right-radius: 6px;
            }
            QComboBox::drop-down:hover,
            QSpinBox::up-button:hover,
            QSpinBox::down-button:hover {
                background: #303642;
            }
            QComboBox::down-arrow {
                image: url("%s");
                width: 12px;
                height: 12px;
            }
            QSpinBox::up-button, QSpinBox::down-button {
                subcontrol-origin: border;
                right: 1px;
                width: 22px;
                height: 17px;
                border-left: 1px solid #343a46;
                background: #242933;
            }
            QSpinBox::up-button {
                subcontrol-position: top right;
                border-bottom: 1px solid #343a46;
                border-top-right-radius: 6px;
            }
            QSpinBox::down-button {
                subcontrol-position: bottom right;
                border-bottom-right-radius: 6px;
            }
            QSpinBox::up-arrow {
                image: url("%s");
                width: 10px;
                height: 10px;
            }
            QSpinBox::down-arrow {
                image: url("%s");
                width: 10px;
                height: 10px;
            }
            QPushButton {
                min-height: 38px;
                padding: 0 12px;
                border: 1px solid #343a46;
                border-radius: 7px;
                background: #242933;
            }
            QPushButton:hover {
                background: #303642;
            }
            QPushButton:disabled {
                color: #777e89;
                background: #1d2027;
            }
            QPushButton#helpButton {
                min-height: 42px;
                padding: 0;
                font-weight: 700;
                color: #adb4c0;
            }
            QLabel#senderStatus, QLabel#receiverStatus {
                min-height: 42px;
                padding: 8px 10px;
                border: 1px solid #343a46;
                border-radius: 7px;
                background: #20242c;
            }
            QLabel {
                color: #cbd1dc;
            }
        """ % (down_arrow, up_arrow, down_arrow)

    def _build_sender_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(8)
        form = QGridLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(8)
        form.setColumnStretch(1, 1)
        label_align = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter

        camera_row = QHBoxLayout()
        camera_row.setContentsMargins(0, 0, 0, 0)
        self.camera_select = QComboBox()
        self.camera_select.addItem("Kameralar aranıyor…", None)
        self.camera_select.currentIndexChanged.connect(self._show_camera_details)
        camera_row.addWidget(self.camera_select, stretch=1)
        self.refresh_cameras_button = QPushButton("Cihazları Yenile")
        self.refresh_cameras_button.clicked.connect(self._refresh_cameras)
        camera_row.addWidget(self.refresh_cameras_button)
        self.show_camera_help_button = QPushButton("?")
        self.show_camera_help_button.setObjectName("helpButton")
        self.show_camera_help_button.setToolTip("Telefon veya sanal kamera kullanımı")
        self.show_camera_help_button.setFixedSize(42, 42)
        self.show_camera_help_button.clicked.connect(self._show_camera_help)
        camera_row.addWidget(self.show_camera_help_button)
        form.addWidget(QLabel("Kamera aygıtı:"), 0, 0, label_align)
        form.addLayout(camera_row, 0, 1)

        self.camera_details = QLabel("Cihaz bilgisi bekleniyor.")
        self.camera_details.setWordWrap(True)
        form.addWidget(QLabel("Aygıt bilgisi:"), 1, 0, label_align)
        form.addWidget(self.camera_details, 1, 1)

        copy_icon = QIcon(
            str(
                Path(__file__).resolve().parents[1]
                / "assests"
                / "images"
                / "copy.png"
            )
        )

        address_controls = QHBoxLayout()
        address_controls.setContentsMargins(0, 0, 0, 0)
        address_controls.setSpacing(4)
        self.local_address = QLineEdit(local_ip())
        self.local_address.setReadOnly(True)
        self.local_address.setFixedHeight(40)
        address_controls.addWidget(self.local_address, stretch=1)
        self.copy_address_button = QPushButton(copy_icon, "")
        self.copy_address_button.setFixedSize(38, 40)
        self.copy_address_button.setIconSize(QSize(18, 18))
        self.copy_address_button.setToolTip("IP adresini kopyala")
        self.copy_address_button.setAccessibleName("IP'yi Kopyala")
        self.copy_address_button.clicked.connect(
            lambda: QApplication.clipboard().setText(self.local_address.text())
        )
        address_controls.addWidget(self.copy_address_button)
        address_controls.addSpacing(6)
        address_controls.addWidget(QLabel("Port:"))
        self.sender_port = QSpinBox()
        self.sender_port.setRange(1, 65535)
        self.sender_port.setValue(5000)
        self.sender_port.setFixedWidth(88)
        address_controls.addWidget(self.sender_port)
        address_controls.addSpacing(6)
        address_controls.addWidget(QLabel("PIN:"))
        self.sender_pin = QLineEdit("------")
        self.sender_pin.setReadOnly(True)
        self.sender_pin.setMaxLength(6)
        self.sender_pin.setFixedSize(88, 40)
        self.sender_pin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sender_pin.setStyleSheet("font-size: 17px; font-weight: bold;")
        address_controls.addWidget(self.sender_pin)
        self.copy_pin_button = QPushButton(copy_icon, "")
        self.copy_pin_button.setFixedSize(38, 40)
        self.copy_pin_button.setIconSize(QSize(18, 18))
        self.copy_pin_button.setToolTip("PIN'i kopyala")
        self.copy_pin_button.setAccessibleName("PIN'i Kopyala")
        self.copy_pin_button.setEnabled(False)
        self.copy_pin_button.clicked.connect(
            lambda: QApplication.clipboard().setText(self.sender_pin.text())
        )
        address_controls.addWidget(self.copy_pin_button)
        form.addWidget(
            QLabel("Alıcıda kullanılacak IP adresi:"),
            2,
            0,
            label_align,
        )
        form.addLayout(address_controls, 2, 1)
        layout.addLayout(form)

        preview_row = QHBoxLayout()
        preview_row.setSpacing(12)
        self.sender_preview = self._make_preview("Yerel kamera önizlemesi")
        preview_row.addWidget(self.sender_preview, stretch=1)

        sender_controls = QVBoxLayout()
        sender_controls.setContentsMargins(0, 0, 0, 0)
        sender_controls.setSpacing(8)
        self.sender_status = QLabel("Hazır.")
        self.sender_status.setObjectName("senderStatus")
        self.sender_status.setWordWrap(True)
        sender_controls.addWidget(self.sender_status)
        self.sender_receiver_status = QLabel("Alıcı bağlı değil.")
        self.sender_receiver_status.setWordWrap(True)
        sender_controls.addWidget(self.sender_receiver_status)

        self.start_button = QPushButton("Yayını Başlat")
        self.start_button.setEnabled(False)
        self.start_button.setMinimumHeight(42)
        self.start_button.clicked.connect(self._start_sender)
        self.stop_button = QPushButton("Yayını Durdur")
        self.stop_button.setEnabled(False)
        self.stop_button.setMinimumHeight(42)
        self.stop_button.clicked.connect(self._stop_sender)
        sender_controls.addWidget(self.start_button)
        sender_controls.addWidget(self.stop_button)

        self.resolution = QComboBox()
        self.resolution.addItem("480p (640 × 480)", (640, 480))
        self.resolution.addItem("720p (1280 × 720)", (1280, 720))
        self.resolution.addItem("1080p (1920 × 1080)", (1920, 1080))
        self.resolution.setCurrentIndex(1)
        self.resolution.currentIndexChanged.connect(self._probe_camera_fps)

        self.sender_fps = QComboBox()
        self.sender_fps.addItem("—", None)
        self.sender_fps.setEnabled(False)
        self.sender_fps.setToolTip(
            "FPS değeri seçili kameranın mevcut çözünürlükte verebildiği "
            "değere sabitlenir ve değiştirilemez."
        )

        resolution_section = QVBoxLayout()
        resolution_section.setContentsMargins(0, 0, 0, 0)
        resolution_section.setSpacing(4)
        resolution_section.addWidget(QLabel("Çözünürlük:"))
        resolution_section.addWidget(self.resolution)
        sender_controls.addLayout(resolution_section)

        fps_section = QVBoxLayout()
        fps_section.setContentsMargins(0, 0, 0, 0)
        fps_section.setSpacing(4)
        fps_section.addWidget(QLabel("Kamera FPS:"))
        fps_section.addWidget(self.sender_fps)
        sender_controls.addLayout(fps_section)

        self.sender_fps_info = QLabel(
            "FPS, seçili kameranın verebildiği değere sabitlenir; değiştirilemez."
        )
        self.sender_fps_info.setWordWrap(True)
        self.sender_fps_info.setStyleSheet("color: #9aa3b2; font-size: 11px;")
        sender_controls.addWidget(self.sender_fps_info)
        sender_controls.addStretch(1)

        preview_controls = QWidget()
        preview_controls.setFixedWidth(210)
        preview_controls.setLayout(sender_controls)
        preview_row.addWidget(preview_controls)
        layout.addLayout(preview_row, stretch=1)
        return page

    def _build_receiver_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(8)
        form = QGridLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(8)
        form.setColumnStretch(1, 1)

        host_port_row = QHBoxLayout()
        host_port_row.setContentsMargins(0, 0, 0, 0)
        host_port_row.setSpacing(10)
        self.receiver_host = QLineEdit()
        self.receiver_host.setPlaceholderText("Örn. 192.168.1.25")
        host_port_row.addWidget(self.receiver_host, stretch=1)
        host_port_row.addWidget(QLabel("TCP portu:"))
        self.receiver_port = QSpinBox()
        self.receiver_port.setRange(1, 65535)
        self.receiver_port.setValue(5000)
        self.receiver_port.setFixedWidth(110)
        host_port_row.addWidget(self.receiver_port)
        form.addWidget(
            QLabel("Gönderici IP adresi:"),
            0,
            0,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
        )
        form.addLayout(host_port_row, 0, 1)
        layout.addLayout(form)

        self.receiver_hint = QLabel()
        self.receiver_hint.setWordWrap(True)
        self.receiver_hint.hide()

        preview_row = QHBoxLayout()
        preview_row.setSpacing(12)
        self.receiver_preview = self._make_preview("Alınan görüntü")
        preview_row.addWidget(self.receiver_preview, stretch=1)

        receiver_controls = QVBoxLayout()
        receiver_controls.setContentsMargins(0, 0, 0, 0)
        receiver_controls.setSpacing(8)
        self.receiver_status = QLabel("Bağlı değil.")
        self.receiver_status.setObjectName("receiverStatus")
        self.receiver_status.setWordWrap(True)
        receiver_controls.addWidget(self.receiver_status)
        self.receiver_fps = QLabel("FPS: —")
        receiver_controls.addWidget(self.receiver_fps)

        pin_section = QVBoxLayout()
        pin_section.setContentsMargins(0, 0, 0, 0)
        pin_section.setSpacing(4)
        pin_section.addWidget(QLabel("Gönderici PIN'i:"))
        self.receiver_pin = QLineEdit()
        self.receiver_pin.setMaxLength(6)
        self.receiver_pin.setEchoMode(QLineEdit.EchoMode.Password)
        self.receiver_pin.setPlaceholderText("6 haneli PIN")
        pin_section.addWidget(self.receiver_pin)
        receiver_controls.addLayout(pin_section)

        self.connect_button = QPushButton("Bağlan")
        self.connect_button.setMinimumHeight(42)
        self.connect_button.clicked.connect(self._start_receiver)
        self.disconnect_button = QPushButton("Bağlantıyı Kes")
        self.disconnect_button.setEnabled(False)
        self.disconnect_button.setMinimumHeight(42)
        self.disconnect_button.clicked.connect(self._stop_receiver)
        self.obs_preview_button = QPushButton("OBS Önizlemesini Aç")
        self.obs_preview_button.setMinimumHeight(42)
        self.obs_preview_button.clicked.connect(self._open_obs_preview)
        receiver_controls.addWidget(self.connect_button)
        receiver_controls.addWidget(self.disconnect_button)
        receiver_controls.addWidget(self.obs_preview_button)
        receiver_controls.addStretch(1)

        preview_controls = QWidget()
        preview_controls.setFixedWidth(210)
        preview_controls.setLayout(receiver_controls)
        preview_row.addWidget(preview_controls)
        layout.addLayout(preview_row, stretch=1)
        return page

    @staticmethod
    def _make_preview(text: str) -> QLabel:
        label = QLabel(text)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setMinimumSize(360, 200)
        label.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        label.setStyleSheet(
            "QLabel {"
            " background: #0f1115;"
            " color: #8e96a3;"
            " border: 1px solid #2d323b;"
            " border-radius: 8px;"
            "}"
        )
        return label

    def _refresh_cameras(self) -> None:
        if self._closing:
            return
        if self._camera_worker is not None and self._camera_worker.isRunning():
            return
        self.camera_select.clear()
        self.camera_select.addItem("Kameralar aranıyor…", None)
        self._camera_fps_ready = False
        self._set_sender_fps_placeholder(
            "—",
            "Kamera bulunduğunda FPS otomatik olarak kameranın verebildiği değere sabitlenir.",
        )
        self.start_button.setEnabled(False)
        self.refresh_cameras_button.setEnabled(False)
        self.camera_details.setText("Kamera aygıtları taranıyor…")

        self._camera_worker = CameraListWorker()
        self._camera_worker.devices_found.connect(self._cameras_found)
        self._camera_worker.failed.connect(self._camera_list_failed)
        self._camera_worker.finished.connect(self._camera_list_finished)
        self._camera_worker.start()

    def _cameras_found(self, devices: list) -> None:
        if self._closing:
            return
        self.camera_select.clear()
        if not devices:
            self.camera_select.addItem("Kamera bulunamadı", None)
            self.camera_details.setText(
                "Kamera bulunamadı. Aygıtın Windows'ta etkin olduğunu doğrulayıp "
                "Cihazları Yenile'ye basın."
            )
            self._camera_fps_ready = False
            self._set_sender_fps_placeholder(
                "—",
                "Kamera bulunamadı; FPS değeri belirlenemedi.",
            )
            self.sender_status.setText("Kamera bulunamadı.")
            return

        self.camera_select.blockSignals(True)
        try:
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
        finally:
            self.camera_select.blockSignals(False)

        self.sender_status.setText(f"{len(devices)} kamera aygıtı bulundu.")
        self._show_camera_details(self.camera_select.currentIndex())

    def _camera_list_failed(self, message: str) -> None:
        self.camera_select.clear()
        self.camera_select.addItem("Kamera listesi alınamadı", None)
        self.camera_details.setText(f"Kamera tarama hatası: {message}")
        self._camera_fps_ready = False
        self._set_sender_fps_placeholder(
            "—",
            "Kamera listesi alınamadığı için FPS değeri belirlenemedi.",
        )
        self.sender_status.setText("Kamera aygıtları taranamadı.")

    def _camera_list_finished(self) -> None:
        self.refresh_cameras_button.setEnabled(True)
        self._camera_worker = None

    def _show_camera_details(self, index: int) -> None:
        device = self.camera_select.itemData(index)
        if device is None:
            return
        self.camera_details.setText(f"{device.name} seçili.")
        self._probe_camera_fps()

    def _set_sender_fps_placeholder(self, text: str, info: str) -> None:
        self.sender_fps.clear()
        self.sender_fps.addItem(text, None)
        self.sender_fps.setEnabled(False)
        self.sender_fps_info.setText(info)

    def _probe_camera_fps(self) -> None:
        if self._closing:
            return
        if self._sender_worker is not None and self._sender_worker.isRunning():
            return
        device = self.camera_select.currentData()
        if device is None:
            self._camera_fps_ready = False
            self._set_sender_fps_placeholder(
                "—",
                "FPS, seçili kameranın verebildiği değere sabitlenir; değiştirilemez.",
            )
            self.start_button.setEnabled(False)
            return

        width, height = self.resolution.currentData()
        probe = (device.index, width, height, device.backend, device.name)
        self._camera_fps_ready = False
        self.start_button.setEnabled(False)
        self._set_sender_fps_placeholder(
            "Ölçülüyor…",
            "Seçili kameranın verebileceği FPS değeri ölçülüyor…",
        )
        if (
            self._camera_fps_probe_worker is not None
            and self._camera_fps_probe_worker.isRunning()
        ):
            self._pending_camera_fps_probe = probe
            return

        self._pending_camera_fps_probe = None
        self._start_camera_fps_probe(probe)

    def _start_camera_fps_probe(
        self,
        probe: tuple[int, int, int, int, str],
    ) -> None:
        worker = CameraFpsWorker(*probe)
        worker.fps_found.connect(self._camera_fps_found)
        worker.failed.connect(self._camera_fps_failed)
        worker.finished.connect(self._camera_fps_probe_finished)
        self._camera_fps_probe_worker = worker
        worker.start()

    def _camera_fps_found(self, fps: int) -> None:
        if self._pending_camera_fps_probe is not None:
            return
        self._camera_fps_ready = True
        self.sender_fps.clear()
        self.sender_fps.addItem(f"{fps}", fps)
        self.sender_fps.setEnabled(False)
        self.sender_fps_info.setText(
            f"FPS, mevcut kameranın bu çözünürlükte verebildiği {fps} FPS "
            "değerine sabitlendi; değiştirilemez."
        )
        if self._sender_worker is None or not self._sender_worker.isRunning():
            self.start_button.setEnabled(self.camera_select.currentData() is not None)

    def _camera_fps_failed(self, message: str) -> None:
        if self._pending_camera_fps_probe is not None:
            return
        self._camera_fps_ready = False
        self._set_sender_fps_placeholder(
            "—",
            f"Kamera FPS değeri ölçülemedi: {message}",
        )
        self.start_button.setEnabled(False)

    def _camera_fps_probe_finished(self) -> None:
        self._camera_fps_probe_worker = None
        if self._closing:
            self._pending_camera_fps_probe = None
            return
        if self._pending_camera_fps_probe is not None:
            probe = self._pending_camera_fps_probe
            self._pending_camera_fps_probe = None
            self._start_camera_fps_probe(probe)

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
        fps = self.sender_fps.currentData()
        if fps is None:
            self.sender_status.setText("Kamera FPS değeri henüz belirlenmedi.")
            return
        self.sender_pin.setText("------")
        width, height = self.resolution.currentData()
        self._sender_worker = SenderWorker(
            camera_index=device.index,
            width=width,
            height=height,
            fps=int(fps),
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
        self._sender_worker.receiver_status_changed.connect(
            self.sender_receiver_status.setText
        )
        self._sender_worker.failed.connect(
            lambda message: self.sender_status.setText(f"Hata: {message}")
        )
        self._sender_worker.finished.connect(self._sender_finished)
        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.sender_status.setText("Kamera başlatılıyor…")
        self.sender_receiver_status.setText("Alıcı bağlı değil.")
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
        self.start_button.setEnabled(
            self._camera_fps_ready and self.camera_select.currentData() is not None
        )
        self.stop_button.setEnabled(False)
        self.sender_pin.setText("------")
        self.copy_pin_button.setEnabled(False)
        self.sender_receiver_status.setText("Alıcı bağlı değil.")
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
        self._receiver_worker.status_changed.connect(
            self._receiver_status_changed
        )
        self._receiver_worker.failed.connect(
            lambda message: self.receiver_status.setText(message)
        )
        self._receiver_worker.fps_changed.connect(
            lambda fps: self.receiver_fps.setText(f"FPS: {fps:.1f}")
        )
        self._receiver_worker.finished.connect(self._receiver_finished)
        self.connect_button.setEnabled(False)
        self.disconnect_button.setEnabled(True)
        self.receiver_status.setText("Bağlanılıyor…")
        self._receiver_worker.start()

    def _receiver_status_changed(self, message: str) -> None:
        if message.startswith("Bağlandı:"):
            self._open_obs_preview()
            self.receiver_status.setText(
                f"{message}\nOBS'de OBS Önizlemesini Aç düğmesine basın; "
                "Pencere Yakalama özelliklerinde 'Pencere Eşleşme Önceliği "
                "(Window Match Priority)' ayarını mutlaka 'Pencere başlığı "
                "eşleşmeli (Window title must match)' yapın."
            )
            return
        self.receiver_status.setText(message)

    def _stop_receiver(self) -> None:
        if self._receiver_worker is not None and self._receiver_worker.isRunning():
            self._receiver_worker.stop()
            self.disconnect_button.setEnabled(False)

    def _receiver_finished(self) -> None:
        self.connect_button.setEnabled(True)
        self.disconnect_button.setEnabled(False)
        self.receiver_preview.setPixmap(QPixmap())
        self.receiver_preview.setText("Alınan görüntü")
        if self.receiver_obs_preview is not None:
            self.receiver_obs_preview.setPixmap(QPixmap())
            self.receiver_obs_preview.setText("Alıcıya bağlanınca görüntü burada görünür.")
        self.receiver_fps.setText("FPS: —")
        self._receiver_worker = None

    def _open_obs_preview(self) -> None:
        if self.receiver_obs_preview is None:
            self.receiver_obs_preview = self._make_preview(
                "Alıcıya bağlanınca görüntü burada görünür."
            )
            self.receiver_obs_preview.setWindowTitle(
                "CamBridge - Kamera Önizlemesi"
            )
            self.receiver_obs_preview.setMinimumSize(640, 360)
        self.receiver_obs_preview.show()
        self.receiver_obs_preview.raise_()
        self.receiver_obs_preview.activateWindow()

    def _update_previews(self) -> None:
        if self._sender_worker is not None:
            self._show_frame(self.sender_preview, self._sender_worker.take_latest_frame())
        if self._receiver_worker is not None:
            frame = self._receiver_worker.take_latest_frame()
            self._show_frame(self.receiver_preview, frame)
            if frame is not None and self.receiver_obs_preview is not None:
                if self.receiver_obs_preview.isVisible():
                    self._show_frame(self.receiver_obs_preview, frame)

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
        if self._obs_setup_wizard is not None:
            event.ignore()
            self._obs_setup_wizard.emphasize_completion()
            return
        self._closing = True
        self._pending_camera_fps_probe = None
        if self._camera_worker is not None and self._camera_worker.isRunning():
            self._camera_worker.wait()
        if (
            self._camera_fps_probe_worker is not None
            and self._camera_fps_probe_worker.isRunning()
        ):
            self._camera_fps_probe_worker.wait()
        if self._sender_worker is not None and self._sender_worker.isRunning():
            self._sender_worker.requestInterruption()
            self._sender_worker.wait()
        if self._receiver_worker is not None and self._receiver_worker.isRunning():
            self._receiver_worker.stop()
            self._receiver_worker.wait()
        if self.receiver_obs_preview is not None:
            self.receiver_obs_preview.close()
        event.accept()

    def moveEvent(self, event) -> None:
        super().moveEvent(event)
        if self._obs_setup_wizard is not None:
            self._place_obs_setup_wizard()

    def _place_obs_setup_wizard(self) -> None:
        wizard = self._obs_setup_wizard
        if wizard is None:
            return
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            return
        available = screen.availableGeometry()
        main_geometry = self.frameGeometry()
        wizard_width = wizard.width()
        wizard_height = wizard.height()
        gap = 12

        left = main_geometry.left() - wizard_width - gap
        right = main_geometry.right() + gap
        if left >= available.left():
            x = left
        elif right + wizard_width <= available.right() + 1:
            x = right
        else:
            x = max(
                available.left(),
                min(left, available.right() - wizard_width + 1),
            )
        y = max(
            available.top(),
            min(
                main_geometry.top(),
                available.bottom() - wizard_height + 1,
            ),
        )
        wizard.move(x, y)

    def _show_obs_setup_wizard(self) -> None:
        if self._obs_setup_wizard is not None:
            self._obs_setup_wizard.raise_()
            self._obs_setup_wizard.activateWindow()
            return

        wizard = OBSSetupWizard(self)
        wizard.setWindowTitle("Discord için OBS kurulumu")
        wizard.setModal(False)
        wizard.setOption(QWizard.WizardOption.IndependentPages, True)
        wizard.setOption(QWizard.WizardOption.NoCancelButton, True)
        pages = [
            (
                "Discord için kolay OBS kurulumu",
                "CamBridge görüntüsünü Discord'da kamera olarak kullanmak "
                "birkaç kısa adımda tamamlanır; bu sihirbaz sizi sırayla "
                "yönlendirir. OBS Studio alıcı bilgisayarda kurulu olmalıdır. "
                "Yalnızca ekran paylaşımı yapacaksanız OBS gerekmez.",
            ),
            (
                "1. CamBridge alıcısına bağlanın",
                "Alıcı sekmesinde göndericinin IP adresini, portunu ve PIN'ini "
                "girip Bağlan'a basın. Bağlantı kurulunca kamera önizleme "
                "penceresi otomatik açılır.",
            ),
            (
                "2. Kamera önizlemesini açın",
                "Alıcı sekmesindeki OBS Önizlemesini Aç düğmesine tıklayın. "
                "Açılan ayrı pencerede yalnızca kamera görüntüsü bulunmalı; "
                "pencere başlığı CamBridge - Kamera Önizlemesi olmalıdır.",
            ),
            (
                "3. OBS'de pencere yakalama kaynağı ekleyin",
                "OBS Kaynaklar bölümünde + düğmesine basıp Pencere Yakalama "
                "ekleyin. Pencere olarak CamBridge - Kamera Önizlemesi'ni "
                "seçin; ana CamBridge penceresini seçmeyin.",
            ),
            (
                "4. Pencere başlığını eşleştirin",
                "Pencere Yakalama kaynağının Özellikler bölümünde Pencere "
                "Eşleştirme Önceliği (Window Match Priority) ayarını mutlaka "
                "Pencere başlığı eşleşmeli (Window title must match) yapın. "
                "Bu ayar, OBS'nin ana CamBridge penceresini seçmesini önler.",
            ),
            (
                "5. OBS sanal kamerasını Discord'da seçin",
                "OBS'de Sanal Kamerayı Başlat'a basın. Discord kamera "
                "ayarlarında OBS Virtual Camera'yı seçin. Listede yoksa "
                "önce OBS'de sanal kameranın çalıştığını doğrulayın, sonra "
                "Discord'u yeniden başlatın.",
            ),
        ]
        page_ids = []
        for index, (title, description) in enumerate(pages):
            page = QWizardPage()
            page.setTitle(title)
            page.setProperty("instruction", description)
            page_layout = QVBoxLayout(page)
            page_layout.setContentsMargins(14, 8, 14, 6)
            page_layout.setSpacing(12)
            instruction = QLabel(description)
            instruction.setWordWrap(True)
            instruction.setMaximumWidth(500)
            instruction.setStyleSheet("line-height: 1.4;")
            page_layout.addWidget(instruction)
            if index == 0:
                obs_download_button = QPushButton("OBS Studio'yu İndir")
                obs_download_button.setMinimumHeight(34)
                obs_download_button.clicked.connect(
                    lambda: QDesktopServices.openUrl(
                        QUrl("https://obsproject.com/tr/download")
                    )
                )
                page_layout.addWidget(
                    obs_download_button,
                    alignment=Qt.AlignmentFlag.AlignLeft,
                )
                wizard.obs_download_button = obs_download_button
            page_ids.append(wizard.addPage(page))

        button_labels = (
            (QWizard.WizardButton.BackButton, "Geri"),
            (QWizard.WizardButton.NextButton, "İleri"),
            (QWizard.WizardButton.CancelButton, "İptal"),
            (QWizard.WizardButton.FinishButton, "Tamam"),
        )
        for button, label in button_labels:
            wizard.setButtonText(button, label)
            wizard.button(button).setText(label)

        def resize_to_current_page(_page_id: int | None = None) -> None:
            page = wizard.currentPage()
            if page is None:
                page = wizard.page(page_ids[0])
            if page is None:
                return
            wizard.attach_warning_to_current_page()
            page_layout = page.layout()
            content_size = page_layout.sizeHint()
            wizard.setFixedSize(
                content_size.width() + 18,
                content_size.height() + 175,
            )
            self._place_obs_setup_wizard()
            for button, label in button_labels:
                wizard.button(button).setText(label)

        wizard._on_warning_changed = resize_to_current_page

        wizard.currentIdChanged.connect(
            lambda page_id: QTimer.singleShot(
                0,
                lambda: resize_to_current_page(page_id),
            )
        )
        resize_to_current_page()
        self._obs_setup_wizard = wizard
        wizard.finished.connect(
            lambda _result: setattr(self, "_obs_setup_wizard", None)
        )
        wizard.show()
        QTimer.singleShot(0, resize_to_current_page)


def run_app() -> int:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    QTimer.singleShot(0, window._show_obs_setup_wizard)
    return app.exec()
