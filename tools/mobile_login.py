# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Generate or verify a private Expo package from the pinned Common release."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import re
import tarfile

CATALOG = Path(__file__).resolve().parents[1] / "frontend-artifacts.json"
FILES = (
    "LICENSE", "NOTICE", "dist/login-client.js", "dist/login-client.d.ts",
    "expo-module.config.json", "android-google/android/build.gradle",
    "android-google/android/src/main/AndroidManifest.xml",
    "android-google/android/src/main/java/org/kortravel/google/KTGoogleSignInModule.kt",
)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def extract(archive, name):
    require(re.fullmatch(r"@[a-z0-9][a-z0-9-]*/[a-z0-9][a-z0-9-]*", name), "package name")
    pin = json.loads(CATALOG.read_bytes())["packages"]["@kor-travel/ui"]
    require(archive.name == pin["filename"], "filename")
    data = archive.read_bytes()
    integrity = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()
    require(integrity == pin["integrity"], "integrity")
    result = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        members = tar.getmembers()
        index = {m.name: m for m in members}
        require(len(index) == len(members), "duplicate tar entry")
        native = {n for n in index if n.startswith("package/android-google/")}
        require(native == {"package/" + n for n in FILES if n.startswith("android-google/")}, "native layout")
        for path in (*FILES, "package.json"):
            item = index.get("package/" + path)
            require(item is not None and item.isfile(), "missing or invalid " + path)
            result[path.removeprefix("dist/")] = tar.extractfile(item).read()
    pkg = json.loads(result["package.json"])
    require(pkg["name"] == "@kor-travel/ui" and pkg["version"] == pin["version"], "manifest")
    manifest = {
        "name": name,
        "version": pkg["version"],
        "private": True,
        "license": "GPL-3.0-or-later",
        "type": "module",
        "main": "./login-client.js",
        "types": "./login-client.d.ts",
        "upstream": {"package": pkg["name"], "integrity": integrity},
    }
    result["package.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    return result


def sync(root, files, create=False):
    if create:
        root.mkdir(exist_ok=False)
        for rel, data in files.items():
            dest = root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as output:
                output.write(data)
    require(root.is_dir() and not root.is_symlink(), "package directory")
    seen = set()
    for path in root.rglob("*"):
        require(not path.is_symlink(), "unexpected symlink")
        if path.is_dir():
            continue
        rel = path.relative_to(root).as_posix()
        require(rel in files and path.is_file() and path.read_bytes() == files[rel], "unexpected or modified " + rel)
        seen.add(rel)
    require(seen == set(files), "missing entries")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("package", type=Path)
    parser.add_argument("--name", required=True)
    parser.add_argument("--create", action="store_true")
    args = parser.parse_args()
    sync(args.package, extract(args.archive, args.name), args.create)


if __name__ == "__main__":
    main()
