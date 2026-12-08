"""TCP JPEG receiver with a simple OpenCV display window."""

import queue
import socket
import threading

import cv2
import numpy as np

from core.protocol import authenticate_with_pin, receive_frame


def _window_is_visible(window_name: str) -> bool:
    try:
        return cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) >= 1
    except cv2.error:
        return False


def run_receiver(host: str, port: int, pin: str) -> None:
    try:
        connection = socket.create_connection((host, port), timeout=5)
    except (socket.timeout, TimeoutError):
        raise ConnectionError(
            "Yayın bulunamadı veya kapalı. Göndericinin açık, IP adresinin "
            "doğru ve portun aynı olduğunu kontrol edin."
        )
    except ConnectionRefusedError:
        raise ConnectionError(
            "Yayın bulunamadı veya kapalı. Göndericinin açık, IP adresinin "
            "doğru ve portun aynı olduğunu kontrol edin."
        )
    try:
        authenticate_with_pin(connection, pin)
    except (ConnectionError, OSError, ValueError):
        connection.close()
        raise
    connection.settimeout(None)
    print(f"{host}:{port} adresine bağlandı. Pencereyi X, q veya Esc ile kapatabilirsiniz.")

    frames: queue.Queue[np.ndarray] = queue.Queue(maxsize=1)
    stop_event = threading.Event()
    done_event = threading.Event()
    errors: list[Exception] = []

    def receive_loop() -> None:
        try:
            while not stop_event.is_set():
                jpeg_data = receive_frame(connection)
                if jpeg_data is None:
                    raise ConnectionError("Gönderici yayını durdurdu.")

                frame = cv2.imdecode(
                    np.frombuffer(jpeg_data, dtype=np.uint8),
                    cv2.IMREAD_COLOR,
                )
                if frame is None:
                    print("Geçersiz JPEG kare alındı; kare atlandı.")
                    continue

                if frames.full():
                    try:
                        frames.get_nowait()
                    except queue.Empty:
                        pass
                try:
                    frames.put_nowait(frame)
                except queue.Full:
                    pass
        except (ConnectionError, OSError, ValueError, cv2.error) as error:
            if not stop_event.is_set():
                errors.append(error)
        finally:
            done_event.set()

    network_thread = threading.Thread(
        target=receive_loop,
        name="tcp-receiver",
        daemon=True,
    )
    network_thread.start()
    window_name = "CamBridge - Alici"
    window_opened = False
    try:
        while not done_event.is_set():
            if window_opened and not _window_is_visible(window_name):
                break
            try:
                frame = frames.get_nowait()
            except queue.Empty:
                frame = None
            if frame is not None:
                cv2.imshow(window_name, frame)
                window_opened = True
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
    finally:
        stop_event.set()
        try:
            connection.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        connection.close()
        network_thread.join(timeout=3)
        cv2.destroyAllWindows()

    if errors:
        raise ConnectionError(f"Alıcı bağlantısı kesildi: {errors[0]}") from errors[0]
