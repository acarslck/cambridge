import os
import socket
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QWizard

from ui.main_window import MainWindow
from ui.workers import ReceiverWorker, SenderWorker


class MainWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_receiver_requires_ip_address(self):
        window = MainWindow()
        window.receiver_host.setText("")

        window.connect_button.click()

        self.assertTrue(window.receiver_hint.wordWrap())
        self.assertIn("IP adresini girin", window.receiver_status.text())
        self.assertTrue(window.connect_button.isEnabled())
        window.close()

    def test_receiver_hint_does_not_add_visible_preview_text(self):
        window = MainWindow()

        self.assertTrue(window.receiver_hint.isHidden())
        self.assertTrue(window.receiver_hint.wordWrap())
        window.close()

    def test_startup_obs_wizard_shows_setup_steps_in_order(self):
        window = MainWindow()

        window._show_obs_setup_wizard()
        wizard = window._obs_setup_wizard
        page_ids = wizard.pageIds()
        page_text = "\n".join(
            f"{wizard.page(page_id).title()}\n"
            f"{wizard.page(page_id).property('instruction')}"
            for page_id in page_ids
        )

        self.assertEqual(len(page_ids), 6)
        self.assertFalse(wizard.isModal())
        self.assertEqual(wizard.minimumSize(), wizard.maximumSize())
        initial_size = wizard.size()
        self.assertLess(wizard.height(), 350)
        wizard.next()
        self.app.processEvents()
        self.assertLess(wizard.height(), 300)
        self.assertNotEqual(wizard.size(), initial_size)
        expected_content_size = wizard.currentPage().layout().sizeHint()
        self.assertEqual(wizard.width(), expected_content_size.width() + 18)
        self.assertEqual(wizard.height(), expected_content_size.height() + 175)
        self.assertEqual(wizard.button(QWizard.WizardButton.BackButton).text(), "Geri")
        self.assertEqual(
            wizard.button(QWizard.WizardButton.NextButton).text(),
            "İleri",
        )
        self.assertEqual(
            wizard.button(QWizard.WizardButton.CancelButton).text(),
            "İptal",
        )
        self.assertTrue(
            wizard.testOption(QWizard.WizardOption.NoCancelButton)
        )
        wizard.setCurrentId(page_ids[-1])
        self.app.processEvents()
        self.assertEqual(
            wizard.button(QWizard.WizardButton.FinishButton).text(),
            "Tamam",
        )
        self.assertLess(
            page_text.index("1. CamBridge alıcısına bağlanın"),
            page_text.index("2. Kamera önizlemesini açın"),
        )
        self.assertIn("alıcı bilgisayarda", page_text)
        self.assertIn("birkaç kısa adımda", page_text)
        self.assertIn("OBS Önizlemesini Aç", page_text)
        self.assertIn("Pencere başlığı eşleşmeli", page_text)
        self.assertIn("OBS Virtual Camera", page_text)
        wizard.setCurrentId(page_ids[0])
        self.app.processEvents()
        with patch("ui.main_window.QDesktopServices.openUrl") as open_url:
            wizard.obs_download_button.click()
        open_url.assert_called_once()
        self.assertEqual(
            open_url.call_args.args[0].toString(),
            "https://obsproject.com/tr/download",
        )
        wizard.accept()
        window.close()

    def test_obs_wizard_stays_open_and_follows_main_window_until_finish(self):
        window = MainWindow()
        window.move(100, 100)
        window.show()
        window._show_obs_setup_wizard()
        wizard = window._obs_setup_wizard
        self.app.processEvents()

        old_wizard_position = wizard.frameGeometry().topLeft()
        window.move(180, 140)
        self.app.processEvents()
        self.assertNotEqual(
            wizard.frameGeometry().topLeft(),
            old_wizard_position,
        )

        self.assertTrue(wizard._completion_warning.isHidden())
        height_before_warning = wizard.height()

        wizard.close()
        self.app.processEvents()
        self.assertTrue(wizard.isVisible())
        self.assertTrue(wizard._completion_warning.isVisible())
        self.assertIs(wizard._completion_warning.window(), wizard)
        self.assertLess(wizard.height(), height_before_warning + 110)

        window.close()
        self.app.processEvents()
        self.assertTrue(window.isVisible())
        self.assertTrue(wizard._completion_warning.isVisible())
        self.assertIn("tamamlayıp", wizard._completion_warning.text())

        wizard.accept()
        self.app.processEvents()
        window.close()

    def test_obs_preview_opens_as_a_separate_camera_only_window(self):
        window = MainWindow()

        window._open_obs_preview()

        self.assertTrue(window.receiver_obs_preview.isWindow())
        self.assertEqual(
            window.receiver_obs_preview.windowTitle(),
            "CamBridge - Kamera Önizlemesi",
        )
        self.assertIsNot(window.receiver_obs_preview, window.receiver_preview)
        window.close()

    def test_receiver_connection_opens_obs_preview_and_shows_setup_steps(self):
        window = MainWindow()

        with patch.object(window, "_open_obs_preview") as open_preview:
            window._receiver_status_changed("Bağlandı: 192.168.1.25:5000")

        open_preview.assert_called_once()
        self.assertIn("Pencere Yakalama", window.receiver_status.text())
        self.assertIn("Pencere başlığı eşleşmeli", window.receiver_status.text())
        window.close()

    def test_window_size_is_fixed(self):
        window = MainWindow()

        self.assertEqual(window.minimumSize(), window.maximumSize())
        self.assertEqual(window.minimumSize().width(), 760)
        self.assertEqual(window.minimumSize().height(), 600)
        self.assertEqual(window._preview_timer.interval(), 16)
        window.close()

    def test_sender_fps_is_locked_to_detected_camera_fps_and_explained(self):
        from types import SimpleNamespace

        with patch.object(MainWindow, "_refresh_cameras"):
            window = MainWindow()
        window.show()
        self.app.processEvents()

        self.assertFalse(window.sender_fps.isEnabled())
        self.assertIn("sabitlenir", window.sender_fps_info.text())
        self.assertIn("değiştirilemez", window.sender_fps.toolTip())

        device = SimpleNamespace(
            index=0,
            name="TestCam",
            backend=0,
            vid=None,
            pid=None,
            path=None,
        )
        with patch.object(window, "_start_camera_fps_probe") as start_probe:
            window._cameras_found([device])

        start_probe.assert_called_once_with((0, 1280, 720, 0, "TestCam"))
        self.assertEqual(window.camera_details.text(), "TestCam seçili.")
        self.assertNotIn("VID", window.camera_details.text())
        self.assertNotIn("PID", window.camera_details.text())
        self.assertNotIn("Bağlantı", window.camera_details.text())
        self.assertFalse(window.start_button.isEnabled())

        window._camera_fps_found(30)
        self.app.processEvents()

        self.assertFalse(window.sender_fps.isEnabled())
        self.assertEqual(window.sender_fps.count(), 1)
        self.assertEqual(window.sender_fps.currentText(), "30")
        self.assertEqual(window.sender_fps.currentData(), 30)
        self.assertTrue(window.start_button.isEnabled())
        self.assertIn("30 FPS", window.sender_fps_info.text())
        self.assertIn("değiştirilemez", window.sender_fps_info.text())
        self.assertLessEqual(
            window.sender_fps_info.geometry().bottom(),
            window.stop_button.parentWidget().height(),
        )

        with patch.object(window, "_start_camera_fps_probe") as start_probe:
            window.resolution.setCurrentIndex(2)

        start_probe.assert_called_once_with((0, 1920, 1080, 0, "TestCam"))
        window.close()

    def test_sender_preview_is_left_of_action_buttons(self):
        window = MainWindow()

        preview_geometry = window.sender_preview.geometry()
        start_geometry = window.start_button.geometry()

        self.assertLess(preview_geometry.center().x(), start_geometry.center().x())
        window.close()

    def test_receiver_preview_is_left_of_action_buttons(self):
        with patch.object(MainWindow, "_refresh_cameras"):
            window = MainWindow()
        window.centralWidget().setCurrentIndex(1)
        window.show()
        self.app.processEvents()

        preview_center = window.receiver_preview.mapTo(
            window, window.receiver_preview.rect().center()
        )
        connect_center = window.connect_button.mapTo(
            window, window.connect_button.rect().center()
        )
        connect_rect = window.connect_button.geometry()
        disconnect_rect = window.disconnect_button.geometry()
        obs_rect = window.obs_preview_button.geometry()

        self.assertLess(preview_center.x(), connect_center.x())
        self.assertLess(connect_rect.center().y(), disconnect_rect.center().y())
        self.assertLess(disconnect_rect.center().y(), obs_rect.center().y())
        self.assertLessEqual(
            abs(connect_rect.left() - disconnect_rect.left()),
            1,
        )
        self.assertLessEqual(
            abs(disconnect_rect.left() - obs_rect.left()),
            1,
        )
        window.close()

    def test_receiver_port_is_next_to_ip_address(self):
        with patch.object(MainWindow, "_refresh_cameras"):
            window = MainWindow()
        window.centralWidget().setCurrentIndex(1)
        window.show()
        self.app.processEvents()

        host_rect = window.receiver_host.geometry()
        port_rect = window.receiver_port.geometry()
        pin_rect = window.receiver_pin.geometry()
        connect_rect = window.connect_button.geometry()

        self.assertLessEqual(abs(host_rect.center().y() - port_rect.center().y()), 1)
        self.assertLess(host_rect.right(), port_rect.left())
        self.assertLess(pin_rect.bottom(), connect_rect.top())
        self.assertLessEqual(
            abs(pin_rect.left() - connect_rect.left()),
            1,
        )
        self.assertLessEqual(
            abs(pin_rect.right() - connect_rect.right()),
            1,
        )
        window.close()

    def test_sender_resolution_and_fps_are_below_action_buttons(self):
        window = MainWindow()
        window.show()
        self.app.processEvents()

        stop_bottom = window.stop_button.geometry().bottom()
        resolution_rect = window.resolution.geometry()
        fps_rect = window.sender_fps.geometry()

        self.assertGreater(resolution_rect.top(), stop_bottom)
        self.assertGreater(fps_rect.top(), resolution_rect.bottom())
        self.assertLessEqual(
            abs(resolution_rect.left() - window.stop_button.geometry().left()),
            1,
        )
        self.assertLessEqual(
            abs(resolution_rect.right() - window.stop_button.geometry().right()),
            1,
        )
        self.assertLessEqual(
            fps_rect.bottom(),
            window.stop_button.parentWidget().height(),
        )
        window.close()

    def test_sender_resolution_updates_after_60_fps_fallback(self):
        window = MainWindow()

        window._sender_resolution_changed(640, 480)

        self.assertEqual(window.resolution.currentData(), (640, 480))
        window.close()

    def test_sender_pin_is_displayed_and_announced(self):
        window = MainWindow()

        with patch("ui.main_window.QMessageBox.information") as show_message:
            window._sender_pin_ready("123456")

        self.assertEqual(window.sender_pin.text(), "123456")
        self.assertTrue(window.copy_pin_button.isEnabled())
        show_message.assert_called_once()
        self.assertIn("123456", show_message.call_args.args[2])
        window.copy_pin_button.click()
        self.assertEqual(self.app.clipboard().text(), "123456")
        window.close()

    def test_receiver_requires_pin_when_ip_is_present(self):
        window = MainWindow()
        window.receiver_host.setText("192.168.1.25")
        window.receiver_pin.clear()

        window.connect_button.click()

        self.assertIn("PIN 6 haneli olmalı", window.receiver_status.text())
        self.assertTrue(window.connect_button.isEnabled())
        self.assertIsNone(window._receiver_worker)
        window.close()

    def test_sender_ip_can_be_copied(self):
        window = MainWindow()

        self.assertEqual(window.copy_address_button.text(), "")
        self.assertFalse(window.copy_address_button.icon().isNull())
        self.assertEqual(window.copy_pin_button.text(), "")
        self.assertFalse(window.copy_pin_button.icon().isNull())

        window.copy_address_button.click()

        self.assertEqual(
            self.app.clipboard().text(),
            window.local_address.text(),
        )
        window.close()

    def test_sender_ip_label_is_left_of_ip_input(self):
        from PySide6.QtWidgets import QLabel

        with patch.object(MainWindow, "_refresh_cameras"):
            window = MainWindow()
        window.show()
        self.app.processEvents()

        ip_label = next(
            label
            for label in window.findChildren(QLabel)
            if label.text() == "Alıcıda kullanılacak IP adresi:"
        )
        label_rect = ip_label.geometry()
        input_rect = window.local_address.geometry()
        port_rect = window.sender_port.geometry()
        pin_rect = window.sender_pin.geometry()

        self.assertLessEqual(abs(label_rect.center().y() - input_rect.center().y()), 2)
        self.assertLess(label_rect.right(), input_rect.left())
        self.assertLessEqual(abs(input_rect.center().y() - port_rect.center().y()), 2)
        self.assertLess(input_rect.right(), port_rect.left())
        self.assertLessEqual(abs(port_rect.center().y() - pin_rect.center().y()), 2)
        self.assertLess(port_rect.right(), pin_rect.left())
        window.close()

    def test_project_logo_is_used_as_window_icon(self):
        window = MainWindow()

        self.assertFalse(window.windowIcon().isNull())
        self.assertFalse(self.app.windowIcon().isNull())
        window.close()

    def test_stylesheet_arrow_icons_are_png_and_loadable(self):
        import re
        from pathlib import Path
        from PySide6.QtGui import QPixmap

        stylesheet = MainWindow._minimal_stylesheet()
        urls = re.findall(r'url\("([^"]+)"\)', stylesheet)

        self.assertEqual(len(urls), 3)
        for url in urls:
            self.assertTrue(url.endswith(".png"), f"Expected PNG icon, got {url}")
            self.assertTrue(Path(url).is_file(), f"Missing icon: {url}")
            self.assertFalse(QPixmap(url).isNull(), f"Failed to load icon: {url}")

    def test_receiver_reports_closed_broadcast_instead_of_timeout(self):
        worker = ReceiverWorker("192.168.1.25", 5000, "123456")
        failures = []
        worker.failed.connect(failures.append)

        with patch(
            "ui.workers.socket.create_connection",
            side_effect=socket.timeout("timed out"),
        ):
            worker.run()

        self.assertEqual(len(failures), 1)
        self.assertIn("Yayın bulunamadı veya kapalı", failures[0])

    def test_receiver_reports_sender_stopped_stream(self):
        class FakeConnection:
            def settimeout(self, timeout):
                pass

            def close(self):
                pass

        worker = ReceiverWorker("192.168.1.25", 5000, "123456")
        failures = []
        worker.failed.connect(failures.append)

        with (
            patch(
                "ui.workers.socket.create_connection",
                return_value=FakeConnection(),
            ),
            patch("ui.workers.authenticate_with_pin"),
            patch("ui.workers.receive_frame", return_value=None),
        ):
            worker.run()

        self.assertEqual(failures, ["Gönderici yayını durdurdu."])

    def test_sender_worker_reports_its_address(self):
        class FakeCamera:
            def __init__(self, **kwargs):
                self.width = kwargs["width"]
                self.height = kwargs["height"]

            def start(self):
                pass

            def read(self, timeout):
                raise RuntimeError("Stop test worker")

            def stop(self):
                pass

        class FakeServer:
            def __init__(self, port, pin, **kwargs):
                self.pin = pin

            def start(self):
                return 5000

            def stop(self):
                pass

        worker = SenderWorker(0, 1280, 720, 30, 80, 5000)
        statuses = []
        failures = []
        pins = []
        worker.status_changed.connect(statuses.append)
        worker.failed.connect(failures.append)
        worker.pin_changed.connect(pins.append)

        with (
            patch("ui.workers.Camera", FakeCamera),
            patch("ui.workers.SenderServer", FakeServer),
            patch("ui.workers.local_ip", return_value="192.168.1.10"),
        ):
            worker.run()

        self.assertIn("Yayın açık: 192.168.1.10:5000", statuses)
        self.assertEqual(len(pins), 1)
        self.assertEqual(len(pins[0]), 6)
        self.assertTrue(pins[0].isdigit())
        self.assertEqual(failures, ["Stop test worker"])


if __name__ == "__main__":
    unittest.main()
