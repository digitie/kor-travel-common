# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-map@b4489a1d7f75d4784286048c20edd6677270133b tests/lint/test_migration_revision_ids_fit_the_version_column.py
# Derived-From: kor-travel-map@b4489a1d7f75d4784286048c20edd6677270133b tests/lint/test_alembic_path_literals.py
# Modified: 2026-12-17 — pytest 시험을 설정 가능한 CLI로 바꾸고 revision 선언을 AST로 읽는다.
"""alembic migration 규약을 DB 없이 검사한다.

1. revision 선언: `versions` 디렉터리의 모든 모듈에서 `revision`·`down_revision`을 읽는다
   (읽지 못한 모듈이 있으면 실패 — 파서가 눈을 감은 채 통과하지 않게).
2. 폭: revision id가 `alembic_version.version_num` 폭(기본 32)을 넘으면 migration DDL이 전부
   성공한 뒤 마지막 stamp에서 `StringDataRightTruncationError`로 죽는다. DB 전에 잡는다.
3. 체인: revision id 중복, 존재하지 않는 `down_revision`, (선택) head가 하나가 아닌 경우.
4. 경로 리터럴: 소스가 문자열·쉘 인자로 적은 `alembic/<dir>/<file>.{py,sql}`이 실제로 있는가
   (squash로 옮겨진 파일을 문자열로 쥔 코드는 import 시점에야 죽는다).

    python tools/alembic_lint.py --root <repo> [--config alembic-lint.toml]

설정 키는 `docs/runbooks/repo-tooling.md` §6이 정본이다. 표준 라이브러리만 쓰며 alembic을
import하지 않는다(폭은 설정값).
"""

from __future__ import annotations

import argparse
import ast
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
import re
import sys
import tomllib


DEFAULT_CONFIG = "alembic-lint.toml"


class ConfigError(ValueError):
    """설정·입력 오류(exit 2)."""


@dataclass(frozen=True)
class Config:
    alembic_root: str = "alembic"
    versions: tuple[str, ...] = ("alembic/versions",)
    width: int = 32
    single_head: bool = False
    scan: tuple[str, ...] = ()
    suffixes: tuple[str, ...] = (".py", ".sh")
    path_dirs: tuple[str, ...] = ("versions",)
    require_path_literals: bool = False


def _relative(value: object, label: str) -> str:
    if (not isinstance(value, str) or not value or "\\" in value or ":" in value
            or PurePosixPath(value).is_absolute()
            or any(part in ("", ".", "..") for part in value.split("/"))):
        raise ConfigError(f"{label}: 정규 POSIX 상대 경로가 아니다")
    return value


def parse_config(data: dict) -> Config:
    spec = {"version": int, "alembic_root": str, "versions": list, "width": int, "single_head": bool,
            "scan": list, "suffixes": list, "path_dirs": list, "require_path_literals": bool}
    unknown = sorted(set(data) - set(spec))
    if unknown:
        raise ConfigError(f"알 수 없는 키 {unknown}")
    if data.get("version") != 1:
        raise ConfigError("version은 1이어야 한다")
    for key, kind in spec.items():
        if key in data and (not isinstance(data[key], kind)
                            or (kind is int and isinstance(data[key], bool))):
            raise ConfigError(f"{key}: {kind.__name__} 형식이 아니다")
    default = Config()
    width = data.get("width", default.width)
    if width < 1:
        raise ConfigError("width는 1 이상")
    suffixes = tuple(data.get("suffixes", default.suffixes))
    if any(not isinstance(s, str) or not re.fullmatch(r"\.[A-Za-z0-9]+", s) for s in suffixes):
        raise ConfigError("suffixes: '.py' 같은 확장자 목록")
    path_dirs = tuple(data.get("path_dirs", default.path_dirs))
    for index, value in enumerate(path_dirs):
        _relative(value, f"path_dirs[{index}]")
    versions = tuple(_relative(v, "versions") for v in data.get("versions", default.versions))
    if not versions:
        raise ConfigError("versions가 하나 이상 필요하다")
    return Config(
        alembic_root=_relative(data.get("alembic_root", default.alembic_root), "alembic_root"),
        versions=versions,
        width=width,
        single_head=data.get("single_head", False),
        scan=tuple(_relative(v, "scan") for v in data.get("scan", [])),
        suffixes=suffixes,
        path_dirs=path_dirs,
        require_path_literals=data.get("require_path_literals", False),
    )


def load_config(root: Path, path: str | None) -> Config:
    relative = _relative(path or DEFAULT_CONFIG, "--config")
    source = root / relative
    if not source.is_file():
        if path is not None:
            raise ConfigError(f"설정 파일이 없다: {relative}")
        return Config()
    try:
        return parse_config(tomllib.loads(source.read_text(encoding="utf-8")))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise ConfigError(f"{relative}: TOML을 읽지 못했다 ({error})") from None


_UNSET = object()


def _literal(node: ast.AST) -> object:
    """str·None·str 튜플/리스트만 받는다. 그 밖은 _UNSET."""
    try:
        value = ast.literal_eval(node)
    except (ValueError, SyntaxError, TypeError):
        return _UNSET
    if value is None or isinstance(value, str):
        return value
    if isinstance(value, (tuple, list)) and all(isinstance(v, str) for v in value):
        return tuple(value)
    return _UNSET


_NAMES = ("revision", "down_revision")


def read_declarations(text: str) -> dict[str, object]:
    """모듈 최상위의 `revision`·`down_revision` 단일 대입(주석 대입 포함).

    두 번 이상 대입하거나, 증강 대입·조건문 안 대입처럼 정적으로 한 값이 정해지지 않으면
    그 이름은 _UNSET(읽지 못함)이다.
    """
    tree = ast.parse(text)
    found: dict[str, object] = {}
    top_level: set[int] = set()
    for node in tree.body:
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        else:
            continue
        for target in targets:
            if isinstance(target, ast.Name) and target.id in _NAMES:
                top_level.add(id(target))
                found[target.id] = _UNSET if target.id in found else _literal(value)
    for node in ast.walk(tree):
        if (isinstance(node, ast.Name) and node.id in _NAMES and isinstance(node.ctx, ast.Store)
                and id(node) not in top_level):
            found[node.id] = _UNSET
    return found


def check_revisions(root: Path, config: Config) -> list[str]:
    problems: list[str] = []
    revisions: dict[str, str] = {}
    downs: dict[str, tuple[str, ...]] = {}
    modules = 0
    for directory in config.versions:
        folder = root / directory
        if not folder.is_dir():
            problems.append(f"{directory}: 디렉터리가 없다")
            continue
        for path in sorted(folder.glob("*.py")):
            if path.name == "__init__.py":
                continue
            modules += 1
            name = f"{directory}/{path.name}"
            try:
                declared = read_declarations(path.read_text(encoding="utf-8"))
            except (SyntaxError, UnicodeDecodeError) as error:
                problems.append(f"{name}: 파싱 실패 ({type(error).__name__})")
                continue
            revision = declared.get("revision", _UNSET)
            down = declared.get("down_revision", _UNSET)
            if not isinstance(revision, str) or not revision:
                problems.append(f"{name}: 최상위 `revision = \"...\"` 문자열 선언을 읽지 못했다")
                continue
            if down is _UNSET:
                problems.append(f"{name}: 최상위 `down_revision` 선언(문자열·None·튜플)을 읽지 못했다")
                continue
            if revision in revisions:
                problems.append(f"{name}: revision {revision!r}가 {revisions[revision]}와 중복된다")
                continue
            revisions[revision] = name
            downs[revision] = () if down is None else ((down,) if isinstance(down, str) else down)
            if len(revision) > config.width:
                problems.append(f"{name}: revision id {len(revision)}자 > alembic_version.version_num "
                                f"폭 {config.width} — stamp에서 StringDataRightTruncationError로 죽는다")
    if not modules and not problems:
        problems.append("migration 모듈을 하나도 찾지 못했다 — versions 경로를 확인한다")
    for revision, parents in downs.items():
        for parent in parents:
            if parent not in revisions:
                problems.append(f"{revisions[revision]}: down_revision {parent!r}가 선언된 revision이 아니다")
    if config.single_head and downs:
        referenced = {parent for parents in downs.values() for parent in parents}
        heads = sorted(revision for revision in downs if revision not in referenced)
        if len(heads) != 1:
            problems.append(f"head가 {len(heads)}개다 — merge revision이 필요하다: {heads[:5]}")
    return problems


def check_path_literals(root: Path, config: Config) -> tuple[int, list[str]]:
    if not config.scan:
        return 0, []
    alembic = re.escape(config.alembic_root)
    dirs = "(" + "|".join(re.escape(d) for d in sorted(config.path_dirs, key=len, reverse=True)) + ")"
    quote = "[\"']"
    leaf = r"([^\"']+\.(?:py|sql))"
    patterns = (
        re.compile(rf"{quote}{alembic}{quote}\s*/\s*{quote}{dirs}{quote}\s*/\s*{quote}{leaf}{quote}"),
        re.compile(rf"{quote}{alembic}/{dirs}/{leaf}{quote}"),
        re.compile(rf"(?<![\"'/\w]){alembic}/{dirs}/([\w.\-*]+\.(?:py|sql))"),
    )
    checked = 0
    missing: dict[str, list[str]] = {}
    unreadable: list[str] = []
    for scan in config.scan:
        base = root / scan
        if not base.exists():
            unreadable.append(f"{scan}: scan 경로가 없다")
            continue
        files = [base] if base.is_file() else sorted(
            p for p in base.rglob("*") if p.is_file() and p.suffix in config.suffixes)
        for path in files:
            if any(part in (".git", "node_modules", "__pycache__", ".venv")
                   for part in path.relative_to(root).parts):
                continue
            try:
                collapsed = re.sub(r"\s+", " ", path.read_text(encoding="utf-8"))
            except UnicodeDecodeError:
                unreadable.append(f"{path.relative_to(root).as_posix()}: UTF-8이 아니라 경로 리터럴을 볼 수 없다")
                continue
            for pattern in patterns:
                for directory, name in pattern.findall(collapsed):
                    if "{" in name or "*" in name:
                        continue  # f-string 보간·glob은 정적으로 풀 수 없다
                    checked += 1
                    if not (root / config.alembic_root / directory / name).is_file():
                        missing.setdefault(path.relative_to(root).as_posix(), []).append(
                            f"{config.alembic_root}/{directory}/{name}")
    problems = unreadable + [
        f"{source}: 존재하지 않는 alembic 파일을 가리킨다: {', '.join(sorted(set(names)))}"
        for source, names in sorted(missing.items())]
    return checked, problems


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="alembic migration 규약 검사")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--config", help=f"저장소 상대 TOML(기본 {DEFAULT_CONFIG}, 없으면 기본값)")
    parser.add_argument("--require-path-literals", action="store_true",
                        help="scan에서 경로 리터럴을 하나도 못 찾으면 실패")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        config = load_config(root, args.config)
    except ConfigError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    problems = check_revisions(root, config)
    checked, literal_problems = check_path_literals(root, config)
    problems += literal_problems
    if (args.require_path_literals or config.require_path_literals) and config.scan and not checked:
        problems.append("경로 리터럴을 하나도 찾지 못했다 — 표기가 바뀌었다면 설정을 고친다")
    for problem in problems:
        print(problem, file=sys.stderr)
    if not problems:
        print(f"alembic 규약 통과 (경로 리터럴 {checked}건 확인)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
