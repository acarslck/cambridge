import unittest
from types import SimpleNamespace
from unittest.mock import patch

import cv2

from core.devices import list_cameras


class CameraEnumerationTests(unittest.TestCase):
    def test_merges_backends_without_listing_same_device_twice(self):
        media_foundation_camera = SimpleNamespace(
            name="USB Webcam",
            path=r"\\?\usb#vid_1234&pid_5678#device#{media-guid}\global",
            vid=0x1234,
            pid=0x5678,
            index=0,
            backend=cv2.CAP_MSMF,
        )
        directshow_duplicate = SimpleNamespace(
            name="USB Webcam",
            path=r"\\?\usb#vid_1234&pid_5678#device#{directshow-guid}\global",
            vid=0x1234,
            pid=0x5678,
            index=0,
            backend=cv2.CAP_DSHOW,
        )
        virtual_camera = SimpleNamespace(
            name="Phone Virtual Camera",
            path=r"\\?\swd#vcamdevapi#phone-camera#{directshow-guid}",
            vid=None,
            pid=None,
            index=1,
            backend=cv2.CAP_DSHOW,
        )

        def enumerate_for_backend(backend):
            if backend == cv2.CAP_MSMF:
                return [media_foundation_camera]
            return [directshow_duplicate, virtual_camera]

        with patch(
            "core.devices.enumerate_opencv_cameras",
            side_effect=enumerate_for_backend,
        ):
            devices = list_cameras()

        self.assertEqual(
            [device.name for device in devices],
            ["USB Webcam", "Phone Virtual Camera"],
        )
        self.assertEqual(devices[0].backend, cv2.CAP_MSMF)
        self.assertEqual(devices[1].backend, cv2.CAP_DSHOW)


if __name__ == "__main__":
    unittest.main()
