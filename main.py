"""CamBridge desktop and command-line application."""

import argparse
import getpass
import sys

import cv2

from core.camera import Camera, correct_camera_orientation
from core.protocol import generate_pin
from core.receiver import run_receiver
from core.sender import SenderServer
from utils.network import local_ip


def _window_is_visible(window_name: str) -> bool:
    try:
        return cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) >= 1
    except cv2.error:
        return False


def run_sender(args: argparse.Namespace) -> None:
    camera = Camera(
        camera_index=args.camera,
        width=args.width,
        height=args.height,
        fps=args.fps,
    )
    pin = generate_pin()
    server = SenderServer(host=args.bind, port=args.port, pin=pin)
    camera_started = False
    server_started = False

    try:
        camera.start()
        camera_started = True
        port = server.start()
        server_started = True
        print(
            "Windows Güvenlik Duvarı izin sorarsa yalnızca Özel ağlar için "
            "erişim verin."
        )
        print(
            f"Yayın başladı: {local_ip()}:{port} "
            f"(kamera {args.camera}, {camera.width}x{camera.height}, "
            f"hedef {args.fps} FPS)"
        )
        print(f"Alıcıya girilecek PIN: {pin}")
        print("Önizleme penceresini X, q veya Esc ile kapatıp yayını durdurabilirsiniz.")

        window_name = "CamBridge - Gonderici Onizleme"
        window_opened = False
        while True:
            if window_opened and not _window_is_visible(window_name):
                break
            frame = camera.read(timeout=1)
            if frame is None:
                continue
            frame = correct_camera_orientation(frame)

            ok, encoded = cv2.imencode(
                ".jpg",
                frame,
                [cv2.IMWRITE_JPEG_QUALITY, args.quality],
            )
            if not ok:
                raise RuntimeError("Kare JPEG olarak kodlanamadı.")

            server.publish(encoded.tobytes())
            cv2.imshow(window_name, frame)
            window_opened = True
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
    finally:
        if server_started:
            server.stop()
        if camera_started:
            camera.stop()
        cv2.destroyAllWindows()
        if server_started:
            print("Yayın durduruldu.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Aynı yerel ağda TCP üzerinden kamera görüntüsü aktarır."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    sender = commands.add_parser("send", help="Kamerayı ağda yayınla")
    sender.add_argument("--camera", type=int, default=0, help="Kamera indeksi (varsayılan: 0)")
    sender.add_argument("--bind", default="0.0.0.0", help="Dinleme adresi")
    sender.add_argument("--port", type=int, default=5000, help="TCP portu (varsayılan: 5000)")
    sender.add_argument("--width", type=int, default=1280, help="Kare genişliği")
    sender.add_argument("--height", type=int, default=720, help="Kare yüksekliği")
    sender.add_argument(
        "--fps",
        type=int,
        default=30,
        help="Kamera hedef FPS değeri (varsayılan: 30; 60 da kullanılabilir)",
    )
    sender.add_argument(
        "--quality",
        type=int,
        default=80,
        choices=range(50, 96),
        metavar="50-95",
        help="JPEG kalitesi (varsayılan: 80)",
    )

    receiver = commands.add_parser("receive", help="Bir göndericiye bağlan")
    receiver.add_argument("host", help="Gönderici bilgisayarın yerel IP adresi")
    receiver.add_argument("--port", type=int, default=5000, help="TCP portu (varsayılan: 5000)")
    return parser


def main() -> int:
    if len(sys.argv) == 1:
        from ui.main_window import run_app

        return run_app()

    parser = build_parser()
    args = parser.parse_args()
    try:
        if args.command == "send":
            run_sender(args)
        else:
            pin = getpass.getpass("Göndericide görünen 6 haneli PIN: ")
            run_receiver(args.host, args.port, pin)
    except (OSError, RuntimeError, ConnectionError, ValueError, cv2.error) as error:
        print(f"Hata: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nKullanıcı tarafından durduruldu.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
