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

        self.assertIn("IP adresini girin", window.receiver_status.text())
        self.assertTrue(window.connect_button.isEnabled())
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
                pass

            def start(self):
                pass

            def read(self, timeout):
                raise RuntimeError("Stop test worker")

            def stop(self):
                pass

        class FakeServer:
            def __init__(self, port):
                pass

            def start(self):
                return 5000

            def stop(self):
                pass

        worker = SenderWorker(0, 1280, 720, 30, 80, 5000)
        statuses = []
        failures = []
        worker.status_changed.connect(statuses.append)
        worker.failed.connect(failures.append)

        with (
            patch("ui.workers.Camera", FakeCamera),
            patch("ui.workers.SenderServer", FakeServer),
            patch("ui.workers.local_ip", return_value="192.168.1.10"),
        ):
            worker.run()

        self.assertIn("Yayın açık: 192.168.1.10:5000", statuses)
        self.assertEqual(failures, ["Stop test worker"])


if __name__ == "__main__":
    unittest.main()
