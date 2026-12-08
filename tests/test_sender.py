import socket
import unittest

from core.protocol import authenticate_with_pin, receive_frame
from core.sender import SenderServer


class SenderServerTests(unittest.TestCase):
    def test_streams_latest_published_frame(self):
        server = SenderServer(host="127.0.0.1", port=0, pin="012345")
        port = server.start()
        client = socket.create_connection(("127.0.0.1", port), timeout=2)
        client.settimeout(2)
        try:
            authenticate_with_pin(client, "012345")
            server.publish(b"\xff\xd8test-frame\xff\xd9")
            self.assertEqual(receive_frame(client), b"\xff\xd8test-frame\xff\xd9")
        finally:
            client.close()
            server.stop()

    def test_rejects_client_with_wrong_pin_before_streaming(self):
        server = SenderServer(host="127.0.0.1", port=0, pin="012345")
        port = server.start()
        client = socket.create_connection(("127.0.0.1", port), timeout=2)
        client.settimeout(2)
        try:
            server.publish(b"\xff\xd8test-frame\xff\xd9")
            with self.assertRaisesRegex(PermissionError, "PIN yanlış"):
                authenticate_with_pin(client, "543210")
            self.assertIsNone(receive_frame(client))
        finally:
            client.close()
            server.stop()


if __name__ == "__main__":
    unittest.main()
