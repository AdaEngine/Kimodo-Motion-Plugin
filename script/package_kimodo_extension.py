"""Build a signed Kimodo package for Windows Ada Studio."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
from zipfile import ZIP_STORED, ZipFile


PAYLOAD = ("LICENSE", "UV-LICENSE-APACHE", "UV-LICENSE-MIT", "antlr4_python3_runtime-4.9.3-py3-none-any.whl", "kimodo-1.0.0-cp311-cp311-linux_x86_64.whl",
           "launch.sh", "pyproject.toml", "retarget.py", "uv", "uv.lock", "worker.py")
VERSION = re.compile(r"(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2}")
ED25519_PUBLIC_KEY_HEADER = bytes.fromhex("302a300506032b6570032100")


def localized(en, ru):
    return {"en": en, "ru": ru}


PANEL = {
    "title": localized("Kimodo", "Kimodo"),
    "clipName": localized("Generated motion", "Созданное движение"),
    "descriptionLabel": localized("Describe the movement", "Опишите движение"),
    "descriptionPlaceholder": localized("Takes two steps forward and waves", "Делает два шага вперёд и машет рукой"),
    "duration": {"minimum": 1, "maximum": 10, "initial": 4},
    "messages": {
        "generating": localized("Generating movement…", "Создаём движение…"),
        "modelAccessRequired": localized("Get access to Llama 3 on Hugging Face and sign in from Ubuntu, then retry.",
                                         "Получите доступ к Llama 3 на Hugging Face, войдите из Ubuntu и повторите попытку."),
        "cudaUnavailable": localized("Check the NVIDIA driver and CUDA access from Ubuntu.",
                                     "Проверьте драйвер NVIDIA и доступ к CUDA из Ubuntu."),
        "unsupportedRig": localized("Open a humanoid with the supported Kimodo rig.",
                                    "Откройте персонажа со скелетом, который поддерживает Kimodo."),
        "runtimeMissing": localized("Check the plugin installation and retry.", "Проверьте установку плагина и повторите попытку."),
    },
}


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
    public_key = subprocess.run(
        [openssl, "pkey", "-in", str(private_key), "-pubout", "-outform", "DER"], check=True, capture_output=True,
    ).stdout
    if not public_key.startswith(ED25519_PUBLIC_KEY_HEADER) or len(public_key) != len(ED25519_PUBLIC_KEY_HEADER) + 32:
        raise ValueError("Expected an Ed25519 signing key")
    manifest = {
        "extensionID": "org.adaengine.kimodo", "platform": "windows-x64", "version": version,
        "minimumStudioVersion": minimum_studio, "protocolVersion": 2,
        "placement": "menuBar", "icon": "animation", "context": "asset.model3D",
        "worker": "launch.sh", "distribution": "Ubuntu", "capability": "animation.generate",
        "publisherKey": base64.b64encode(public_key[-32:]).decode("ascii"), "panel": PANEL,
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
