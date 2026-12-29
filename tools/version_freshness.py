# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Docker 이미지와 Actions 고정값을 월간 점검용 표로 출력한다. 파일을 고치지 않는다.

python3 -IB tools/version_freshness.py --root . --online
기본은 오프라인이다. --online은 공개 GitHub와 Docker Hub API만 익명 조회한다.
정적 값만 읽고 환경 변수, compose 치환, workflow 표현식은 실행하지 않는다.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from functools import cache
from http.client import HTTPException
from pathlib import Path
from typing import NamedTuple
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, build_opener

UNKNOWN = "확인하지 못함"
DIGEST = r"sha256:[a-f0-9]{64}"
SHA = r"[a-fA-F0-9]{40}"
TAG = r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}"
ACTION = re.compile(r"([\w-]+/[\w.-]+)(?:/[\w./-]+)?@(" + TAG + r")")
IMAGE = re.compile(r"((?:[\w.-]+:\d+/)?[\w.-]+(?:/[\w.-]+)*)(?::(" + TAG + r"))?(?:@(" + DIGEST + r"))?")
SKIP = {".git", ".venv", "node_modules", "dist", "build", ".next", ".tox", "__pycache__"}


class Pin(NamedTuple):
    kind: str
    name: str
    ref: str
    digest: str = ""
    comment: str = ""


def parse(text: str, kind: str):
    """한 줄에 적힌 FROM·ARG 기본값과 YAML의 uses·image를 읽는다."""
    stages: set[str] = {"scratch"}
    defaults: dict[str, str] = {}
    for number, line in enumerate(text.splitlines(), 1):
        if kind == "docker":
            if arg := re.match(r"^\s*ARG\s+(\w+)=(\S+)", line, re.IGNORECASE):
                defaults[arg[1]] = arg[2].strip("'\"")
            source = re.match(r"^\s*FROM\s+(?:--platform=\S+\s+)?(\S+)(?:\s+AS\s+(\S+))?", line, re.IGNORECASE)
            if not source:
                continue
            value = re.sub(r"\$(?:\{(\w+)\}|(\w+))", lambda m: defaults.get(m[1] or m[2], "$"), source[1])
            if source[2]:
                stages.add(source[2].lower())
            if value.lower() in stages:
                continue
        else:
            field = re.match(r"""^\s*(?:-\s+)?(image|uses):\s*['"]?([^'"\s#]+)['"]?(.*)""", line)
            if not field:
                continue
            value = field[2]
            if field[1] == "uses" and not value.startswith("docker://"):
                if kind == "workflow" and (action := ACTION.fullmatch(value)):
                    version = re.search(r"#\s*(v?\d+(?:\.\d+){0,2})\b", field[3])
                    yield number, Pin("Action", action[1], action[2], comment=version[1] if version else "")
                continue
            value = value.removeprefix("docker://")
        if image := IMAGE.fullmatch(value):
            yield number, Pin("이미지", image[1], image[2] or "", image[3] or "")
        else:
            yield number, Pin("이미지", "동적 또는 미지원 표현식", "")


def scan(root: Path):
    for directory, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP and not (Path(directory) / d).is_symlink())
        for name in sorted(files):
            file = Path(directory) / name
            relative = file.relative_to(root)
            if re.fullmatch(r"(?:.*\.)?Dockerfile(?:\..+)?", name, re.IGNORECASE) and not name.endswith(".dockerignore"):
                kind = "docker"
            elif relative.parent == Path(".github/workflows") and file.suffix in {".yml", ".yaml"}:
                kind = "workflow"
            elif re.fullmatch(r".*compose.*\.ya?ml", name, re.IGNORECASE):
                kind = "compose"
            else:
                continue
            if file.is_symlink() or not file.is_file():
                continue
            for number, pin in parse(file.read_text(encoding="utf-8-sig"), kind):
                yield f"{relative.as_posix()}:{number}", pin


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise HTTPError(req.full_url, code, "리디렉션 거부", headers, fp)


@cache
def fetch(url: str) -> dict:
    try:
        with build_opener(NoRedirect).open(url, timeout=6) as response:
            data = json.loads(response.read(2_000_000))
            return data if isinstance(data, dict) else {}
    except (HTTPException, OSError, ValueError):
        return {}


def latest_action(pin: Pin, get) -> tuple[str, str]:
    # 사설 저장소 이름이나 ref는 API에 보내지 않는다.
    if not re.fullmatch(r"(?:actions|docker|astral-sh)/[A-Za-z0-9_][\w.-]*", pin.name):
        return UNKNOWN, UNKNOWN
    base = "https://api.github.com/repos/" + pin.name
    tag = get(base + "/releases/latest").get("tag_name")
    if not isinstance(tag, str) or not re.fullmatch(TAG, tag):
        return UNKNOWN, UNKNOWN
    obj = get(base + "/git/ref/tags/" + tag).get("object", {})
    if not obj:
        return tag, UNKNOWN
    if obj["type"] == "tag" and re.fullmatch(SHA, obj["sha"]):
        obj = get(base + "/git/tags/" + obj["sha"])["object"]
    if obj["type"] != "commit" or not re.fullmatch(SHA, obj["sha"]):
        return tag, UNKNOWN
    sha = obj["sha"].lower()
    if not re.fullmatch(SHA, pin.ref):
        diff = "SHA 미고정"
    elif pin.ref.lower() != sha:
        diff = "SHA 다름"
    elif pin.comment and pin.comment.lstrip("v") != tag.lstrip("v"):
        diff = "SHA 일치, 주석 다름"
    else:
        diff = "SHA 일치"
    return f"{tag} ({sha})", diff


def latest_image(pin: Pin, get) -> tuple[str, str]:
    name = pin.name.removeprefix("docker.io/").removeprefix("library/")
    if re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
        name = "library/" + name
    elif name not in {"postgis/postgis", "rustfs/rustfs"}:
        return UNKNOWN, UNKNOWN
    base = f"https://hub.docker.com/v2/repositories/{name}/tags"
    # slim과 alpine처럼 서로 다른 변형의 digest는 비교하지 않는다.
    variant = re.fullmatch(r"v?\d+(?:\.\d+)*-(.+)", pin.ref)
    alias = variant[1] if variant else "latest"
    if not re.fullmatch(TAG, alias):
        return UNKNOWN, UNKNOWN
    digest = get(f"{base}/{alias}").get("digest")
    if not digest or not re.fullmatch(DIGEST, digest):
        return UNKNOWN, UNKNOWN
    # 최신 여부의 근거는 별칭의 digest다. 같은 digest를 가리키는 숫자 태그가 있으면 함께 표시한다.
    suffix = "-" + alias if variant else ""
    versions = [
        item["name"] for item in get(base + "?page_size=100").get("results", [])
        if item.get("digest") == digest and re.fullmatch(r"\d+\.\d+\.\d+" + re.escape(suffix), item["name"])
    ]
    label = max(versions, key=lambda v: tuple(map(int, v.split("-")[0].split("."))), default=alias)
    current = pin.digest or get(f"{base}/{pin.ref or 'latest'}").get("digest")
    if not current or not re.fullmatch(DIGEST, current):
        diff = UNKNOWN
    else:
        diff = "digest 일치" if current == digest else "digest 다름"
        if not pin.digest:
            diff += " (태그만 지정)" if pin.ref else " (미고정)"
    return f"{label}@{digest}", diff


def compare(pin: Pin, get) -> tuple[str, str]:
    try:
        return latest_action(pin, get) if pin.kind == "Action" else latest_image(pin, get)
    except (KeyError, TypeError, AttributeError, OSError, ValueError):
        return UNKNOWN, UNKNOWN


def report(root: Path, get) -> str:
    lines = ["| 위치 | 대상 | 고정값 | 최신 | 차이 |", "|---|---|---|---|---|"]
    for location, pin in scan(root):
        latest, diff = compare(pin, get)
        current = pin.ref + ("@" + pin.digest if pin.digest else "")
        if pin.comment:
            current += " # " + pin.comment
        row = (location, pin.kind + " " + pin.name, current or "미고정", latest, diff)
        lines.append("| " + " | ".join(s.replace("|", r"\|").replace("\n", " ") for s in row) + " |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--online", action="store_true", help="공개 API를 익명 조회한다")
    args = parser.parse_args(argv)
    if not args.root.is_dir():
        parser.error("저장소 디렉터리가 필요하다")
    print(report(args.root, fetch if args.online else lambda url: {}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
