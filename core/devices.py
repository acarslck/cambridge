"""Camera device enumeration for OpenCV-compatible cameras."""

import cv2
from cv2_enumerate_cameras import enumerate_cameras as enumerate_opencv_cameras


def list_cameras():
    """Return unique cameras visible through Windows Media Foundation/DirectShow."""
    devices = []
    seen = set()
    errors = []

    for backend in (cv2.CAP_MSMF, cv2.CAP_DSHOW):
        try:
            backend_devices = enumerate_opencv_cameras(backend)
        except (RuntimeError, cv2.error) as error:
            errors.append(str(error))
            continue

        for device in backend_devices:
            path = device.path.casefold() if device.path else ""
            identity = path.split("#{", 1)[0] or (
                f"{device.name}|{device.vid}|{device.pid}".casefold()
            )
            if identity in seen:
                continue
            seen.add(identity)
            devices.append(device)

    if not devices and errors:
        raise RuntimeError("Kamera listesi alınamadı: " + "; ".join(errors))
    return devices
