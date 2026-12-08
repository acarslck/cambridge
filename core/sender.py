"""TCP server that publishes the latest JPEG camera frame to clients."""

import socket
import threading
from collections.abc import Callable

from core.protocol import send_frame, validate_pin, verify_receiver_pin


class SenderServer:
    def __init__(
        self,
        host: str = "0.0.0.0",
        port: int = 5000,
        *,
        pin: str,
        on_client_status: Callable[[str], None] | None = None,
    ) -> None:
        validate_pin(pin)
        self.host = host
        self.port = port
        self.pin = pin
        self.on_client_status = on_client_status
        self._stop_event = threading.Event()
        self._condition = threading.Condition()
        self._latest_frame: bytes | None = None
        self._sequence = 0
        self._clients: set[socket.socket] = set()
        self._clients_lock = threading.Lock()
        self._listener: socket.socket | None = None
        self._thread = threading.Thread(
            target=self._accept_loop,
            name="tcp-listener",
            daemon=True,
        )

    def start(self) -> int:
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind((self.host, self.port))
            listener.listen()
            listener.settimeout(1.0)
        except OSError:
            listener.close()
            raise
        self._listener = listener
        self.port = listener.getsockname()[1]
        self._thread.start()
        return self.port

    def publish(self, jpeg_data: bytes) -> None:
        with self._condition:
            self._latest_frame = jpeg_data
            self._sequence += 1
            self._condition.notify_all()

    def stop(self) -> None:
        self._stop_event.set()
        with self._condition:
            self._condition.notify_all()
        if self._listener is not None:
            self._listener.close()
        with self._clients_lock:
            for connection in tuple(self._clients):
                connection.close()
        if self._thread.is_alive():
            self._thread.join(timeout=3)

    def _accept_loop(self) -> None:
        assert self._listener is not None
        while not self._stop_event.is_set():
            try:
                connection, address = self._listener.accept()
            except socket.timeout:
                continue
            except OSError:
                if self._stop_event.is_set():
                    break
                raise

            print(f"Alıcı bağlandı: {address[0]}:{address[1]}")
            with self._clients_lock:
                self._clients.add(connection)
            threading.Thread(
                target=self._stream_client,
                args=(connection, address),
                name=f"tcp-client-{address[0]}",
                daemon=True,
            ).start()

    def _stream_client(
        self,
        connection: socket.socket,
        address: tuple[str, int],
    ) -> None:
        last_sequence = 0
        authenticated = False
        try:
            connection.settimeout(5)
            if not verify_receiver_pin(connection, self.pin):
                raise PermissionError("Alıcı için girilen PIN yanlış.")
            connection.settimeout(None)
            authenticated = True
            if self.on_client_status is not None:
                self.on_client_status(
                    f"Alıcı bağlandı: {address[0]}:{address[1]}"
                )

            while not self._stop_event.is_set():
                with self._condition:
                    self._condition.wait_for(
                        lambda: self._stop_event.is_set()
                        or self._sequence != last_sequence,
                        timeout=1.0,
                    )
                    if self._stop_event.is_set():
                        break
                    frame = self._latest_frame
                    last_sequence = self._sequence

                if frame is not None:
                    send_frame(connection, frame)
        except (ConnectionError, OSError, ValueError) as error:
            if not self._stop_event.is_set():
                print(f"Alıcı bağlantısı kapandı ({address[0]}): {error}")
        finally:
            if authenticated and self.on_client_status is not None:
                self.on_client_status(
                    f"Alıcı bağlantısı kesildi: {address[0]}:{address[1]}"
                )
            with self._clients_lock:
                self._clients.discard(connection)
            connection.close()
