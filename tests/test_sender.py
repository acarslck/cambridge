import socket
import threading
import unittest

from core.protocol import authenticate_with_pin, receive_frame
from core.sender import SenderServer


class SenderServerTests(unittest.TestCase):
    def test_reports_authenticated_receiver_connection_and_disconnect(self):
        events = []
        connected = threading.Event()
        disconnected = threading.Event()

        def on_client_status(message):
            events.append(message)
            if message.startswith("Alıcı bağlandı:"):
                connected.set()
            elif message.startswith("Alıcı bağlantısı kesildi:"):
                disconnected.set()

        server = SenderServer(
            host="127.0.0.1",
            port=0,
            pin="012345",
            on_client_status=on_client_status,
        )
        port = server.start()
        client = socket.create_connection(("127.0.0.1", port), timeout=2)
        client.settimeout(2)
        try:
            authenticate_with_pin(client, "012345")
            self.assertTrue(connected.wait(2))
            self.assertRegex(events[0], r"^Alıcı bağlandı: 127\.0\.0\.1:\d+$")

            client.close()
            server.publish(b"\xff\xd8test-frame\xff\xd9")
            self.assertTrue(disconnected.wait(2))
            self.assertRegex(events[1], r"^Alıcı bağlantısı kesildi: 127\.0\.0\.1:\d+$")
        finally:
            client.close()
            server.stop()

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
