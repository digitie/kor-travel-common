# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Git이나 Docker를 실행하지 않고 입력 검증과 증빙 형식을 검사한다."""

import hashlib
import io
import json
import os
import tarfile
from pathlib import Path

import pytest

from kortravelcommon.build_inputs import (
    BuildInputError,
    copy_inputs,
    materialize,
    verify_context,
)

REV = "a" * 40


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fixture(output, *, name="dir/x", kind=tarfile.REGTYPE, content=b"x", mode=0o755):
    # 승인 트리는 고정한다. 아카이브만 바꿔서 불일치를 재현한다.
    oid = hashlib.sha1(b"blob 1\0x").hexdigest()
    rows = f"100755 blob {oid}\tdir/x\000160000 commit {REV}\tmodule\0".encode()

    def run(argv):
        assert argv[:2] == ["git", "--no-replace-objects"]
        assert argv[-1] == REV
        if "ls-tree" in argv:
            assert argv[-3:-1] == ["ls-tree", "-rz"]
            return rows
        assert argv.index("core.autocrlf=false") < argv.index("archive")
        with tarfile.open(argv[argv.index("--output") + 1], "w") as archive:
            folder = tarfile.TarInfo("dir")
            folder.type = tarfile.DIRTYPE
            folder.mode = 0o755
            archive.addfile(folder)
            entry = tarfile.TarInfo(name)
            entry.type = kind
            entry.mode = mode
            entry.size = len(content)
            archive.addfile(entry, io.BytesIO(content))
        return b""

    return materialize(output, REV, output, run=run)


def test_snapshot_and_gitlink(tmp_path):
    previous = os.umask(0o077)
    try:
        result = fixture(tmp_path)
    finally:
        os.umask(previous)
    source = tmp_path / "source"
    assert (source / "dir").stat().st_mode & 0o777 == 0o755
    assert result["files"] == {
        "dir/x": {
            "gitBlob": hashlib.sha1(b"blob 1\0x").hexdigest(),
            "sha256": sha(b"x"),
            "mode": "100755",
        }
    }
    assert result["archiveSHA256"] == sha((tmp_path / "tracked-source.tar").read_bytes())
    assert result["gitlinks"] == {"module": REV}
    assert not (source / "module").exists()
    verify_context(source, result)
    with pytest.raises(BuildInputError):
        fixture(tmp_path)


@pytest.mark.parametrize("kind", [tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.FIFOTYPE])
def test_non_regular(tmp_path, kind):
    with pytest.raises(BuildInputError):
        fixture(tmp_path, kind=kind)


@pytest.mark.parametrize("change", [{"content": b"y"}, {"mode": 0o644}, {"name": "../escape"}])
def test_wrong_archive(tmp_path, change):
    with pytest.raises(BuildInputError):
        fixture(tmp_path, **change)
    assert not (tmp_path / "escape").exists()


def test_missing_tar_protection(tmp_path, monkeypatch):
    monkeypatch.delattr(tarfile, "data_filter", raising=False)
    with pytest.raises(BuildInputError, match="필터"):
        fixture(tmp_path)


@pytest.mark.parametrize("change", ["rewrite", "chmod", "delete", "add", "replace", "link"])
def test_changed_context(tmp_path, change):
    snapshot = fixture(tmp_path)
    source = tmp_path / "source"
    file = source / "dir/x"
    if change == "rewrite":
        file.write_bytes(b"x")
    elif change == "chmod":
        file.chmod(0o644)
    elif change == "delete":
        file.unlink()
    elif change == "add":
        (source / "new").touch()
    elif change == "replace":
        file.write_bytes(b"y")
    else:
        (source / "link").symlink_to(file)
    with pytest.raises(BuildInputError):
        verify_context(source, snapshot)


def inputs(root, text, ignore=None):
    recipe = "deploy/Dockerfile"
    raw = {
        recipe: text,
        ".dockerignore": "dir/\n",
        "dir/sub/a.txt": "a",
        "dir/b.txt": "b",
        "dir/sub/c": "c",
        "한글": "d",
    }
    if ignore is not None:
        raw[recipe + ".dockerignore"] = ignore
    for name, data in raw.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data.encode())
    files = {n: {"sha256": sha(data.encode())} for n, data in raw.items()}
    return copy_inputs(root, recipe, {"files": files})


def test_comment_cannot_hide_copy(tmp_path):
    text = "# 설명 " + chr(92) + "\nCOPY dir /dst\nCOPY 한글 /dst\n"
    with pytest.raises(BuildInputError, match="전부 제외"):
        inputs(tmp_path, text)


def test_unreadable_ignore_file_is_not_treated_as_absent(tmp_path, monkeypatch):
    original = Path.lstat

    def lstat(self):
        if self.name == ".dockerignore":
            raise PermissionError(self)
        return original(self)

    monkeypatch.setattr(Path, "lstat", lstat)
    (tmp_path / "Dockerfile").write_text("COPY app /app\n")
    recipe = {"sha256": sha((tmp_path / "Dockerfile").read_bytes())}
    with pytest.raises(PermissionError):
        copy_inputs(tmp_path, "Dockerfile", {"files": {"Dockerfile": recipe}})


def test_multistage_and_last_rule(tmp_path):
    text = (
        "FROM scratch AS base\n"
        "COPY --chmod=0644 --link ./dir/ \\\n  한글 /dst/\n"
        "FROM scratch\n"
        "COPY --from=base --chown=node:node /out /app\n"
        "COPY 한글 /dst\n"
    )
    ignore = "# 설명\ndir/\n!dir/**/*.txt\ndir/?.txt\n"
    files = {"dir/sub/a.txt": sha(b"a"), "한글": sha(b"d")}
    assert inputs(tmp_path, text, ignore) == {
        "selectors": ["dir", "한글", "한글"],
        "files": files,
        "sha256": sha(json.dumps(files, sort_keys=True, separators=(",", ":")).encode()),
        "dockerignore": "deploy/Dockerfile.dockerignore",
        "dockerignoreSHA256": sha(ignore.encode()),
    }


@pytest.mark.parametrize(
    "args",
    [
        "dir /dst",
        "missing /dst",
        "--linkbad 한글 /dst",
        "--chmod=bad 한글 /dst",
        "한글 --from=base /dst",
        "--from=other /src /dst",
        "--from=base",
        "한글",
        "--from=base --linkbad /src /dst",
        '["한글", "/dst"]',
        "<<EOF /dst",
        "$NAME /dst",
        "dir/* /dst",
        "../dir /dst",
        "/dir /dst",
        "--from=base --from=base /src /dst",
    ],
)
def test_unsupported_or_excluded_source(tmp_path, args):
    with pytest.raises(BuildInputError):
        inputs(tmp_path, f"FROM scratch AS base\nFROM scratch\nCOPY 한글 /dst\nCOPY {args}\n")


@pytest.mark.parametrize("pattern", ["!", "../dir", "[abc]", "dir\\x"])
def test_unsupported_ignore(tmp_path, pattern):
    with pytest.raises(BuildInputError):
        inputs(tmp_path, "COPY 한글 /dst", pattern)


@pytest.mark.parametrize("exception", ["!./dir/b.txt", "!/dir//./b.txt", "! ./dir/b.txt"])
def test_ignore_normalizes_exception_after_parent(tmp_path, exception):
    ignore = f"dir/\n{exception}\n"
    result = inputs(tmp_path, "COPY dir /dst/", ignore)
    assert result["files"] == {"dir/b.txt": sha(b"b")}
    assert result["dockerignoreSHA256"] == sha(ignore.encode())


@pytest.mark.parametrize("gap", ["\n", "  \t\n", "\n  # 설명\n\n"])
def test_empty_lines_in_continuation_preserve_last_source(tmp_path, gap):
    text = "COPY dir/b.txt dir/sub/c \\\n" + gap + "  /dst/\n"
    result = inputs(tmp_path, text, "")
    assert result["selectors"] == ["dir/b.txt", "dir/sub/c"]
    assert result["files"] == {"dir/b.txt": sha(b"b"), "dir/sub/c": sha(b"c")}


@pytest.mark.parametrize("instruction", ["ADD", "  aDd", "ONBUILD ADD", "ONBUILD COPY"])
def test_untracked_input_instruction_is_rejected(tmp_path, instruction):
    with pytest.raises(BuildInputError):
        inputs(tmp_path, f"COPY 한글 /dst\n{instruction} dir/b.txt /other\n", "")


def test_unfinished_continuation_is_rejected(tmp_path):
    with pytest.raises(BuildInputError):
        inputs(tmp_path, "COPY dir/b.txt dir/sub/c \\\n\n# 끝\n", "")


def test_copy_normalizes_repeated_separators_and_dots(tmp_path):
    result = inputs(tmp_path, "COPY ./dir//./sub/ /dst/", "")
    assert result["selectors"] == ["dir/sub"]
    assert result["files"] == {"dir/sub/a.txt": sha(b"a"), "dir/sub/c": sha(b"c")}


def test_ambiguous_escape_cannot_hide_add(tmp_path):
    text = "COPY 한글 /dst\nRUN echo " + chr(92) * 2 + "\nADD dir /dst/\n"
    with pytest.raises(BuildInputError, match="줄 연결"):
        inputs(tmp_path, text, "")
