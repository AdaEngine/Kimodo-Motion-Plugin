"""Build a signed native Kimodo package for Ada Studio."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
from zipfile import ZIP_STORED, ZipFile


COMMON_PAYLOAD = ("Kimodo.ada", "Panel.ui", "LICENSE", "UV-LICENSE-APACHE", "UV-LICENSE-MIT",
                  "antlr4_python3_runtime-4.9.3-py3-none-any.whl", "pyproject.toml", "retarget.py", "uv.lock", "worker.py")
PLATFORMS = {
    "windows-x64": ("launch.exe", "uv.exe", "kimodo-1.0.0-cp312-cp312-win_amd64.whl"),
    "linux-x64": ("launch", "uv", "kimodo-1.0.0-cp312-cp312-linux_x86_64.whl"),
}
VERSION = re.compile(r"(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2}")
ED25519_PUBLIC_KEY_HEADER = bytes.fromhex("302a300506032b6570032100")


def package(payload, destination, version, minimum_studio, private_key, openssl, *, platform):
    if not VERSION.fullmatch(version) or not VERSION.fullmatch(minimum_studio):
        raise ValueError("Use three-component numeric release versions")
    worker, uv, wheel = PLATFORMS[platform]
    files = []
    for name in COMMON_PAYLOAD + (worker, uv, wheel):
        path = payload / name
        if not path.is_file() or path.is_symlink() or not 0 < path.stat().st_size <= 128 * 1024 * 1024:
            raise ValueError(f"Missing or invalid package file: {name}")
        data = path.read_bytes()
        files.append((name, data))
    public_key = subprocess.run(
        [openssl, "pkey", "-in", str(private_key), "-pubout", "-outform", "DER"], check=True, capture_output=True,
    ).stdout
    if not public_key.startswith(ED25519_PUBLIC_KEY_HEADER) or len(public_key) != len(ED25519_PUBLIC_KEY_HEADER) + 32:
        raise ValueError("Expected an Ed25519 signing key")
    manifest = {
        "extensionID": "org.adaengine.kimodo", "platform": platform, "version": version,
        "minimumStudioVersion": minimum_studio, "protocolVersion": 4,
        "entryPoint": "Kimodo.ada", "worker": worker, "transport": "native",
        "capability": "animation.generate", "publisherKey": base64.b64encode(public_key[-32:]).decode("ascii"),
        "files": {name: hashlib.sha256(data).hexdigest() for name, data in files},
    }
    manifest_bytes = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
    if sum(len(data) for _, data in files) > 127 * 1024 * 1024:
        raise ValueError("The combined payload exceeds Studio's package limit")
    with tempfile.TemporaryDirectory() as temporary:
        manifest_path = Path(temporary) / "manifest.json"
        manifest_path.write_bytes(manifest_bytes)
        signature = subprocess.run(
            [openssl, "pkeyutl", "-sign", "-rawin", "-inkey", str(private_key), "-in", str(manifest_path)],
            check=True, capture_output=True,
        ).stdout
    if len(signature) != 64:
        raise ValueError("Expected an Ed25519 signing key")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(destination, mode="x", compression=ZIP_STORED, allowZip64=False) as archive:
        archive.writestr("manifest.json", manifest_bytes)
        archive.writestr("manifest.sig", signature)
        for name, data in files:
            archive.writestr(name, data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--payload", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--platform", required=True, choices=PLATFORMS)
    parser.add_argument("--minimum-studio", required=True)
    parser.add_argument("--signing-key", required=True, type=Path)
    parser.add_argument("--openssl", default="openssl")
    args = parser.parse_args()
    package(args.payload, args.output, args.version, args.minimum_studio, args.signing_key, args.openssl, platform=args.platform)


if __name__ == "__main__":
    main()
