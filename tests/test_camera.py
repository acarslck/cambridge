import unittest
from unittest.mock import Mock, patch

import cv2
import numpy as np

from core.camera import Camera, correct_camera_orientation
from main import build_parser


class CameraFpsTests(unittest.TestCase):
    def test_corrects_mirrored_camera_orientation(self):
        frame = np.array([[[10, 0, 0], [20, 0, 0], [30, 0, 0]]], dtype=np.uint8)

        corrected = correct_camera_orientation(frame)

        np.testing.assert_array_equal(corrected, frame[:, ::-1])

    def test_capture_backend_receives_60_fps_request(self):
        capture = Mock()
        capture.isOpened.return_value = True
        frame = np.zeros((1, 1, 3), dtype=np.uint8)
        capture.read.return_value = (True, frame)
        camera = Camera(fps=60)

        with (
            patch("core.camera.cv2.VideoCapture", return_value=capture),
            patch.object(Camera, "_measure_fps", return_value=(60.0, frame)),
        ):
            camera.start()
            camera.stop()

        capture.set.assert_any_call(cv2.CAP_PROP_FPS, 60)

    def test_falls_back_to_480p_when_camera_cannot_capture_60_at_selected_size(self):
        frame = np.zeros((1, 1, 3), dtype=np.uint8)
        captures = [Mock(), Mock()]
        for capture in captures:
            capture.isOpened.return_value = True
            capture.read.return_value = (True, frame)
        camera = Camera(width=1280, height=720, fps=60)

        with (
            patch("core.camera.cv2.VideoCapture", side_effect=captures),
            patch.object(
                Camera,
                "_measure_fps",
                side_effect=[(30.0, frame), (60.0, frame)],
            ),
        ):
            camera.start()
            camera.stop()

        self.assertEqual((camera.width, camera.height), (640, 480))
        captures[1].set.assert_any_call(cv2.CAP_PROP_FRAME_WIDTH, 640)
        captures[1].set.assert_any_call(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    def test_reports_when_camera_cannot_reach_60_at_480p(self):
        frame = np.zeros((1, 1, 3), dtype=np.uint8)
        capture = Mock()
        capture.isOpened.return_value = True
        camera = Camera(width=640, height=480, fps=60)

        with (
            patch("core.camera.cv2.VideoCapture", return_value=capture),
            patch.object(Camera, "_measure_fps", return_value=(30.0, frame)),
            self.assertRaisesRegex(RuntimeError, "60 FPS sağlayamadı"),
        ):
            camera.start()

    def test_command_line_accepts_60_fps(self):
        args = build_parser().parse_args(["send", "--fps", "60"])

        self.assertEqual(args.fps, 60)


if __name__ == "__main__":
    unittest.main()
