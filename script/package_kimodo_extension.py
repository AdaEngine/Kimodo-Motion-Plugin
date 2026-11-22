"""Build a signed Kimodo package for Windows Ada Studio."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
from zipfile import ZIP_STORED, ZipFile


PAYLOAD = ("LICENSE", "UV-LICENSE-APACHE", "UV-LICENSE-MIT", "antlr4_python3_runtime-4.9.3-py3-none-any.whl", "kimodo-1.0.0-cp311-cp311-linux_x86_64.whl",
           "launch.sh", "pyproject.toml", "uv", "uv.lock", "worker.py")
VERSION = re.compile(r"(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2}")


def package(payload, destination, version, minimum_studio, private_key, openssl):
    if not VERSION.fullmatch(version) or not VERSION.fullmatch(minimum_studio):
        raise ValueError("Use three-component numeric release versions")
    files = []
    for name in PAYLOAD:
        path = payload / name
        if not path.is_file() or path.is_symlink() or not 0 < path.stat().st_size <= 128 * 1024 * 1024:
            raise ValueError(f"Missing or invalid package file: {name}")
        data = path.read_bytes()
        files.append((name, data))
    manifest = {
        "extensionID": "org.adaengine.kimodo", "platform": "windows-x64", "version": version,
        "minimumStudioVersion": minimum_studio, "protocolVersion": 1,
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
    parser.add_argument("--minimum-studio", required=True)
    parser.add_argument("--signing-key", required=True, type=Path)
    parser.add_argument("--openssl", default="openssl")
    args = parser.parse_args()
    package(args.payload, args.output, args.version, args.minimum_studio, args.signing_key, args.openssl)


if __name__ == "__main__":
    main()
