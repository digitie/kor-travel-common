# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""합성 OCI로 파일 이름과 별개로 실제 내용과 크기를 대조하는지 확인한다."""

import hashlib
import io
import json
import tarfile

import pytest

from kortravelcommon.oci_image import OCIImageError, oci_image


def write_image(path, architecture="amd64", change=None):
    entries = {}

    def add(kind, data):
        sha = hashlib.sha256(data).hexdigest()
        if change != f"missing-{kind}":
            entries["blobs/sha256/" + sha] = (
                data[:-1] + b"!" if change == f"corrupt-{kind}" else data
            )
        return {"digest": "sha256:" + sha, "size": len(data) + (change == f"size-{kind}")}

    config = {"os": "linux", "architecture": architecture, "config": {"User": "node"}}
    descriptor = add("config", json.dumps(config).encode())
    layer = add("layer", b"x" * (1024 * 1024 + 1))
    if change == "bad-digest":
        layer["digest"] = "sha256:bogus"
    manifest = {"config": descriptor, "layers": [layer]}
    ref = add("manifest", json.dumps(manifest).encode())
    entries["index.json"] = json.dumps(
        {"manifests": [ref] * (2 if change == "multi" else 1)}
    ).encode()
    with tarfile.open(path, "w") as archive:
        for name, data in entries.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
            if change == "duplicate" and name == "index.json":
                archive.addfile(info, io.BytesIO(data))
    return descriptor["digest"]


@pytest.mark.parametrize("architecture", ["arm64", "amd64"])
def test_verified_config_is_the_image_id(tmp_path, architecture):
    path = tmp_path / "result.tar"
    image_id = write_image(path, architecture)
    assert oci_image(path) == {
        "Id": image_id,
        "Architecture": architecture,
        "Os": "linux",
        "Config": {"User": "node"},
    }


@pytest.mark.parametrize(
    "change",
    ["multi", "bad-digest", "duplicate"]
    + [
        f"{why}-{kind}"
        for kind in ("manifest", "config", "layer")
        for why in ("missing", "size", "corrupt")
    ],
)
def test_ambiguous_or_corrupt_image_is_refused(tmp_path, change):
    path = tmp_path / "result.tar"
    write_image(path, change=change)
    with pytest.raises(OCIImageError):
        oci_image(path)
