"""Background workers used by the PySide6 interface."""

import queue
import socket
import threading
import time

import cv2
import numpy as np
from PySide6.QtCore import QThread, Signal

from core.camera import (
    MIN_60_FPS,
    Camera,
    correct_camera_orientation,
    detect_camera_fps,
)
from core.devices import list_cameras
from core.protocol import authenticate_with_pin, generate_pin, receive_frame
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


class CameraFpsWorker(QThread):
    fps_found = Signal(int)
    failed = Signal(str)

    def __init__(
        self,
        camera_index: int,
        width: int,
        height: int,
        backend: int,
        camera_name: str,
    ) -> None:
        super().__init__()
        self.camera_index = camera_index
        self.width = width
        self.height = height
        self.backend = backend
        self.camera_name = camera_name

    def run(self) -> None:
        try:
            fps = detect_camera_fps(
                self.camera_index,
                self.width,
                self.height,
                self.backend,
                self.camera_name,
            )
        except (OSError, RuntimeError, cv2.error) as error:
            self.failed.emit(str(error))
        else:
            self.fps_found.emit(fps)


class SenderWorker(QThread):
    status_changed = Signal(str)
    receiver_status_changed = Signal(str)
    failed = Signal(str)
    pin_changed = Signal(str)
    resolution_changed = Signal(int, int)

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

    def _create_camera(self, width: int, height: int) -> Camera:
        return Camera(
            camera_index=self.camera_index,
            width=width,
            height=height,
            fps=self.fps,
            backend=self.camera_backend,
            camera_name=self.camera_name,
        )

    def run(self) -> None:
        camera = self._create_camera(self.width, self.height)
        pin = generate_pin()
        server = SenderServer(
            port=self.port,
            pin=pin,
            on_client_status=self.receiver_status_changed.emit,
        )
        camera_started = False
        server_started = False
        failure: str | None = None
        try:
            camera.start()
            camera_started = True
            resolution_note = ""
            if (camera.width, camera.height) != (self.width, self.height):
                self.resolution_changed.emit(camera.width, camera.height)
                resolution_note = " (60 FPS için kamera 480p'ye geçirildi)"
            port = server.start()
            server_started = True
            self.pin_changed.emit(pin)
            self.status_changed.emit(
                f"Yayın açık: {local_ip()}:{port}{resolution_note}"
            )

            fps_window_started = time.monotonic()
            fps_window_frames = 0
            while not self.isInterruptionRequested():
                frame = camera.read(timeout=0.5)
                if frame is None:
                    continue
                frame = correct_camera_orientation(frame)
                ok, encoded = cv2.imencode(
                    ".jpg",
                    frame,
                    [cv2.IMWRITE_JPEG_QUALITY, self.quality],
                )
                if not ok:
                    raise RuntimeError("Kare JPEG olarak kodlanamadı.")
                server.publish(encoded.tobytes())
                self._store_frame(frame)
                fps_window_frames += 1

                elapsed = time.monotonic() - fps_window_started
                if self.fps == 60 and elapsed >= 1:
                    sent_fps = fps_window_frames / elapsed
                    fps_window_started = time.monotonic()
                    fps_window_frames = 0
                    if sent_fps < MIN_60_FPS:
                        if (camera.width, camera.height) == (640, 480):
                            raise RuntimeError(
                                "Kamera veya bilgisayar 480p çözünürlükte de "
                                f"60 FPS sağlayamadı (ölçülen: {sent_fps:.0f} FPS)."
                            )

                        camera.stop()
                        camera_started = False
                        camera = self._create_camera(640, 480)
                        camera.start()
                        camera_started = True
                        fps_window_started = time.monotonic()
                        fps_window_frames = 0
                        self.resolution_changed.emit(camera.width, camera.height)
                        resolution_note = " (60 FPS için kamera 480p'ye geçirildi)"
                        self.status_changed.emit(
                            f"Yayın açık: {local_ip()}:{port}{resolution_note}"
                        )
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

    def __init__(self, host: str, port: int, pin: str) -> None:
        super().__init__()
        self.host = host
        self.port = port
        self.pin = pin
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
        stage = "connecting"
        try:
            connection = socket.create_connection((self.host, self.port), timeout=5)
            authenticate_with_pin(connection, self.pin)
            connection.settimeout(None)
            with self._socket_lock:
                self._socket = connection
            if self.isInterruptionRequested():
                return

            stage = "receiving"
            self.status_changed.emit(f"Bağlandı: {self.host}:{self.port}")
            frame_count = 0
            fps_started = time.monotonic()
            while not self.isInterruptionRequested():
                jpeg_data = receive_frame(connection)
                if jpeg_data is None:
                    raise ConnectionError("Gönderici yayını durdurdu.")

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
        except (socket.timeout, TimeoutError):
            if not self.isInterruptionRequested():
                if stage == "connecting":
                    failure = (
                        "Yayın bulunamadı veya kapalı. "
                        "Göndericinin açık, IP adresinin doğru "
                        "ve portun aynı olduğunu kontrol edin."
                    )
                else:
                    failure = "Gönderici yayını durdurdu."
        except ConnectionRefusedError:
            if not self.isInterruptionRequested():
                failure = (
                    "Yayın bulunamadı veya kapalı. "
                    "Göndericinin açık, IP adresinin doğru "
                    "ve portun aynı olduğunu kontrol edin."
                )
        except (OSError, ConnectionError, ValueError, cv2.error) as error:
            if not self.isInterruptionRequested():
                message = str(error)
                if "peer closed" in message.lower():
                    failure = "Gönderici yayını durdurdu."
                else:
                    failure = message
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
