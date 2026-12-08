"""Background-threaded OpenCV camera capture."""

import queue
import threading
import time

import cv2
import numpy as np

MIN_60_FPS = 57
_CAMERA_WARMUP_FRAMES = 5


def correct_camera_orientation(frame: np.ndarray) -> np.ndarray:
    return cv2.flip(frame, 1)


def detect_camera_fps(
    camera_index: int,
    width: int,
    height: int,
    backend: int = cv2.CAP_ANY,
    camera_name: str = "camera",
) -> int:
    capture = cv2.VideoCapture(camera_index, backend)
    if not capture.isOpened():
        capture.release()
        raise RuntimeError(f"'{camera_name}' açılamadı.")

    try:
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        capture.set(cv2.CAP_PROP_FPS, 60)
        fps = capture.get(cv2.CAP_PROP_FPS)
        if fps <= 0:
            for _ in range(_CAMERA_WARMUP_FRAMES):
                ok, _frame = capture.read()
                if not ok:
                    raise RuntimeError("Kameradan görüntü alınamadı.")

            started = time.monotonic()
            frame_count = 0
            while True:
                ok, _frame = capture.read()
                if not ok:
                    raise RuntimeError("Kamera görüntüsü kesildi.")
                frame_count += 1
                elapsed = time.monotonic() - started
                if elapsed >= 1:
                    fps = frame_count / elapsed
                    break
        return max(1, round(fps))
    finally:
        capture.release()


class Camera:
    """Capture frames continuously while keeping only the newest frame."""

    def __init__(
        self,
        camera_index: int = 0,
        width: int = 1280,
        height: int = 720,
        fps: int = 30,
        backend: int = cv2.CAP_ANY,
        camera_name: str | None = None,
    ) -> None:
        self.camera_index = camera_index
        self.width = width
        self.height = height
        self.fps = fps
        self.backend = backend
        self.camera_name = camera_name or f"kamera {camera_index}"
        self._frames: queue.Queue[np.ndarray] = queue.Queue(maxsize=1)
        self._stop_event = threading.Event()
        self._ready_event = threading.Event()
        self._error: Exception | None = None
        self._thread = threading.Thread(
            target=self._capture_loop,
            name="camera-capture",
            daemon=True,
        )

    def start(self) -> None:
        self._thread.start()
        if not self._ready_event.wait(timeout=10):
            self.stop()
            raise RuntimeError("Kamera 10 saniye içinde başlatılamadı.")
        if self._error is not None:
            raise RuntimeError(f"Kamera açılamadı: {self._error}") from self._error

    def read(self, timeout: float = 1.0) -> np.ndarray | None:
        """Return the newest captured frame, dropping any older queued frame."""
        try:
            return self._frames.get(timeout=timeout)
        except queue.Empty:
            if self._error is not None:
                raise RuntimeError(f"Kamera yakalaması durdu: {self._error}") from self._error
            return None

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread.is_alive():
            self._thread.join(timeout=3)

    def _capture_loop(self) -> None:
        capture = None
        try:
            capture = self._open_capture(self.width, self.height)
            if self.fps == 60:
                measured_fps, frame = self._measure_fps(capture)
                if measured_fps < MIN_60_FPS:
                    if (self.width, self.height) == (640, 480):
                        raise RuntimeError(
                            f"Kamera 480p çözünürlükte de 60 FPS sağlayamadı "
                            f"(ölçülen: {measured_fps:.0f} FPS)."
                        )

                    capture.release()
                    self.width, self.height = 640, 480
                    capture = self._open_capture(self.width, self.height)
                    measured_fps, frame = self._measure_fps(capture)
                    if measured_fps < MIN_60_FPS:
                        raise RuntimeError(
                            f"Kamera 480p çözünürlükte de 60 FPS sağlayamadı "
                            f"(ölçülen: {measured_fps:.0f} FPS)."
                        )
            else:
                ok, frame = capture.read()
                if not ok:
                    raise RuntimeError("Kameradan görüntü alınamadı.")

            self._store_frame(frame)
            self._ready_event.set()

            while not self._stop_event.is_set():
                ok, frame = capture.read()
                if not ok:
                    raise RuntimeError("Kamera görüntüsü kesildi.")
                self._store_frame(frame)
        except Exception as error:
            self._error = error
            self._ready_event.set()
        finally:
            if capture is not None:
                capture.release()

    def _open_capture(self, width: int, height: int) -> cv2.VideoCapture:
        capture = cv2.VideoCapture(self.camera_index, self.backend)
        if not capture.isOpened():
            capture.release()
            raise RuntimeError(
                f"'{self.camera_name}' açılamadı. Kameranın bağlı ve başka "
                "bir uygulama tarafından kullanılmıyor olduğunu kontrol edin."
            )

        capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        capture.set(cv2.CAP_PROP_FPS, self.fps)
        return capture

    @staticmethod
    def _measure_fps(capture: cv2.VideoCapture) -> tuple[float, np.ndarray]:
        frame = None
        for _ in range(_CAMERA_WARMUP_FRAMES):
            ok, frame = capture.read()
            if not ok:
                raise RuntimeError("Kameradan görüntü alınamadı.")
        assert frame is not None

        started = time.monotonic()
        frame_count = 0
        while True:
            ok, frame = capture.read()
            if not ok:
                raise RuntimeError("Kamera görüntüsü kesildi.")
            frame_count += 1
            elapsed = time.monotonic() - started
            if elapsed >= 1:
                assert frame is not None
                return frame_count / elapsed, frame

    def _store_frame(self, frame: np.ndarray) -> None:
        if self._frames.full():
            try:
                self._frames.get_nowait()
            except queue.Empty:
                pass
        try:
            self._frames.put_nowait(frame)
        except queue.Full:
            pass
