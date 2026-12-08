"""Background workers used by the PySide6 interface."""

import queue
import socket
import threading
import time

import cv2
import numpy as np
from PySide6.QtCore import QThread, Signal

from core.camera import Camera
from core.devices import list_cameras
from core.protocol import receive_frame
from core.sender import SenderServer
from utils.network import local_ip


class CameraListWorker(QThread):
    devices_found = Signal(object)
    failed = Signal(str)

    def run(self) -> None:
        try:
            self.devices_found.emit(list_cameras())
        except (OSError, RuntimeError, cv2.error) as error:
            self.failed.emit(str(error))


class SenderWorker(QThread):
    status_changed = Signal(str)
    failed = Signal(str)

    def __init__(
        self,
        camera_index: int,
        width: int,
        height: int,
        fps: int,
        quality: int,
        port: int,
        camera_backend: int = cv2.CAP_ANY,
        camera_name: str = "camera",
    ) -> None:
        super().__init__()
        self.camera_index = camera_index
        self.width = width
        self.height = height
        self.fps = fps
        self.quality = quality
        self.port = port
        self.camera_backend = camera_backend
        self.camera_name = camera_name
        self._frames: queue.Queue[np.ndarray] = queue.Queue(maxsize=1)

    def take_latest_frame(self) -> np.ndarray | None:
        try:
            return self._frames.get_nowait()
        except queue.Empty:
            return None

    def run(self) -> None:
        camera = Camera(
            camera_index=self.camera_index,
            width=self.width,
            height=self.height,
            fps=self.fps,
            backend=self.camera_backend,
            camera_name=self.camera_name,
        )
        server = SenderServer(port=self.port)
        camera_started = False
        server_started = False
        failure: str | None = None
        try:
            camera.start()
            camera_started = True
            port = server.start()
            server_started = True
            self.status_changed.emit(f"Yayın açık: {local_ip()}:{port}")

            while not self.isInterruptionRequested():
                frame = camera.read(timeout=0.5)
                if frame is None:
                    continue
                ok, encoded = cv2.imencode(
                    ".jpg",
                    frame,
                    [cv2.IMWRITE_JPEG_QUALITY, self.quality],
                )
                if not ok:
                    raise RuntimeError("Kare JPEG olarak kodlanamadı.")
                server.publish(encoded.tobytes())
                self._store_frame(frame)
        except (OSError, RuntimeError, ValueError, cv2.error) as error:
            failure = str(error)
        finally:
            if server_started:
                server.stop()
            if camera_started:
                camera.stop()
        if failure is not None:
            self.failed.emit(failure)
        else:
            self.status_changed.emit("Yayın durduruldu.")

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


class ReceiverWorker(QThread):
    status_changed = Signal(str)
    failed = Signal(str)
    fps_changed = Signal(float)

    def __init__(self, host: str, port: int) -> None:
        super().__init__()
        self.host = host
        self.port = port
        self._frames: queue.Queue[np.ndarray] = queue.Queue(maxsize=1)
        self._socket: socket.socket | None = None
        self._socket_lock = threading.Lock()

    def take_latest_frame(self) -> np.ndarray | None:
        try:
            return self._frames.get_nowait()
        except queue.Empty:
            return None

    def stop(self) -> None:
        self.requestInterruption()
        with self._socket_lock:
            connection = self._socket
        if connection is not None:
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            connection.close()

    def run(self) -> None:
        connection: socket.socket | None = None
        failure: str | None = None
        try:
            connection = socket.create_connection((self.host, self.port), timeout=5)
            connection.settimeout(None)
            with self._socket_lock:
                self._socket = connection
            if self.isInterruptionRequested():
                return

            self.status_changed.emit(f"Bağlandı: {self.host}:{self.port}")
            frame_count = 0
            fps_started = time.monotonic()
            while not self.isInterruptionRequested():
                jpeg_data = receive_frame(connection)
                if jpeg_data is None:
                    raise ConnectionError("Gönderici bağlantıyı kapattı.")

                frame = cv2.imdecode(
                    np.frombuffer(jpeg_data, dtype=np.uint8),
                    cv2.IMREAD_COLOR,
                )
                if frame is None:
                    continue
                self._store_frame(frame)
                frame_count += 1

                elapsed = time.monotonic() - fps_started
                if elapsed >= 1:
                    self.fps_changed.emit(frame_count / elapsed)
                    frame_count = 0
                    fps_started = time.monotonic()
        except (OSError, ConnectionError, ValueError, cv2.error) as error:
            if not self.isInterruptionRequested():
                failure = str(error)
        finally:
            with self._socket_lock:
                self._socket = None
            if connection is not None:
                connection.close()
        if failure is not None:
            self.failed.emit(failure)
        else:
            self.status_changed.emit("Bağlantı kapatıldı.")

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
