import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow
from ui.workers import SenderWorker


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
            def __init__(self, port, pin):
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
