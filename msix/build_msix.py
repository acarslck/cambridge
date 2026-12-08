"""Build an unsigned Microsoft Store MSIX package from the release executable."""

import argparse
import os
import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageOps


ROOT = Path(__file__).resolve().parents[1]
SOURCE_ICON = ROOT / "assests" / "images" / "camBridge.ico"
MANIFEST_TEMPLATE = ROOT / "msix" / "AppxManifest.xml"
STAGING_DIR = ROOT / "build" / "msix"
OUTPUT_DIR = ROOT / "msix" / "output"
VERSION_PATTERN = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")


def parse_version(value: str) -> str:
    match = VERSION_PATTERN.fullmatch(value)
    if match is None:
        raise ValueError("Sürüm v1.2.3 biçiminde olmalı.")
    components = tuple(int(component) for component in match.groups())
    if any(component > 65535 for component in components):
        raise ValueError("MSIX sürüm bileşenleri 65535 değerini aşamaz.")
    return ".".join(str(component) for component in components) + ".0"


def find_makeappx() -> Path:
    executable = shutil.which("makeappx.exe")
    if executable:
        return Path(executable)

    program_files = Path(
        os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    )
    sdk_bin = program_files / "Windows Kits" / "10" / "bin"
    candidates = list(sdk_bin.glob("*/x64/makeappx.exe"))
    if not candidates:
        raise FileNotFoundError(
            "Windows SDK MakeAppx.exe bulunamadı. MSIX yalnızca Windows SDK "
            "yüklü Windows ortamında oluşturulabilir."
        )

    def sdk_version(path: Path) -> tuple[int, ...]:
        try:
            return tuple(int(part) for part in path.parent.parent.name.split("."))
        except ValueError:
            return (0,)

    return max(candidates, key=sdk_version)


def write_logo_assets(asset_dir: Path) -> None:
    with Image.open(SOURCE_ICON) as source:
        icon = source.convert("RGBA")

    for size, name in (
        (50, "StoreLogo.png"),
        (44, "Square44x44Logo.png"),
        (150, "Square150x150Logo.png"),
    ):
        resized = ImageOps.contain(
            icon,
            (size, size),
            method=Image.Resampling.LANCZOS,
        )
        canvas = Image.new("RGBA", (size, size), (255, 255, 255, 255))
        canvas.alpha_composite(
            resized,
            ((size - resized.width) // 2, (size - resized.height) // 2),
        )
        canvas.save(asset_dir / name, format="PNG")


def build(version: str, output_path: Path | None = None) -> Path:
    package_version = parse_version(version)
    executable = ROOT / "dist" / "CamBridge.exe"
    if not executable.is_file():
        raise FileNotFoundError(
            f"{executable} bulunamadı. Önce PyInstaller derlemesini çalıştırın."
        )

    if STAGING_DIR.exists():
        shutil.rmtree(STAGING_DIR)
    asset_dir = STAGING_DIR / "Assets"
    asset_dir.mkdir(parents=True)

    shutil.copy2(executable, STAGING_DIR / executable.name)
    write_logo_assets(asset_dir)
    manifest = MANIFEST_TEMPLATE.read_text(encoding="utf-8")
    (STAGING_DIR / "AppxManifest.xml").write_text(
        manifest.replace("__VERSION__", package_version),
        encoding="utf-8",
    )

    if output_path is None:
        version_name = ".".join(package_version.split(".")[:3])
        output_path = OUTPUT_DIR / f"CamBridge-v{version_name}.msix"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            str(find_makeappx()),
            "pack",
            "/d",
            str(STAGING_DIR),
            "/p",
            str(output_path),
            "/o",
        ],
        check=True,
    )
    return output_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True, help="Release tag, e.g. v1.2.3")
    parser.add_argument(
        "--output",
        type=Path,
        help="Output file path (defaults to msix/output/CamBridge-vX.Y.Z.msix)",
    )
    args = parser.parse_args()
    try:
        output = build(args.version, args.output)
    except (FileNotFoundError, OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"[Hata] {error}\n")
    print(f"MSIX paketi oluşturuldu: {output}")
    print("Paket imzalanmadı; Microsoft Store imzalaması için Partner Center'a yükleyin.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
