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
        self.assertLess(wizard.height(), 300)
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
        wizard.reject()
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

    def test_sender_offers_60_fps(self):
        window = MainWindow()

        self.assertGreaterEqual(window.sender_fps.findText("60"), 0)
        window.close()

    def test_sender_preview_is_left_of_action_buttons(self):
        window = MainWindow()

        preview_geometry = window.sender_preview.geometry()
        start_geometry = window.start_button.geometry()

        self.assertLess(preview_geometry.center().x(), start_geometry.center().x())
        window.close()

    def test_sender_resolution_fps_and_port_are_side_by_side(self):
        window = MainWindow()
        window.show()
        self.app.processEvents()

        centers = [
            widget.geometry().center()
            for widget in (window.resolution, window.sender_fps, window.sender_port)
        ]

        self.assertLessEqual(abs(centers[0].y() - centers[1].y()), 1)
        self.assertLessEqual(abs(centers[1].y() - centers[2].y()), 1)
        self.assertLess(centers[0].x(), centers[1].x())
        self.assertLess(centers[1].x(), centers[2].x())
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

        window.copy_address_button.click()

        self.assertEqual(
            self.app.clipboard().text(),
            window.local_address.text(),
        )
        window.close()

    def test_project_logo_is_used_as_window_icon(self):
        window = MainWindow()

        self.assertFalse(window.windowIcon().isNull())
        self.assertFalse(self.app.windowIcon().isNull())
        window.close()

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
