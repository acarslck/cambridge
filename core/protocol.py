"""PIN authentication and length-prefixed JPEG frames over TCP."""

import hashlib
import hmac
import secrets
import socket
import struct

MAX_FRAME_SIZE = 20 * 1024 * 1024
_HEADER = struct.Struct("!I")
_PIN_LENGTH = 6
_AUTH_CHALLENGE_SIZE = 32
_AUTH_ACCEPTED = b"\x01"
_AUTH_REJECTED = b"\x00"


def generate_pin() -> str:
    return f"{secrets.randbelow(10**_PIN_LENGTH):0{_PIN_LENGTH}d}"


def validate_pin(pin: str) -> None:
    if len(pin) != _PIN_LENGTH or not pin.isascii() or not pin.isdigit():
        raise ValueError("PIN 6 haneli olmalı.")


def verify_receiver_pin(connection: socket.socket, pin: str) -> bool:
    validate_pin(pin)
    challenge = secrets.token_bytes(_AUTH_CHALLENGE_SIZE)
    connection.sendall(challenge)

    response = _receive_exactly(connection, hashlib.sha256().digest_size)
    assert response is not None
    expected = hmac.new(pin.encode("ascii"), challenge, hashlib.sha256).digest()
    accepted = hmac.compare_digest(response, expected)
    connection.sendall(_AUTH_ACCEPTED if accepted else _AUTH_REJECTED)
    return accepted


def authenticate_with_pin(connection: socket.socket, pin: str) -> None:
    validate_pin(pin)
    challenge = _receive_exactly(connection, _AUTH_CHALLENGE_SIZE)
    assert challenge is not None
    response = hmac.new(pin.encode("ascii"), challenge, hashlib.sha256).digest()
    connection.sendall(response)

    result = _receive_exactly(connection, 1)
    if result != _AUTH_ACCEPTED:
        raise PermissionError("PIN yanlış. Göndericide gösterilen PIN'i kontrol edin.")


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
