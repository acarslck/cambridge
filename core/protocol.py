"""Length-prefixed JPEG frame protocol used over TCP."""

import socket
import struct

MAX_FRAME_SIZE = 20 * 1024 * 1024
_HEADER = struct.Struct("!I")


def send_frame(connection: socket.socket, jpeg_data: bytes) -> None:
    if not jpeg_data or len(jpeg_data) > MAX_FRAME_SIZE:
        raise ValueError(f"JPEG kare boyutu geçersiz: {len(jpeg_data)} bayt.")
    connection.sendall(_HEADER.pack(len(jpeg_data)) + jpeg_data)


def receive_frame(connection: socket.socket) -> bytes | None:
    """Read one frame; return None only when the peer closes between frames."""
    header = _receive_exactly(connection, _HEADER.size, allow_clean_eof=True)
    if header is None:
        return None

    (frame_size,) = _HEADER.unpack(header)
    if frame_size == 0 or frame_size > MAX_FRAME_SIZE:
        raise ValueError(f"Geçersiz kare uzunluğu: {frame_size} bayt.")
    return _receive_exactly(connection, frame_size)


def _receive_exactly(
    connection: socket.socket,
    size: int,
    allow_clean_eof: bool = False,
) -> bytes | None:
    chunks = bytearray()
    while len(chunks) < size:
        chunk = connection.recv(size - len(chunks))
        if not chunk:
            if allow_clean_eof and not chunks:
                return None
            raise ConnectionError("TCP bağlantısı kare tamamlanmadan kapandı.")
        chunks.extend(chunk)
    return bytes(chunks)
