import socket
import struct
import threading
import unittest

from core.protocol import MAX_FRAME_SIZE, receive_frame, send_frame


class FrameProtocolTests(unittest.TestCase):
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
