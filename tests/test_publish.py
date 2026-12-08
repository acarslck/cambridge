import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image

from publish import build_local_msix, generate_release_notes, next_version, parse_tag
from msix.build_msix import parse_version, write_logo_assets


class ReleaseVersionTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "MSIX is Windows-only")
    def test_local_msix_build_command_saves_versioned_file_in_project(self):
        with patch("publish.subprocess.run") as run:
            output_path = build_local_msix("v1.2.3")

        self.assertEqual(
            output_path,
            Path(__file__).resolve().parents[1]
            / "msix"
            / "output"
            / "CamBridge-v1.2.3.msix",
        )
        self.assertEqual(run.call_count, 2)
        self.assertIn("--version", run.call_args.args[0])
        self.assertIn("--output", run.call_args.args[0])

    def test_parse_tag_rejects_non_release_tags(self):
        self.assertEqual(parse_tag("v1.2.3"), (1, 2, 3))
        self.assertIsNone(parse_tag("release-1.2.3"))

    def test_next_version_resets_lower_components(self):
        self.assertEqual(next_version((1, 4, 9), "minor"), (1, 5, 0))
        self.assertEqual(next_version((1, 4, 9), "major"), (2, 0, 0))
        self.assertEqual(next_version((1, 4, 9), "patch"), (1, 4, 10))

    def test_notes_deduplicate_commit_and_path_highlights(self):
        title, highlights = generate_release_notes(
            "patch",
            ["feat: add camera support", "feat(ui): improve selection"],
            ["ui/main_window.py", "ui/workers.py"],
        )
        self.assertEqual(title, "Hata Düzeltmeleri ve İyileştirmeler")
        self.assertEqual(
            highlights,
            ["Yeni özellikler eklendi.", "Arayüz ve kullanım deneyimi iyileştirildi."],
        )


class MsixVersionTests(unittest.TestCase):
    def test_manifest_orders_restricted_capability_before_device_capability(self):
        manifest_path = Path(__file__).parents[1] / "msix" / "AppxManifest.xml"
        root = ET.parse(manifest_path).getroot()
        namespace = "{http://schemas.microsoft.com/appx/manifest/foundation/windows10}"
        capabilities = root.find(f"{namespace}Capabilities")

        self.assertIsNotNone(capabilities)
        self.assertEqual(
            [element.attrib["Name"] for element in capabilities],
            ["runFullTrust", "webcam"],
        )

    def test_store_version_is_four_part_and_validated(self):
        self.assertEqual(parse_version("v1.2.3"), "1.2.3.0")
        with self.assertRaises(ValueError):
            parse_version("1.2")
        with self.assertRaises(ValueError):
            parse_version("65536.0.0")

    def test_manifest_logos_are_generated_at_required_sizes(self):
        with TemporaryDirectory() as directory:
            asset_dir = Path(directory)
            write_logo_assets(asset_dir)

            for name, size in (
                ("StoreLogo.png", 50),
                ("Square44x44Logo.png", 44),
                ("Square150x150Logo.png", 150),
            ):
                with Image.open(asset_dir / name) as logo:
                    self.assertEqual(logo.size, (size, size))


if __name__ == "__main__":
    unittest.main()
