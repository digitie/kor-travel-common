# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""main 제작본을 검증하고 카탈로그 변경 및 프로젝트 안내를 생성한다."""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, BadZipFile

from update_frontend_artifacts import NAMES, SHA, TOKENS, UI, TOAST, apply, git, packs, parse, read, require

REPO = "digitie/kor-travel-common"


def api(endpoint):
    return subprocess.check_output(["gh", "api", f"repos/{REPO}/actions/{endpoint}"])


def download(source, run):
    require(re.fullmatch(SHA, source), "40자리 제작 SHA 필요")
    require(type(run) is int and run > 0, "실행 번호 오류")
    info = parse(api(f"runs/{run}"))
    require(info["head_sha"] == source and info["head_branch"] == "main" and info["event"] == "push"
            and info["path"] == ".github/workflows/docs.yml" and info["repository"]["full_name"] == REPO,
            "main 제작 워크플로와 출처 불일치")
    jobs = parse(api(f"runs/{run}/jobs"))["jobs"]
    require([j["conclusion"] for j in jobs if j["name"] == "packages"] == ["success"], "패키지 제작 미완료")
    assets = parse(api(f"runs/{run}/artifacts"))["artifacts"]
    matches = [a for a in assets if a["name"] == "common-release-packs-" + source and not a["expired"]]
    require(len(matches) == 1, "유일한 제작본 필요")
    asset = matches[0]
    require(type(asset["id"]) is int and 0 < asset["size_in_bytes"] <= 64 * 1024**2, "산출물 크기 오류")
    blob = api(f"artifacts/{asset['id']}/zip")
    require(asset["digest"] == "sha256:" + hashlib.sha256(blob).hexdigest(), "ZIP SHA-256 불일치")
    return asset, blob


def verify(versions, source, blob, catalog, folder):
    filenames = {}
    for name in NAMES:
        version = versions[name]
        require(re.fullmatch(r"\d+\.\d+\.\d+", version), "버전 오류")
        filenames[name] = name[1:].replace("/", "-") + "-" + version + ".tgz"
    expected = {"SOURCE_SHA", "SHA256SUMS", "SRI", *filenames.values()}
    with ZipFile(io.BytesIO(blob)) as archive:
        require(sorted(archive.namelist()) == sorted(expected), "제작본 구성 파일 불일치")
        for item in archive.infolist():
            require(item.file_size <= 32 * 1024**2, "파일 크기 제한 초과")
            (folder / item.filename).write_bytes(archive.read(item))
    require(read(folder / "SOURCE_SHA").decode().strip() == source, "제작 SHA 불일치")
    catalog["candidate"] = f"ops-console-ui-{versions[UI]}-main-{source[:12]}"
    catalog["sources"]["common"] = catalog["sources"]["kor-travel-toast"] = source
    for name, filename in filenames.items():
        digest = hashlib.sha512(read(folder / filename)).digest()
        catalog["packages"][name] = dict(version=versions[name], filename=filename,
                                         integrity="sha512-" + base64.b64encode(digest).decode())
    verified = packs(folder, catalog, list(NAMES))
    require(verified[UI][1]["peerDependencies"][TOKENS] == versions[TOKENS], "UI와 토큰 피어 불일치")
    return {name: hashlib.sha256(data).hexdigest() for name, (data, _) in verified.items()}


def prepare(args):
    root = Path(__file__).resolve().parents[1]
    source = args.source
    require(re.fullmatch(SHA, source), "40자리 SHA 필요")
    git(root, "merge-base", "--is-ancestor", source, "HEAD")
    git(root, "diff", "--exit-code", source, "--", "packages", "versions.json",
        "frontend-dependencies.json", "package-lock.json")
    path = root / "frontend-artifacts.json"
    original = read(path)
    require(original == git(root, "show", "HEAD:frontend-artifacts.json"), "커밋되지 않은 카탈로그")
    versions = {name: parse(git(root, "show", source + ":packages/" + name.split("/")[1]
                                + "/package.json"))["version"] for name in NAMES}
    asset, blob = download(source, args.run)
    catalog = parse(original)
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        sums = verify(versions, source, blob, catalog, folder)
        if args.output:
            dest = args.output.resolve()
            require(not dest.is_relative_to(root) and not dest.exists(), "저장소 밖의 새 출력 경로 필요")
            dest.mkdir()
            for file in folder.iterdir():
                (dest / file.name).write_bytes(read(file))
    new = (json.dumps(catalog, indent=2, ensure_ascii=False) + "\n").encode()
    if args.apply and new != original:
        apply({path: (original, new)})
    print(f"## Common UI {versions[UI]} 적용 안내\n")
    print(f"[제작본](https://github.com/{REPO}/actions/runs/{args.run}/artifacts/{asset['id']}) "
          f"커밋 {source} · ZIP {asset['digest']}\n")
    for name in (UI, TOKENS, TOAST):
        print(f"- {name} {versions[name]} · SHA-256 {sums[name]}")
    if original == new:
        print("\n카탈로그·정책 고정 커밋", git(root, "rev-parse", "HEAD").decode().strip())
    else:
        print("\n카탈로그 변경을 커밋한 뒤 다시 실행해 고정 커밋을 확인하세요.")
    print("갱신 도구로 미리 보기 후 적용하고 설치, 의존성 정책, 브라우저 회귀를 검사하세요.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--source", required=True)
    parser.add_argument("--run", type=int, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--apply", action="store_true")
    try:
        prepare(parser.parse_args())
    except (ValueError, OSError, KeyError, TypeError, BadZipFile, subprocess.CalledProcessError) as exc:
        sys.exit(f"제작본 검증 실패: {exc}")
