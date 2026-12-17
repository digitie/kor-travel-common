# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-map@b4489a1d7f75d4784286048c20edd6677270133b scripts/assemble_fragments.py
# Derived-From: kor-travel-map@b4489a1d7f75d4784286048c20edd6677270133b scripts/check_fragment_policy.py
# Derived-From: pinvi@d64c3fe189415a18c0de53fef9e7026f999495bc scripts/assemble_fragments.py
# Derived-From: kor-travel-transport@2a85eb67fc261f49c49db245dca800849a474381 scripts/check_fragment_policy.py
# Modified: 2026-12-17 — 저장소별 사본을 설정 파일 하나로 고르는 단일 도구로 합쳤다.
"""journal·CHANGELOG 조각을 검사하고 정본에 머지 순서로 접는다.

PR은 정본 문서(`docs/journal.md`·`CHANGELOG.md`)를 직접 고치지 않고 조각 디렉터리에 새
파일 하나를 더한다. 열린 PR끼리 정본 머리 줄을 다투지 않게 하기 위해서다. 정본에 접는 일은
갓 받은 기준 브랜치에서 딴 별도 접기 PR이 한다.

    python tools/fragments.py --root <repo> status          # 무엇이 어디로 접힐지
    python tools/fragments.py --root <repo> check           # 조각 형식만
    python tools/fragments.py --root <repo> print journal   # 접힐 블록 미리보기
    python tools/fragments.py --root <repo> policy --base <sha>  # PR diff 규칙
    python tools/fragments.py --root <repo> apply           # 정본에 접고 조각 삭제

저장소마다 다른 규칙(대상·첫 줄 형식·삽입 위치·직접 편집 판정·동반 문서)은
`--config`의 TOML이 정한다(기본 `docs/fragments.toml`, 없으면 기본값). 키 정의는
`docs/runbooks/repo-tooling.md` §2가 정본이다.

순서는 main에 들어온 순서다: 기준 ref의 first-parent 이력에서 조각을 더한 커밋의 순번.
같은 커밋이면 이름 순, 아직 커밋되지 않은 조각은 가장 새것이다. 표준 라이브러리만 쓴다.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
import fnmatch
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tomllib


DEFAULT_CONFIG = "docs/fragments.toml"
FRAGMENT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\.md")
IGNORED_NAMES = frozenset({"README.md", ".gitkeep"})
_CONFLICT = re.compile(r"^(?:<{7}|\|{7}|={7}|>{7})(?: |$)")
_FENCE_OPEN = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_H1 = re.compile(r"^ {0,3}#(?:[ \t]|$)")
_H2_LINE = re.compile(r"^## ")
_ADDED_HEADING = re.compile(r"^ {0,3}##(?:[ \t]|$)")  # 항목 제목(문서 제목 `# `은 제외)
_ANY_HEADING = re.compile(r"^ {0,3}#{1,6}(?:[ \t]|$)")
_BULLET = re.compile(r"^- \S")
_TOP_BULLET = re.compile(r"^- ")
_ANY_TOP_BULLET = re.compile(r"^ ?(?:[-*+]|\d{1,9}[.)])(?:[ \t]|$)")
_SETEXT = re.compile(r"^ {0,3}-+[ \t]*$")  # setext 2단계 제목 밑줄
_ENTRY_HEADING = re.compile(r"^ {0,3}##(?:[ \t]|$)")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")

KINDS = ("entries", "bullets")
INSERTS = ("after-h1", "top", "section")
DIRECT_EDITS = ("forbid", "headings", "bullets", "allow")
COMPANION_RULES = ("free", "no-new-headings", "standalone")


class ConfigError(ValueError):
    """설정 파일 형식 오류(exit 2)."""


class FragmentError(ValueError):
    """조각·정책 위반(exit 1)."""


@dataclass(frozen=True)
class Target:
    name: str
    directory: str
    document: str
    kind: str = "entries"
    first_line: str = r"^## \S"
    date: bool = False
    insert: str = "after-h1"
    section: str = ""
    max_bytes: int = 0
    direct_edit: str = "headings"
    archive_prefix: str = ""


@dataclass(frozen=True)
class Companion:
    path: str
    rule: str = "free"
    non_empty: bool = False


@dataclass(frozen=True)
class Config:
    targets: tuple[Target, ...]
    companions: tuple[Companion, ...] = ()
    base: str = "origin/main"
    require_head_at_base: bool = True
    require_branch: bool = True
    verify_fold: bool = True
    require_fragment: tuple[str, ...] = ()
    fragment_exempt: tuple[str, ...] = ()
    protected_branches: tuple[str, ...] = field(default=("main", "master"))


DEFAULT = Config(
    targets=(Target("journal", "docs/journal.d", "docs/journal.md"),),
    companions=(Companion("docs/resume.md"),),
)


# ── 설정 ────────────────────────────────────────────────────────────────


def _relative(value: object, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise ConfigError(f"{label}: 저장소 상대 경로 문자열이 필요하다")
    path = PurePosixPath(value)
    if ("\\" in value or ":" in value or path.is_absolute()
            or any(part in ("", ".", "..") for part in value.split("/"))):
        raise ConfigError(f"{label}: 정규 POSIX 상대 경로가 아니다")
    return value


def _take(table: dict, label: str, spec: dict[str, type]) -> dict:
    unknown = sorted(set(table) - set(spec))
    if unknown:
        raise ConfigError(f"{label}: 알 수 없는 키 {unknown}")
    for key, kind in spec.items():
        if key in table and (not isinstance(table[key], kind)
                             or (kind is int and isinstance(table[key], bool))):
            raise ConfigError(f"{label}.{key}: {kind.__name__} 형식이 아니다")
    return table


def _choice(value: str, choices: tuple[str, ...], label: str) -> str:
    if value not in choices:
        raise ConfigError(f"{label}: {choices} 중 하나여야 한다")
    return value


def _regex(value: str, label: str) -> str:
    try:
        re.compile(value)
    except re.error as error:
        raise ConfigError(f"{label}: 정규식 오류 {error}") from None
    return value


def parse_config(data: dict) -> Config:
    _take(data, "config", {"version": int, "apply": dict, "policy": dict,
                           "target": list, "companion": list})
    if data.get("version") != 1:
        raise ConfigError("config.version은 1이어야 한다")
    apply = _take(dict(data.get("apply", {})), "apply", {
        "base": str, "require_head_at_base": bool, "require_branch": bool,
        "protected_branches": list})
    policy = _take(dict(data.get("policy", {})), "policy", {
        "verify_fold": bool, "require_fragment": list, "fragment_exempt": list})
    raw_targets = data.get("target")
    if not raw_targets:
        raise ConfigError("target이 하나 이상 필요하다")
    targets: list[Target] = []
    for index, raw in enumerate(raw_targets):
        label = f"target[{index}]"
        if not isinstance(raw, dict):
            raise ConfigError(f"{label}: 표여야 한다")
        _take(raw, label, {"name": str, "directory": str, "document": str, "kind": str,
                           "first_line": str, "date": bool, "insert": str, "section": str,
                           "max_bytes": int, "direct_edit": str, "archive_prefix": str})
        for key in ("name", "directory", "document"):
            if key not in raw:
                raise ConfigError(f"{label}.{key}가 없다")
        if not re.fullmatch(r"[a-z][a-z0-9-]*", raw["name"]):
            raise ConfigError(f"{label}.name: 소문자·숫자·- 만 허용")
        target = Target(
            name=raw["name"],
            directory=_relative(raw["directory"], f"{label}.directory"),
            document=_relative(raw["document"], f"{label}.document"),
            kind=_choice(raw.get("kind", "entries"), KINDS, f"{label}.kind"),
            first_line=_regex(raw.get("first_line", r"^## \S"), f"{label}.first_line"),
            date=raw.get("date", False),
            insert=_choice(raw.get("insert", "after-h1"), INSERTS, f"{label}.insert"),
            section=_regex(raw.get("section", ""), f"{label}.section"),
            max_bytes=raw.get("max_bytes", 0),
            direct_edit=_choice(raw.get("direct_edit", "headings"), DIRECT_EDITS,
                                f"{label}.direct_edit"),
            archive_prefix=(_relative(raw["archive_prefix"], f"{label}.archive_prefix")
                            if raw.get("archive_prefix") else ""),
        )
        if target.insert == "section" and not target.section:
            raise ConfigError(f"{label}: insert=section에는 section 정규식이 필요하다")
        if target.kind == "bullets" and target.insert == "after-h1":
            raise ConfigError(f"{label}: bullets 조각은 top 또는 section에만 얹는다")
        if target.max_bytes < 0:
            raise ConfigError(f"{label}.max_bytes는 0 이상")
        targets.append(target)
    _unique([t.name for t in targets], "target.name")
    _unique([t.directory for t in targets], "target.directory")
    _unique([t.document for t in targets], "target.document")
    companions: list[Companion] = []
    for index, raw in enumerate(data.get("companion", [])):
        label = f"companion[{index}]"
        if not isinstance(raw, dict) or "path" not in raw:
            raise ConfigError(f"{label}: path가 있는 표여야 한다")
        _take(raw, label, {"path": str, "rule": str, "non_empty": bool})
        companions.append(Companion(
            path=_relative(raw["path"], f"{label}.path"),
            rule=_choice(raw.get("rule", "free"), COMPANION_RULES, f"{label}.rule"),
            non_empty=raw.get("non_empty", False)))
    _unique([c.path for c in companions] + [t.document for t in targets], "문서 경로")
    directories = [t.directory for t in targets]
    for directory in directories:
        for other in directories:
            if other != directory and (other + "/").startswith(directory + "/"):
                raise ConfigError(f"조각 디렉터리가 겹친다: {directory}, {other}")
        for path in [t.document for t in targets] + [c.path for c in companions]:
            if path.startswith(directory + "/"):
                raise ConfigError(f"{path}: 문서를 조각 디렉터리 안에 둘 수 없다")
    names = {t.name for t in targets}
    required = tuple(policy.get("require_fragment", []))
    if any(not isinstance(name, str) or name not in names for name in required):
        raise ConfigError("policy.require_fragment: 정의된 target 이름 목록이어야 한다")
    exempt = tuple(policy.get("fragment_exempt", []))
    if any(not isinstance(glob, str) or not glob for glob in exempt):
        raise ConfigError("policy.fragment_exempt: glob 문자열 목록이어야 한다")
    protected = tuple(apply.get("protected_branches", ["main", "master"]))
    if any(not isinstance(name, str) or not name for name in protected):
        raise ConfigError("apply.protected_branches: 브랜치 이름 목록이어야 한다")
    return Config(
        targets=tuple(targets),
        companions=tuple(companions),
        base=apply.get("base", "origin/main"),
        require_head_at_base=apply.get("require_head_at_base", True),
        require_branch=apply.get("require_branch", True),
        verify_fold=policy.get("verify_fold", True),
        require_fragment=required,
        fragment_exempt=exempt,
        protected_branches=protected,
    )


def _unique(values: list[str], label: str) -> None:
    if len(set(values)) != len(values):
        raise ConfigError(f"{label}이 중복된다")


def has_link(root: Path, relative: str) -> bool:
    """root 아래 경로의 어느 구성요소든 심볼릭 링크인가."""
    current = root
    for part in relative.split("/"):
        current = current / part
        if current.is_symlink():
            return True
    return False


def config_from_text(text: str, label: str) -> Config:
    try:
        return parse_config(tomllib.loads(text))
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f"{label}: TOML을 읽지 못했다 ({error})") from None


def load_config(root: Path, path: str | None) -> Config:
    explicit = path is not None
    relative = _relative(path or DEFAULT_CONFIG, "--config")
    source = root / relative
    if has_link(root, relative):
        raise ConfigError(f"{relative}: 심볼릭 링크 경로 금지")
    if not source.is_file():
        if explicit:
            raise ConfigError(f"설정 파일이 없다: {relative}")
        return DEFAULT
    try:
        return config_from_text(source.read_text(encoding="utf-8"), relative)
    except UnicodeDecodeError:
        raise ConfigError(f"{relative}: UTF-8이 아니다") from None


# ── git ─────────────────────────────────────────────────────────────────


def git_bytes(root: Path, *args: str) -> bytes:
    result = subprocess.run(["git", "-C", str(root), "-c", "core.quotepath=off", *args],
                            capture_output=True)
    if result.returncode:
        message = result.stderr.decode("utf-8", "replace").strip().splitlines()
        raise FragmentError(f"git {args[0]} 실패: {message[-1] if message else result.returncode}")
    return result.stdout


def git(root: Path, *args: str) -> str:
    return git_bytes(root, *args).decode("utf-8")


def blob_mode(root: Path, ref: str, path: str) -> str | None:
    """ref 트리에서 경로의 mode(예: 100644). 없으면 None."""
    listing = git_bytes(root, "ls-tree", "-z", ref, "--", path).split(b"\0")[0]
    return listing.split(b" ", 1)[0].decode() if listing else None


def is_shallow(root: Path) -> bool:
    return git(root, "rev-parse", "--is-shallow-repository").strip() != "false"


def show(root: Path, ref: str, path: str) -> str | None:
    """ref의 파일 내용. 없으면 None."""
    result = subprocess.run(["git", "-C", str(root), "cat-file", "blob", f"{ref}:{path}"],
                            capture_output=True)
    if result.returncode:
        return None
    try:
        return result.stdout.decode("utf-8")
    except UnicodeDecodeError:
        raise FragmentError(f"{ref}:{path}: UTF-8이 아니다") from None


# ── 조각 ────────────────────────────────────────────────────────────────


def is_fragment_path(target: Target, path: str) -> bool:
    prefix = target.directory + "/"
    name = path[len(prefix):] if path.startswith(prefix) else ""
    return bool(name) and "/" not in name and name.endswith(".md") and name not in IGNORED_NAMES


def validate_text(target: Target, name: str, text: str) -> list[str]:
    """조각 하나의 형식 결함(비면 통과)."""
    problems: list[str] = []
    if text.startswith("\ufeff"):
        problems.append(f"{name}: BOM 금지")
    if "\r" in text:
        problems.append(f"{name}: 줄끝은 LF만")
    if "\0" in text:
        problems.append(f"{name}: NUL 문자 금지")
    lines = text.split("\n")
    first = next((line for line in lines if line.strip()), None)
    if first is None:
        return [*problems, f"{name}: 비어 있다"]
    if target.kind == "entries":
        if not re.match(target.first_line, first):
            problems.append(f"{name}: 첫 줄이 형식({target.first_line})과 다르다")
        if target.date:
            found = _DATE.search(first)
            try:
                date.fromisoformat(found.group(0) if found else "")
            except ValueError:
                problems.append(f"{name}: 첫 줄에 유효한 YYYY-MM-DD 날짜가 없다")
    else:
        if not _BULLET.match(first):
            problems.append(f"{name}: 첫 줄은 '- ' 불릿이어야 한다")
        for number, line in enumerate(text.strip("\n").split("\n"), start=1):
            if not line.strip():
                problems.append(f"{name}:{number}: 불릿 조각에 빈 줄 금지")
    fence = ""
    for number, line in enumerate(lines, start=1):
        if _CONFLICT.match(line):
            problems.append(f"{name}:{number}: 충돌 마커")
        if fence:
            stripped = line.lstrip(" ")
            if (len(line) - len(stripped) <= 3 and stripped.rstrip() and
                    set(stripped.rstrip()) == {fence[0]} and len(stripped.rstrip()) >= len(fence)):
                fence = ""
            continue
        opened = _FENCE_OPEN.match(line)
        if opened:
            fence = opened.group(1)
            continue
        if target.kind == "entries" and _H1.match(line):
            problems.append(f"{name}:{number}: '# ' 제목 금지(정본 제목과 섞인다)")
        if target.kind == "bullets" and _ANY_HEADING.match(line):
            problems.append(f"{name}:{number}: 불릿 조각에 제목 금지")
    if fence:
        problems.append(f"{name}: 닫히지 않은 코드 fence")
    return problems


def read_fragments(root: Path, target: Target) -> dict[str, str]:
    """작업 트리의 조각 {저장소 상대 경로: 본문}. 형식 결함이 있으면 FragmentError."""
    directory = root / target.directory
    if has_link(root, target.directory):
        raise FragmentError(f"{target.directory}: 심볼릭 링크 경로 금지")
    if not directory.exists():
        return {}
    if not directory.is_dir():
        raise FragmentError(f"{target.directory}: 디렉터리가 아니다")
    items: dict[str, str] = {}
    problems: list[str] = []
    for path in sorted(directory.iterdir()):
        name = path.name
        if name in IGNORED_NAMES and not path.is_symlink() and path.is_file():
            continue
        if path.is_symlink() or not path.is_file():
            problems.append(f"{name}: 일반 파일만 허용")
            continue
        if not FRAGMENT_NAME.fullmatch(name):
            problems.append(f"{name}: 이름은 [A-Za-z0-9][A-Za-z0-9._-]*.md")
            continue
        try:
            text = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            problems.append(f"{name}: UTF-8이 아니다")
            continue
        problems += validate_text(target, name, text)
        items[f"{target.directory}/{name}"] = text
    folded = [name.casefold() for name in items]
    if len(set(folded)) != len(folded):
        problems.append(f"{target.directory}: 대소문자만 다른 조각 이름")
    if problems:
        raise FragmentError("\n".join(problems))
    return items


def merge_ranks(root: Path, ref: str, directory: str) -> dict[str, int]:
    """조각 경로 → ref first-parent 이력에서 추가된 커밋의 순번(0 = 가장 새것)."""
    output = git(root, "log", "--first-parent", "--diff-merges=first-parent", "--no-renames",
                 "--diff-filter=A", "--name-only", "--format=%x00", ref, "--", directory)
    ranks: dict[str, int] = {}
    for rank, chunk in enumerate(output.split("\0")[1:]):
        for line in chunk.splitlines():
            if line.strip():
                ranks.setdefault(line.strip(), rank)
    return ranks


def ordered(root: Path, ref: str, target: Target, paths: list[str]) -> list[str]:
    """새것이 앞에 오도록 정렬. 미커밋 조각이 가장 앞이다."""
    if not paths:
        return []
    ranks = merge_ranks(root, ref, target.directory)
    return sorted(paths, key=lambda path: (ranks.get(path, -1), PurePosixPath(path).name))


def render_block(target: Target, bodies: list[str]) -> str:
    parts = [body.strip("\n") for body in bodies]
    if not parts:
        return ""
    if target.kind == "entries":
        return "\n\n".join(parts) + "\n\n"
    return "\n".join(parts) + "\n"


def assemble(target: Target, document: str, block: str) -> str:
    """정본 문서에 블록을 얹은 결과."""
    if not block:
        return document
    if target.insert == "top":
        return block + document
    if target.insert == "after-h1":
        rest = document.removeprefix("\ufeff").lstrip("\n")
        first, newline, remainder = rest.partition("\n")
        if first.startswith("# "):
            return first + "\n\n" + block + (remainder.lstrip("\n") if newline else "")
        return block + rest
    lines = document.removeprefix("\ufeff").split("\n")
    index = next((i for i, line in enumerate(lines) if _H2_LINE.match(line)), None)
    if index is None or not re.match(target.section, lines[index]):
        found = "없다" if index is None else f"{lines[index][:60]!r}다"
        raise FragmentError(f"{target.document}: 첫 '## ' 절이 section 형식이 아니라 {found} — "
                            "릴리스를 자른 뒤면 새 절을 먼저 만든다")
    start = index + 1
    while start < len(lines) and not lines[start].strip():
        start += 1
    head = "\n".join(lines[:index + 1]) + "\n\n"
    rest = "\n".join(lines[start:])
    if target.kind == "bullets" and rest and not _TOP_BULLET.match(lines[start]):
        return head + block + "\n" + rest
    return head + block + rest


# ── 명령 ────────────────────────────────────────────────────────────────


def collect(root: Path, config: Config) -> dict[str, dict[str, str]]:
    problems: list[str] = []
    result: dict[str, dict[str, str]] = {}
    for target in config.targets:
        try:
            result[target.name] = read_fragments(root, target)
        except FragmentError as error:
            problems.append(str(error))
    if problems:
        raise FragmentError("\n".join(problems))
    return result


def cmd_status(root: Path, config: Config) -> list[str]:
    fragments = collect(root, config)
    lines: list[str] = []
    for target in config.targets:
        paths = ordered(root, "HEAD", target, list(fragments[target.name]))
        lines.append(f"{target.document} ← {len(paths)}개 (새것부터)")
        lines += [f"  {path}" for path in paths]
    return lines


def cmd_print(root: Path, config: Config, name: str) -> str:
    target = next((t for t in config.targets if t.name == name), None)
    if target is None:
        raise ConfigError(f"알 수 없는 target: {name}")
    items = collect(root, config)[name]
    return render_block(target, [items[p] for p in ordered(root, "HEAD", target, list(items))])


def cmd_apply(root: Path, config: Config, base: str) -> list[str]:
    if git(root, "rev-parse", "--is-shallow-repository").strip() != "false":
        raise FragmentError("shallow clone이다 — 전체 이력이 필요하다(`git fetch --unshallow`)")
    head = git(root, "rev-parse", "HEAD").strip()
    try:
        base_commit = git(root, "rev-parse", "--verify", "--end-of-options", base + "^{commit}").strip()
    except FragmentError:
        raise FragmentError(f"기준 {base!r}를 찾지 못했다 — `git fetch origin main` 또는 --base") from None
    if config.require_head_at_base:
        if head != base_commit:
            raise FragmentError(f"HEAD가 {base}와 다르다 — 갓 받은 {base}에서 접기 브랜치를 새로 딴다")
    else:
        merge_base = git(root, "merge-base", "HEAD", base_commit).strip()
        if git(root, "rev-list", "--first-parent", "--merges", f"{merge_base}..HEAD").split():
            raise FragmentError(f"접기 브랜치에 {base} 밖 merge 커밋이 있다 — 머지 순서가 뭉개진다")
    if config.require_branch:
        branch = git(root, "branch", "--show-current").strip()
        if not branch or branch in config.protected_branches:
            raise FragmentError("접기 전용 브랜치에서만 접는다")
    if git(root, "status", "--porcelain", "--untracked-files=all"):
        raise FragmentError("작업 트리가 깨끗하지 않다")
    fragments = collect(root, config)
    plans: list[tuple[Target, list[str], str]] = []
    errors: list[str] = []
    for target in config.targets:
        items = fragments[target.name]
        if not items:
            continue
        tracked = set(git(root, "ls-files", "-z", "--", target.directory).split("\0")) - {""}
        if not set(items) <= tracked:
            errors.append(f"{target.directory}: 추적되지 않은 조각이 있다")
            continue
        document = root / target.document
        if has_link(root, target.document) or not document.is_file():
            errors.append(f"{target.document}: 일반 파일이 아니다")
            continue
        paths = ordered(root, "HEAD", target, list(items))
        try:
            text = assemble(target, document.read_text(encoding="utf-8"),
                            render_block(target, [items[p] for p in paths]))
        except FragmentError as error:
            errors.append(str(error))
            continue
        size = len(text.encode("utf-8"))
        if target.max_bytes and size > target.max_bytes:
            errors.append(f"{target.document}: 접으면 {size:,} bytes > {target.max_bytes:,} — "
                          "먼저 archive로 분리한다")
            continue
        plans.append((target, paths, text))
    if errors:
        raise FragmentError("\n".join(errors))
    staged: list[tuple[Path, Path]] = []
    try:
        for target, _, text in plans:
            document = root / target.document
            temporary = document.with_name(f".{document.name}.fragments.tmp")
            with temporary.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(text)
            staged.append((temporary, document))
    except OSError:
        for temporary, _ in staged:
            temporary.unlink(missing_ok=True)
        raise
    for temporary, document in staged:
        os.replace(temporary, document)
    report: list[str] = []
    for target, paths, _ in plans:
        for path in paths:
            (root / path).unlink()
        report.append(f"{target.document}: 조각 {len(paths)}개를 접었다")
    return report or ["접을 조각이 없다"]


@dataclass(frozen=True)
class PatchStat:
    headings: tuple[str, ...] = ()
    added_bullets: int = 0
    deleted_bullets: int = 0
    added: tuple[str, ...] = ()
    deleted: tuple[str, ...] = ()


_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def patch_stat(patch: str, head_text: str | None = None) -> PatchStat:
    """`-U0` diff의 더한 제목(ATX `#`·`##` 들여쓰기 3칸까지, setext)·최상위 목록 항목
    (`-`·`*`·`+`·`1.`·`1)`)·추가/삭제 줄.

    setext 밑줄의 윗줄은 `-U0` diff에 없을 수 있으므로 `head_text`(HEAD 파일)에서 읽는다.
    """
    head_lines = head_text.split("\n") if head_text is not None else []
    headings: list[str] = []
    added: list[str] = []
    deleted: list[str] = []
    bullets_added = bullets_deleted = 0
    in_hunk = False
    number = 0
    for line in patch.splitlines():
        hunk = _HUNK.match(line)
        if hunk:
            in_hunk = True
            number = int(hunk.group(1))
            continue
        if not in_hunk or line.startswith("\\"):
            continue
        if line.startswith("+"):
            previous = (head_lines[number - 2] if 2 <= number <= len(head_lines) + 1
                        else (added[-1] if added else ""))
            if (_SETEXT.match(line[1:]) and previous.strip() and not _ANY_TOP_BULLET.match(previous)
                    and not _ADDED_HEADING.match(previous) and not _SETEXT.match(previous)):
                headings.append(previous.strip())
            number += 1
            added.append(line[1:])
            if _ADDED_HEADING.match(line[1:]):
                headings.append(line[1:].strip())
            bullets_added += bool(_ANY_TOP_BULLET.match(line[1:]))
        elif line.startswith("-"):
            deleted.append(line[1:])
            bullets_deleted += bool(_ANY_TOP_BULLET.match(line[1:]))
    return PatchStat(tuple(headings), bullets_added, bullets_deleted, tuple(added), tuple(deleted))


def parse_name_status(output: str) -> list[tuple[str, str]]:
    fields = output.split("\0")
    changes: list[tuple[str, str]] = []
    index = 0
    while index + 1 < len(fields) and fields[index]:
        changes.append((fields[index][:1], fields[index + 1]))
        index += 2
    return changes


def policy_config(root: Path, config: Config, path: str | None, start: str) -> Config:
    """PR이 자기 규칙을 고쳐 통과하지 못하게 merge-base 시점의 설정을 쓴다(없으면 HEAD 설정)."""
    relative = _relative(path or DEFAULT_CONFIG, "--config")
    if blob_mode(root, start, relative) not in ("100644", "100755"):
        return config
    text = show(root, start, relative)
    return config_from_text(text or "", f"{start[:12]}:{relative}")


def _regular(root: Path, ref: str, path: str) -> bool:
    return blob_mode(root, ref, path) in ("100644", "100755")


def _is_under(path: str, document: str) -> bool:
    return PurePosixPath(path).is_relative_to(PurePosixPath(document).parent)


def _archive_split(root: Path, target: Target, start: str, status: dict[str, str],
                   stat: PatchStat, allowed: set[str]) -> bool:
    """정본에서 지운 줄이 같은 PR의 새 archive 파일로 옮겨졌을 뿐인가.

    - PR에는 정본·새 archive·동반 문서·새 조각만 있다.
    - 정본에 더한 줄은 같은 PR에서 지운 줄의 재배치이거나, 새 archive 파일을 링크하는 인덱스 줄이다.
    - 재배치를 뺀 나머지 지운 줄은 모두 새 archive 파일에 있고, archive의 항목 제목(`## `)은
      전부 그렇게 옮긴 줄이다(위조 항목 금지). archive 머리말 산문은 허용한다.
    """
    if not target.archive_prefix:
        return False
    archives = [p for p, code in status.items() if code == "A" and p.startswith(target.archive_prefix)]
    if not archives or len(stat.deleted) <= len(stat.added):
        return False
    if any(p not in {target.document, *archives, *allowed} for p in status):
        return False
    available = Counter(line for line in stat.deleted if line.strip())
    for line in stat.added:
        if not line.strip():
            continue
        if available[line]:
            available[line] -= 1
        elif (not _ADDED_HEADING.match(line.lstrip("> "))
              and any(f"]({PurePosixPath(a).relative_to(PurePosixPath(target.document).parent)})" in line
                      or f"]({a})" in line for a in archives if _is_under(a, target.document))):
            continue  # 새 archive 파일을 가리키는 인덱스 줄
        else:
            return False
    if stat.headings and any(h not in {d.strip() for d in stat.deleted} for h in stat.headings):
        return False
    moved = Counter(available)
    archived = Counter()
    for path in archives:
        for line in (show(root, "HEAD", path) or "").split("\n"):
            archived[line] += 1
            if _ENTRY_HEADING.match(line) and archived[line] > moved[line]:
                return False
    return all(archived[line] >= count for line, count in moved.items() if count > 0)


def cmd_policy(root: Path, config: Config, base: str, config_path: str | None = None) -> list[str]:
    """`merge-base(base, HEAD)..HEAD` diff 규칙 위반 목록."""
    collect(root, config)  # HEAD 조각 형식
    if is_shallow(root):
        raise FragmentError("shallow clone이다 — 머지 순서를 믿을 수 없다(fetch-depth: 0)")
    try:
        start = git(root, "merge-base", base, "HEAD").strip()
    except FragmentError:
        raise FragmentError(f"기준 {base!r}와의 merge-base를 찾지 못했다 — fetch-depth: 0") from None
    relative = _relative(config_path or DEFAULT_CONFIG, "--config")
    head_config = config
    config = policy_config(root, config, config_path, start)
    if config is not head_config:
        collect(root, config)  # 기준 설정으로도 HEAD 조각 형식을 본다
    changes = parse_name_status(git(root, "diff", "--name-status", "-z", "--no-renames", start, "HEAD"))
    status = {path: code for code, path in changes}
    problems: list[str] = []
    if relative in status and _regular(root, start, relative) and set(status) != {relative}:
        problems.append(f"{relative}: 조각 설정 변경은 다른 변경과 섞지 않는 단독 PR로 한다")
    deleted: dict[str, list[str]] = {t.name: [] for t in config.targets}
    added: dict[str, int] = {t.name: 0 for t in config.targets}
    added_paths: set[str] = set()
    for code, path in changes:
        target = next((t for t in config.targets if is_fragment_path(t, path)), None)
        if target is None:
            continue
        if code == "A" and _regular(root, "HEAD", path):
            added[target.name] += 1
            added_paths.add(path)
        elif code == "D":
            deleted[target.name].append(path)
        else:
            problems.append(f"{path}: main에 이미 있는 조각을 고쳤다(또는 일반 파일이 아니다) — "
                            "새 이름의 조각을 더한다")
    documents = {t.document: t for t in config.targets}
    companions = {c.path: c for c in config.companions}
    for path in [*documents, *companions]:
        code = status.get(path)
        if code is None:
            continue
        if code == "D":
            problems.append(f"{path}: 삭제할 수 없다")
        elif code not in ("A", "M") or not _regular(root, "HEAD", path):
            problems.append(f"{path}: 일반 파일이어야 한다(링크·형식 변경 금지)")
    for companion in config.companions:
        if companion.non_empty and status.get(companion.path) != "D":
            text = show(root, "HEAD", companion.path) if _regular(root, "HEAD", companion.path) else None
            if text is None or not text.strip():
                problems.append(f"{companion.path}: 비어 있거나 없다")
    fold = any(deleted.values())
    if fold:
        allowed = set(documents) | set(companions) | {p for ps in deleted.values() for p in ps}
        extra = sorted(path for path in status if path not in allowed)
        if extra:
            problems.append("접기 PR에는 정본·동반 문서·지운 조각만 담는다 — 다른 변경: "
                            + ", ".join(extra[:5]) + (" …" if len(extra) > 5 else ""))
        elif config.verify_fold:
            problems += _verify_fold(root, config, start, deleted, status)
        return problems
    standalone = {c.path for c in config.companions if c.rule == "standalone"}
    if status and set(status) <= standalone | {relative}:
        return problems  # 동반 문서·설정 단독 PR은 조각 요구에서 면제
    for path, code in status.items():
        if path in standalone and code != "A":  # 처음 만드는 PR은 다른 변경과 함께 둘 수 있다
            problems.append(f"{path}: 단독 PR에서만 고친다 — 다른 변경과 분리한다")
    for path, target in documents.items():
        if status.get(path) not in ("A", "M"):
            continue
        stat = patch_stat(git(root, "diff", "--no-renames", "-U0", start, "HEAD", "--", path),
                          show(root, "HEAD", path))
        split = (target.direct_edit in ("forbid", "headings")
                 and _archive_split(root, target, start, status, stat, set(companions) | added_paths))
        fragment_hint = f"{target.directory}/<브랜치>.md 조각에 쓴다"
        if target.direct_edit == "forbid" and not split:
            problems.append(f"{path}: 정본은 접기·archive 분리 PR에서만 바꾼다 — {fragment_hint}")
        elif target.direct_edit == "headings" and stat.headings and not split:
            problems.append(f"{path}에 항목 제목(## )을 더했다 — {fragment_hint}")
        elif target.direct_edit == "bullets" and stat.added_bullets > stat.deleted_bullets:
            problems.append(f"{path}에 최상위 불릿을 더했다 — {fragment_hint}")
    for path, companion in companions.items():
        if companion.rule == "no-new-headings" and status.get(path) in ("A", "M"):
            stat = patch_stat(git(root, "diff", "--no-renames", "-U0", start, "HEAD", "--", path),
                              show(root, "HEAD", path))
            if stat.headings:
                problems.append(f"{path}에 항목 제목(## )을 더했다 — PR별 블록은 조각에 쓴다")
    if config.require_fragment and status and not all(
            any(fnmatch.fnmatchcase(path, glob) for glob in config.fragment_exempt) for path in status):
        for name in config.require_fragment:
            if not added[name]:
                target = next(t for t in config.targets if t.name == name)
                problems.append(f"{target.directory}/에 이번 PR의 조각을 더한다")
    return problems


def _verify_fold(root: Path, config: Config, start: str, deleted: dict[str, list[str]],
                 status: dict[str, str]) -> list[str]:
    problems: list[str] = []
    for target in config.targets:
        removed = deleted[target.name]
        before = show(root, start, target.document)
        after = show(root, "HEAD", target.document)
        if not removed:
            if target.document in status:
                problems.append(f"{target.document}: 접은 조각이 없는데 정본이 바뀌었다")
            continue
        listing = git(root, "ls-tree", "-r", "--name-only", "-z", start, "--", target.directory)
        original = [p for p in listing.split("\0") if p and is_fragment_path(target, p)]
        order = ordered(root, start, target, original)
        if set(order[len(order) - len(removed):]) != set(removed):
            problems.append(f"{target.directory}: 가장 오래된 조각부터 연속으로 접는다")
            continue
        bodies = [show(root, start, path) or "" for path in order if path in set(removed)]
        try:
            expected = assemble(target, before or "", render_block(target, bodies))
        except FragmentError as error:
            problems.append(str(error))
            continue
        if target.max_bytes and len(expected.encode("utf-8")) > target.max_bytes:
            problems.append(f"{target.document}: 접은 결과가 {target.max_bytes:,} bytes를 넘는다 — 먼저 archive로 분리한다")
        if after != expected or not _regular(root, "HEAD", target.document):
            problems.append(f"{target.document}: 지운 조각을 머지 순서대로 접은 결과와 다르다 — "
                            "`fragments.py apply`로 다시 접는다")
    return problems


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="소비 저장소 루트")
    parser.add_argument("--config", help=f"저장소 상대 TOML(기본 {DEFAULT_CONFIG}, 없으면 기본값)")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("status", help="접힐 조각 요약(기본)")
    commands.add_parser("check", help="조각 형식만 검사")
    printer = commands.add_parser("print", help="접힐 블록을 stdout으로")
    printer.add_argument("target")
    policy = commands.add_parser("policy", help="PR diff 규칙")
    policy.add_argument("--base", help="PR 기준 ref 또는 SHA(기본: 설정 apply.base)")
    applier = commands.add_parser("apply", help="정본에 접고 조각을 지운다")
    applier.add_argument("--base", help="접기 브랜치를 딴 기준(기본: 설정 apply.base)")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        config = load_config(root, args.config)
        if args.command == "check":
            collect(root, config)
            return 0
        if args.command in (None, "status", "print") and is_shallow(root):
            print("경고: shallow clone이라 머지 순서를 믿을 수 없다", file=sys.stderr)
        if args.command == "print":
            sys.stdout.flush()
            sys.stdout.buffer.write(cmd_print(root, config, args.target).encode("utf-8"))
            return 0
        if args.command == "policy":
            problems = cmd_policy(root, config, args.base or config.base, args.config)
            if problems:
                raise FragmentError("\n".join(problems))
            return 0
        if args.command == "apply":
            lines = cmd_apply(root, config, args.base or config.base)
        else:
            lines = cmd_status(root, config)
        print("\n".join(lines))
        return 0
    except ConfigError as error:
        print(f"설정 오류: {error}", file=sys.stderr)
        return 2
    except (FragmentError, OSError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
