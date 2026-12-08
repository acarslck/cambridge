import socket
import struct
import threading
import unittest

from core.protocol import (
    MAX_FRAME_SIZE,
    authenticate_with_pin,
    generate_pin,
    receive_frame,
    send_frame,
    validate_pin,
    verify_receiver_pin,
)


class FrameProtocolTests(unittest.TestCase):
    def test_generated_pin_is_six_ascii_digits(self):
        pin = generate_pin()

        self.assertEqual(len(pin), 6)
        self.assertTrue(pin.isascii())
        self.assertTrue(pin.isdigit())

    def test_pin_authentication_accepts_matching_pin(self):
        sender, receiver = socket.socketpair()
        results = []
        verifier = threading.Thread(
            target=lambda: results.append(verify_receiver_pin(sender, "012345"))
        )
        verifier.start()

        authenticate_with_pin(receiver, "012345")
        verifier.join(timeout=1)

        self.assertEqual(results, [True])
        sender.close()
        receiver.close()

    def test_pin_authentication_rejects_wrong_pin(self):
        sender, receiver = socket.socketpair()
        results = []
        verifier = threading.Thread(
            target=lambda: results.append(verify_receiver_pin(sender, "012345"))
        )
        verifier.start()

        with self.assertRaisesRegex(PermissionError, "PIN yanlış"):
            authenticate_with_pin(receiver, "543210")
        verifier.join(timeout=1)

        self.assertEqual(results, [False])
        sender.close()
        receiver.close()

    def test_pin_must_contain_six_ascii_digits(self):
        for pin in ("12345", "1234567", "１２３４５６", "abc123"):
            with self.subTest(pin=pin), self.assertRaises(ValueError):
                validate_pin(pin)

    def test_round_trip_and_clean_eof(self):
        sender, receiver = socket.socketpair()
        payload = b"\xff\xd8sample-jpeg\xff\xd9"

        writer = threading.Thread(target=send_frame, args=(sender, payload))
        writer.start()
        self.assertEqual(receive_frame(receiver), payload)
        writer.join(timeout=1)

        sender.close()
        self.assertIsNone(receive_frame(receiver))
        receiver.close()

    def test_rejects_invalid_frame_lengths(self):
        sender, receiver = socket.socketpair()
        sender.sendall(struct.pack("!I", MAX_FRAME_SIZE + 1))
        with self.assertRaises(ValueError):
            receive_frame(receiver)
        sender.close()
        receiver.close()

    def test_rejects_partial_frame(self):
        sender, receiver = socket.socketpair()
        sender.sendall(struct.pack("!I", 4) + b"ab")
        sender.close()
        with self.assertRaises(ConnectionError):
            receive_frame(receiver)
        receiver.close()


if __name__ == "__main__":
    unittest.main()
