import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from zipfile import ZipFile

from package_kimodo_extension import COMMON_PAYLOAD, PLATFORMS, package


OPENSSL = shutil.which("openssl") or str(Path("C:/Program Files/Git/usr/bin/openssl.exe"))
TOOL = Path(__file__).resolve().parents[1] / "Tools" / "Kimodo"


class KimodoPackageTests(unittest.TestCase):
    def test_release_manifest_authenticates_each_file(self):
        for platform, binaries in PLATFORMS.items():
            with self.subTest(platform=platform):
                self.check_signed_release(platform, binaries)

    def check_signed_release(self, platform, binaries):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            payload = COMMON_PAYLOAD + binaries
            for name in payload:
                if name in ("Kimodo.ada", "Panel.ui"):
                    shutil.copyfile(TOOL / name, root / name)
                else:
                    (root / name).write_bytes(name.encode())
            key = root / "test-key.pem"
            subprocess.run([OPENSSL, "genpkey", "-algorithm", "ED25519", "-out", str(key)], check=True)
            archive_path = root / "extension.zip"
            package(root, archive_path, "0.1.0", "0.4.0", key, OPENSSL, platform=platform)

            with ZipFile(archive_path) as archive:
                manifest = archive.read("manifest.json")
                (root / "manifest.json").write_bytes(manifest)
                (root / "signature").write_bytes(archive.read("manifest.sig"))
                metadata = json.loads(manifest)
                self.assertEqual(metadata["minimumStudioVersion"], "0.4.0")
                self.assertEqual(metadata.get("entryPoint"), "Kimodo.ada")
                self.assertEqual(metadata.get("transport"), "native")
                self.assertEqual(metadata["platform"], platform)
                self.assertEqual(metadata["protocolVersion"], 4)
                self.assertEqual(metadata["capability"], "animation.generate")
                self.assertEqual(len(metadata["publisherKey"]), 44)
                self.assertEqual(metadata["worker"], binaries[0])
                self.assertNotIn("distribution", metadata)
                self.assertIn("Panel.ui", metadata["files"])
                self.assertIn("retarget.py", metadata["files"])
                self.assertNotIn("panel", metadata)
                # The native extension declares menu placement and localization in the signed tool.
                tool = archive.read(metadata["entryPoint"]).decode("utf-8")
                self.assertIn(f'id: "{metadata["extensionID"]}"', tool)
                self.assertRegex(tool, r'placement:\s*"menuBar"')
                self.assertRegex(tool, r'icon:\s*"animation"')
                self.assertRegex(tool, r'context:\s*"asset\.model3D"')
                self.assertIn('ui: "Panel.ui"', tool)
                self.assertIn('tr("Generate", "Создать")', tool)
                self.assertIn('binding: generateLabel', archive.read("Panel.ui").decode("utf-8"))
                self.assertEqual(set(metadata["files"]), set(payload))
                for name, digest in metadata["files"].items():
                    self.assertEqual(hashlib.sha256(archive.read(name)).hexdigest(), digest)

            verify = [OPENSSL, "pkeyutl", "-verify", "-rawin", "-inkey", str(key),
                      "-in", str(root / "manifest.json"), "-sigfile", str(root / "signature")]
            self.assertEqual(subprocess.run(verify, capture_output=True).returncode, 0)
            (root / "manifest.json").write_bytes(manifest.replace(b"0.4.0", b"0.3.0"))
            self.assertNotEqual(subprocess.run(verify, capture_output=True).returncode, 0)


if __name__ == "__main__":
    unittest.main()
