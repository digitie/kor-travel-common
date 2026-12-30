# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""소비자 매니페스트와 승인 핀으로 통합 지도와 채택 준비 표를 생성한다."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

if __package__:
    from .check_versions import Registry
    from .consumer_smoke import load_pins
    from .manifest_schema import validate_manifest
else:
    from check_versions import Registry
    from consumer_smoke import load_pins
    from manifest_schema import validate_manifest


ROOT = Path(__file__).resolve().parents[1]
START = "<!-- collect_manifests:start -->"
END = "<!-- collect_manifests:end -->"


def collect(folder: Path, consumers: list[str], registry: Registry, allow_missing: bool) -> dict:
    inputs = []
    if consumers:
        for pair in consumers:
            name, _, directory = pair.partition("=")
            repo = registry.consumer(name)
            if not repo or not directory or not Path(directory).is_dir():
                raise ValueError("--consumer는 등록된 저장소=체크아웃 경로여야 합니다")
            inputs.append((repo, Path(directory) / "kor-travel-common.lock.json"))
    else:
        inputs = [(None, path) for path in sorted(folder.glob("*.lock.json"))]
    if not inputs:
        raise ValueError("입력 매니페스트가 없습니다")

    rows = {}
    for expected, path in inputs:
        if path.is_symlink():
            raise ValueError("링크인 매니페스트를 읽을 수 없습니다")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            if not expected or not allow_missing:
                raise
            key, data = (expected, "매니페스트 없음"), None
        else:
            errors = validate_manifest(data, set(registry.data["consumers"]))
            if errors:
                raise ValueError(f"{path.name} 검증 실패, {errors[0]}")
            if expected and data["repo"] != expected:
                raise ValueError("체크아웃과 매니페스트의 저장소가 다릅니다")
            key = data["repo"], data["app"]
        if key in rows:
            raise ValueError("같은 저장소·앱을 두 번 지정했습니다")
        rows[key] = data
    return rows


def cell(value: str | None) -> str:
    if value is None:
        return "—"
    # 표 구분자, 코드 구분자 및 생성 구간 마커가 입력값에 섞여도 한 셀 안에 둔다.
    clean = " ".join(value.splitlines()).replace("|", r"\|").replace("`", "&#96;").replace("<", "&lt;")
    return f"`{clean}`"


def table(headers: list[str], rows: list[list[str]]) -> str:
    return "\n".join("| " + " | ".join(row) + " |" for row in [headers, ["---"] * len(headers), *rows])


def render(args: argparse.Namespace) -> tuple[str, str]:
    registry = Registry.load(args.registry)
    pins: dict[str, set[str]] = {}
    for source in load_pins(args.pins):
        name = str(source["url"]).rsplit("/", 1)[1]
        pins.setdefault(name, set()).add(str(source["revision"]))
    data = collect(args.input, args.consumer, registry, args.allow_missing)
    mapped, gates = [], []
    for (repo, app), manifest in sorted(data.items()):
        label = [cell(repo), cell(app)]
        mode = registry.enforce(repo)
        sha = ", ".join(cell(s) for s in sorted(pins.get(repo, ()))) or "미등록"
        if manifest is None:
            mapped.append([*label, *(["—"] * 8), mode, sha])
            gates.append([*label, "OPEN(파일 없음)", "—", "—", "—", mode])
            continue
        versions = [cell(manifest[key]["version"]) for key in ("tokens", "ui", "python")]
        locks = sorted(cell(f"{x['kind']} {x['path']} ({x['scope']})") for x in manifest["lockfiles"])
        baselines = [cell(manifest[k]["baseline"]) for k in ("contrast", "ux_gate")]
        exceptions = f"{len(manifest['exceptions'])} / {len(manifest['openapi']['exceptions'])}"
        mapped.append([*label, *versions, cell(manifest["tokens"]["override"]), "<br>".join(locks) or "—",
                       *baselines, exceptions, mode, sha])
        gates.append([*label, "PASS(형식)" if args.consumer else "NOT_RUN(예시)",
                      str(len(locks)), *baselines, mode])

    if args.consumer:
        option = " --allow-missing" if args.allow_missing else ""
        command = f"python3 tools/collect_manifests.py --consumer 저장소=경로{option} --out integration-map.md"
        note = "로컬 체크아웃의 선언값이다. 핀 SHA는 승인 목록의 값이며 체크아웃과 일치하는지는 별도로 확인한다."
    else:
        command = "python3 tools/collect_manifests.py --input templates/manifests --write"
        note = "오프라인 예시의 선언값이다. 실제 채택 여부는 소비자 체크아웃에서 확인한다."
    header = ("# 통합 지도\n\n"
              f"생성물 — 수기 편집 금지. `{command}`로 생성한다. "
              "입력 커밋은 `consumers.pins.json`의 핀 SHA 열에 표시한다. " + note + "\n\n"
              "버전과 기준선의 빈 값은 —로 표시한다. 강제 수준은 `versions.json`에서 읽는다.\n\n")
    if not args.consumer:
        header += ("[프론트 전환 안내](standards/frontend-libraries.md) · "
                   "2026-12-30 공지한 1.18.0부터는 앱에서 내장 검사와 고정한 중앙 검사를 함께 실행한다.\n\n")
    adoption = table(["저장소", "앱", "tokens", "ui", "py", "토큰 재정의", "잠금 파일(범위)",
                      "대비 기준선", "UX 기준선", "예외 일반 / OpenAPI", "enforce", "핀 SHA"], mapped)
    readiness = table(["저장소", "앱", "G-MANIFEST", "잠금 파일 수", "대비 기준선", "UX 기준선", "enforce"], gates)
    return header + adoption + "\n", note + "\n\n" + readiness


def replace_section(original: str, section: str) -> str:
    if original.count(START) != 1 or original.count(END) != 1 or original.index(START) >= original.index(END):
        raise ValueError("채택 준비 표 마커의 개수 또는 순서가 잘못됐습니다")
    return original.split(START)[0] + START + "\n\n" + section + "\n\n" + END + original.split(END)[1]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--input", type=Path, default=ROOT / "templates/manifests")
    source.add_argument("--consumer", action="append", default=[], metavar="REPO=PATH")
    parser.add_argument("--allow-missing", action="store_true", help="과거 핀에 매니페스트가 없으면 OPEN으로 표시")
    parser.add_argument("--registry", type=Path, default=ROOT / "versions.json")
    parser.add_argument("--pins", type=Path, default=ROOT / "consumers.pins.json")
    parser.add_argument("--out", type=Path, help="지도만 별도 파일로 출력")
    parser.add_argument("--readiness", type=Path, help="함께 갱신할 채택 준비 문서")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--write", action="store_true")
    action.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if not (args.out or args.write or args.check):
        parser.error("--write, --check 또는 --out을 지정하세요")
    try:
        mapped, section = render(args)
        target = args.out or ROOT / "docs/integration-map.md"
        outputs = {target: mapped.encode("utf-8")}
        if args.readiness or not args.out:
            path = args.readiness or ROOT / "docs/architecture/adoption-readiness.md"
            if path.resolve() == target.resolve():
                raise ValueError("지도와 채택 준비 문서 경로가 같습니다")
            original = path.read_bytes().decode("utf-8")
            outputs[path] = replace_section(original, section).encode("utf-8")
        changed = False
        for path, payload in outputs.items():
            if args.check:
                if not path.is_file() or path.read_bytes() != payload:
                    print(f"생성 결과 불일치 — {path.name}", file=sys.stderr)
                    changed = True
            else:
                path.write_bytes(payload)
        return int(changed)
    except (OSError, ValueError) as exc:
        print(f"collect_manifests 오류 — {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
