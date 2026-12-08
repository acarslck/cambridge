"""Background-threaded OpenCV camera capture."""

import queue
import threading

import cv2
import numpy as np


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
            capture = cv2.VideoCapture(self.camera_index, self.backend)
            if not capture.isOpened():
                raise RuntimeError(
                    f"'{self.camera_name}' açılamadı. Kameranın bağlı ve başka "
                    "bir uygulama tarafından kullanılmıyor olduğunu kontrol edin."
                )

            capture.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            capture.set(cv2.CAP_PROP_FPS, self.fps)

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
