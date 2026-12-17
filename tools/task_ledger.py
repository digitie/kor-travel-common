# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-map@b4489a1d7f75d4784286048c20edd6677270133b scripts/task_ledger_lint.py
# Derived-From: kor-travel-map@b4489a1d7f75d4784286048c20edd6677270133b scripts/check_task_ledger_deletions.py
# Derived-From: kor-travel-map@b4489a1d7f75d4784286048c20edd6677270133b scripts/archive_task_ledger_section.py
# Modified: 2026-12-17 — 경로·ID 형식·문구를 TOML 설정으로 받는 단일 도구로 합쳤다.
"""task 원장(Markdown 체크박스)의 규약·조용한 삭제·안전한 절 분리를 검사한다.

    python tools/task_ledger.py --root <repo> lint                 # 마커·malformed 검사
    python tools/task_ledger.py --root <repo> deletions --base <ref>  # 조용한 삭제 차단
    python tools/task_ledger.py --root <repo> report               # 절별 fence 진단
    python tools/task_ledger.py --root <repo> archive "<절 제목>" --to <파일> [--apply]

파싱 규약(Map에서 실측으로 다듬은 것):

- fence(```/~~~)와 HTML 주석 안은 내용이 아니다.
- 체크박스는 `-` 또는 `1.` 같은 번호 마커 + `[ ]`/`[x]`/`[~]`/`[/]`. 시도했지만 규약을
  벗어난 줄(`- [y]`, `-[ ]`)은 오류다(fail-closed) — 변형 표기로 게이트를 우회하지 못한다.
- 번호 조문은 자기 `## ` 절의 task ID를 물려받고 `ID#번호` 조문 식별자를 갖는다.

ID 형식·원장 경로·분리 문구는 `--config`(기본 `docs/task-ledger.toml`)가 정한다. 키 정의는
`docs/runbooks/repo-tooling.md` §5가 정본이다. 표준 라이브러리와 git만 쓴다.
"""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, replace
import datetime as dt
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tomllib


DEFAULT_CONFIG = "docs/task-ledger.toml"
CHECKBOX_LINE = re.compile(
    r"^(?P<indent>\s*)(?:-|(?P<number>\d{1,3})\.)\s+\[(?P<state>[ x~/])\]\s+(?P<text>.*)$")
CHECKBOX_ATTEMPT = re.compile(r"^\s*(?:-|\d{1,3}\.)\s*\[[^\]]{0,3}\]")
_SECTION_HEADING = re.compile(r"^## (?P<title>.+?)\s*$")
_FENCE = re.compile(r"^(```|~~~)")
_HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_MARKDOWN_LINK = re.compile(r"\[[^\]]*\]\((?P<target>[^)\s]+)\)")
_PROBE_LINE = "KT-LEDGER-FENCE-PROBE"

DEFAULT_HEADER = (
    "# {ledger_name} 아카이브 — `{label}` (완료)\n\n"
    "> `{label}` 절의 원문이다. live 문서 [`{ledger_link}`]({ledger_link})에서 {today}에 옮겼다.\n"
    "> 본문은 바이트 단위로 보존했다(파일 끝 빈 줄만 하나로 정규화). 옮기기 전에 fence 마커 "
    "{fence_markers}개({parity}), 시작·끝 경계가 fence 밖이며 체크박스 다중집합이 같음을 확인했다.\n\n"
)
DEFAULT_STUB = "닫힌 절이다. 원문은 [archive/{archive_name}](archive/{archive_name})로 옮겼다({today})."
DEFAULT_INDEX_ROW = "> | `{label}` (완료) | [archive/{archive_name}](archive/{archive_name}) | 약 {kib} KB |"


class ConfigError(ValueError):
    """설정·입력 오류(exit 2)."""


class LedgerError(ValueError):
    """규약 위반(exit 1)."""


class MalformedCheckboxError(LedgerError):
    """체크박스를 시도했지만 규약을 벗어난 줄."""


# ── 설정 ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Config:
    task_id: str = r"T-[A-Z0-9][A-Z0-9-]*"
    criterion_id: str = r"[A-Z]\d{1,2}"
    active: str = "docs/tasks.md"
    done: str = "docs/tasks-done.md"
    active_markers: tuple[str, ...] = (" ", "~", "/")
    done_min_chars: int = 40
    watched: tuple[str, ...] = ()
    archive_dir: str = "docs/archive"
    archive_ledger: str = ""
    index_anchor: str = "과거 기록 아카이브"
    max_bytes: int = 0
    header: str = DEFAULT_HEADER
    stub: str = DEFAULT_STUB
    index_row: str = DEFAULT_INDEX_ROW


def _relative(value: object, label: str) -> str:
    if (not isinstance(value, str) or not value or "\\" in value or ":" in value
            or PurePosixPath(value).is_absolute()
            or any(part in ("", ".", "..") for part in value.split("/"))):
        raise ConfigError(f"{label}: 정규 POSIX 상대 경로가 아니다")
    return value


def _section(data: dict, name: str, spec: dict[str, type]) -> dict:
    table = data.get(name, {})
    if not isinstance(table, dict):
        raise ConfigError(f"{name}: 표여야 한다")
    unknown = sorted(set(table) - set(spec))
    if unknown:
        raise ConfigError(f"{name}: 알 수 없는 키 {unknown}")
    for key, kind in spec.items():
        if key in table and (not isinstance(table[key], kind)
                             or (kind is int and isinstance(table[key], bool))):
            raise ConfigError(f"{name}.{key}: {kind.__name__} 형식이 아니다")
    return table


def parse_config(data: dict) -> Config:
    unknown = sorted(set(data) - {"version", "ids", "ledger", "archive"})
    if unknown:
        raise ConfigError(f"알 수 없는 최상위 키 {unknown}")
    if data.get("version") != 1:
        raise ConfigError("version은 1이어야 한다")
    ids = _section(data, "ids", {"task": str, "criterion": str})
    ledger = _section(data, "ledger", {"active": str, "done": str, "active_markers": list,
                                       "done_min_chars": int, "watched": list, "archive_dir": str})
    archive = _section(data, "archive", {"ledger": str, "index_anchor": str, "max_bytes": int,
                                         "header": str, "stub": str, "index_row": str})
    config = Config()
    for key, label in (("task", "ids.task"), ("criterion", "ids.criterion")):
        if key in ids:
            if key == "task" and not ids[key]:
                raise ConfigError("ids.task는 비울 수 없다")
            if ids[key] and re.search(r"(?<![\\\[])\^|(?<!\\)\$|\\[AZ]|\(\?[aiLmsux]", ids[key]):
                raise ConfigError(f"{label}: 앵커(^ $ \\A \\Z)·인라인 플래그를 쓰지 않는다")
            try:
                if ids[key] and re.compile(r"[*`]*\b(" + ids[key] + r")\b").groups != 1:
                    raise ConfigError(f"{label}: 캡처 그룹 대신 (?:...)를 쓴다")
            except re.error as error:
                raise ConfigError(f"{label}: 정규식 오류 {error}") from None
    markers = tuple(ledger.get("active_markers", config.active_markers))
    if any(marker not in (" ", "x", "~", "/") for marker in markers):
        raise ConfigError("ledger.active_markers: ' ', 'x', '~', '/' 중에서 고른다")
    for template, fields in ((archive.get("header"), ("ledger_name", "label", "ledger_link", "today",
                                                      "fence_markers", "parity")),
                             (archive.get("stub"), ("archive_name", "today")),
                             (archive.get("index_row"), ("label", "archive_name", "kib"))):
        if template is not None:
            try:
                template.format(**{name: "" for name in fields})
            except (KeyError, IndexError, ValueError) as error:
                raise ConfigError(f"archive 문구 템플릿 오류: {error!r}") from None
    stems = [PurePosixPath(path).stem for path in ledger.get("watched", []) if isinstance(path, str)]
    for stem in stems:
        if any(other != stem and other.startswith(stem + "-") for other in stems):
            raise ConfigError(f"ledger.watched: archive 분리본 이름이 겹친다({stem}-*)")
    if ledger.get("done_min_chars", 0) < 0 or archive.get("max_bytes", 0) < 0:
        raise ConfigError("done_min_chars·max_bytes는 0 이상")
    return replace(
        config,
        task_id=ids.get("task", config.task_id),
        criterion_id=ids.get("criterion", config.criterion_id),
        active=_relative(ledger.get("active", config.active), "ledger.active"),
        done=_relative(ledger.get("done", config.done), "ledger.done"),
        active_markers=markers,
        done_min_chars=ledger.get("done_min_chars", config.done_min_chars),
        watched=tuple(_relative(path, "ledger.watched") for path in ledger.get("watched", [])),
        archive_dir=_relative(ledger.get("archive_dir", config.archive_dir), "ledger.archive_dir"),
        archive_ledger=(_relative(archive["ledger"], "archive.ledger") if "ledger" in archive
                        else (ledger.get("watched") or [""])[0]),
        index_anchor=archive.get("index_anchor", config.index_anchor),
        max_bytes=archive.get("max_bytes", 0),
        header=archive.get("header", DEFAULT_HEADER),
        stub=archive.get("stub", DEFAULT_STUB),
        index_row=archive.get("index_row", DEFAULT_INDEX_ROW),
    )


def has_link(root: Path, relative: str) -> bool:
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
    relative = _relative(path or DEFAULT_CONFIG, "--config")
    source = root / relative
    if has_link(root, relative):
        raise ConfigError(f"{relative}: 심볼릭 링크 경로 금지")
    if not source.is_file():
        if path is not None:
            raise ConfigError(f"설정 파일이 없다: {relative}")
        return Config()
    try:
        return parse_config(tomllib.loads(source.read_text(encoding="utf-8")))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise ConfigError(f"{relative}: TOML을 읽지 못했다 ({error})") from None


# ── 파서 ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class CheckboxItem:
    line_no: int
    indent: int
    state: str
    task_id: str | None
    criterion_id: str | None
    text: str
    section_task_id: str | None = None
    clause_number: int | None = None
    written_clause_id: str | None = None

    @property
    def clause_id(self) -> str | None:
        if self.section_task_id is None or self.clause_number is None:
            return None
        return f"{self.section_task_id}#{self.clause_number}"

    def watch_ids(self) -> set[str]:
        """삭제 감시 단위 전부 — 줄에 적힌 ID, 절 귀속, 조문 식별자."""
        return {value for value in (self.task_id, self.criterion_id, self.section_task_id,
                                    self.clause_id, self.written_clause_id) if value is not None}


class Parser:
    def __init__(self, config: Config):
        self.task = re.compile(r"[*`]*\b(" + config.task_id + r")\b")
        self.criterion = (re.compile(r"[*`]*\b(" + config.criterion_id + r")\b")
                          if config.criterion_id else None)
        self.written_clause = re.compile(r"[*`]*\b((?:" + config.task_id + r")#\d{1,3})\b")

    @staticmethod
    def strip_non_content(text: str) -> list[str | None]:
        """fence·HTML 주석을 지우되 줄 번호를 보존한다(지운 줄은 None)."""
        without_comments = _HTML_COMMENT.sub(lambda m: "\n" * m.group(0).count("\n"), text)
        lines: list[str | None] = []
        in_fence = False
        marker = ""
        for line in without_comments.splitlines():
            fence = _FENCE.match(line.strip())
            if fence:
                if not in_fence:
                    in_fence, marker = True, fence.group(1)
                elif line.strip().startswith(marker):
                    in_fence = False
                lines.append(None)
                continue
            lines.append(None if in_fence else line)
        return lines

    def attributed_lines(self, text: str) -> Iterator[tuple[int, str, str | None]]:
        section: str | None = None
        for index, line in enumerate(self.strip_non_content(text), start=1):
            if line is None:
                continue
            heading = _SECTION_HEADING.match(line)
            if heading:
                found = self.task.search(heading.group("title"))
                section = found.group(1) if found else None
            yield index, line, section

    def section_task_ids(self, text: str) -> set[str]:
        return {section for _, _, section in self.attributed_lines(text) if section is not None}

    def checkboxes(self, text: str, *, source: str) -> list[CheckboxItem]:
        items: list[CheckboxItem] = []
        for index, line, section in self.attributed_lines(text):
            if _SECTION_HEADING.match(line):
                continue
            match = CHECKBOX_LINE.match(line)
            if match:
                body = match.group("text")
                task = self.task.search(body)
                criterion = self.criterion.search(body) if self.criterion else None
                written = self.written_clause.search(body)
                number = match.group("number")
                items.append(CheckboxItem(
                    line_no=index, indent=len(match.group("indent")), state=match.group("state"),
                    task_id=task.group(1) if task else None,
                    criterion_id=criterion.group(1) if criterion else None,
                    text=body.strip(), section_task_id=section,
                    clause_number=int(number) if number is not None else None,
                    written_clause_id=written.group(1) if written else None))
            elif CHECKBOX_ATTEMPT.match(line):
                raise MalformedCheckboxError(
                    f"{source}:{index}: 체크박스 규약을 벗어난 줄이다 — `- [ ]`/`- [x]`/`- [~]`/`- [/]`"
                    "(또는 `1. [ ]`)만 허용")
        return items

    def watched_ids(self, text: str, *, source: str) -> set[str]:
        ids = set(self.section_task_ids(text))
        for item in self.checkboxes(text, source=source):
            ids |= item.watch_ids()
        return ids


# ── git ─────────────────────────────────────────────────────────────────


def git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", "-C", str(root), "-c", "core.quotepath=off", *args],
                            capture_output=True)
    if result.returncode:
        raise ConfigError(f"git {args[0]} 실패")
    return result.stdout.decode("utf-8", "replace")


def blob_mode(root: Path, ref: str, path: str) -> str | None:
    listing = git(root, "ls-tree", "-z", ref, "--", path).split("\0")[0]
    return listing.split(" ", 1)[0] if listing else None


def file_at(root: Path, ref: str, path: str) -> str:
    result = subprocess.run(["git", "-C", str(root), "cat-file", "blob", f"{ref}:{path}"],
                            capture_output=True)
    return "" if result.returncode else result.stdout.decode("utf-8", "replace")


def head_file(root: Path, path: str) -> str:
    target = root / path
    if has_link(root, path):
        raise LedgerError(f"{path}: 원장은 심볼릭 링크일 수 없다")
    return target.read_text(encoding="utf-8") if target.is_file() else ""


def added_lines(root: Path, base: str, path: str) -> list[str]:
    lines = git(root, "diff", "--no-renames", base, "HEAD", "--", path).splitlines()
    return [line[1:] for line in lines if line.startswith("+") and not line.startswith("+++")]


def resolve_base(root: Path, candidates: list[str]) -> str:
    """첫 해석 가능한 base. push의 `event.before`는 브랜치 생성 시 all-zero일 수 있다."""
    for candidate in candidates:
        if not candidate or set(candidate) == {"0"}:
            continue
        probe = subprocess.run(["git", "-C", str(root), "rev-parse", "--verify", "--quiet",
                                "--end-of-options", f"{candidate}^{{commit}}"], capture_output=True)
        if probe.returncode == 0:
            return candidate
    raise ConfigError("해석할 수 있는 base ref가 없다 — fetch-depth: 0")


# ── 명령 ────────────────────────────────────────────────────────────────


def cmd_lint(root: Path, config: Config) -> list[str]:
    parser = Parser(config)
    problems: list[str] = []
    paths = [config.active, config.done, *config.watched]
    for path in dict.fromkeys(paths):
        if not (root / path).is_file() or has_link(root, path):
            problems.append(f"{path}: 원장 파일이 없거나 링크다")
            continue
        try:
            items = parser.checkboxes(head_file(root, path), source=path)
        except MalformedCheckboxError as error:
            problems.append(str(error))
            continue
        ids = sum(1 for item in items if item.task_id)
        print(f"{path}: 체크박스 {len(items)}개, task ID {ids}개")
        if path == config.active and items and not ids:
            problems.append(f"{path}: 체크박스는 있는데 ids.task와 맞는 ID가 하나도 없다 — 정규식을 확인한다")
        if path == config.active:
            bad = sorted({f"[{item.state}] {item.task_id}" for item in items
                          if item.task_id and item.state not in config.active_markers})
            if bad:
                problems.append(f"{path}: 활성 원장에 쓸 수 없는 마커 — 완료는 {config.done}로 옮긴다: "
                                + ", ".join(bad[:10]))
    return problems


def _added_done_entries(root: Path, parser: Parser, base: str, done: str) -> dict[str, str]:
    entries: dict[str, list[str]] = {}
    current: str | None = None
    for line in added_lines(root, base, done):
        try:
            items = parser.checkboxes(line, source=done)
        except MalformedCheckboxError:
            items = []
        if items and items[0].task_id and items[0].state == "x":
            current = items[0].task_id
            entries.setdefault(current, []).append(items[0].text)
        elif line.strip().startswith("#"):
            current = None
        elif current is not None and line.strip():
            entries[current].append(line.strip())
    return {task: " ".join(parts) for task, parts in entries.items()}


def _archive_paths(root: Path, config: Config, base: str, ledger: str) -> list[str]:
    prefix = f"{config.archive_dir}/{PurePosixPath(ledger).stem}-"
    paths: set[str] = set()
    for ref in (base, "HEAD"):
        listing = git(root, "ls-tree", "-r", "--name-only", ref, "--", config.archive_dir)
        paths.update(name for name in listing.splitlines()
                     if name.startswith(prefix) and name.endswith(".md"))
    return sorted(paths)


def cmd_deletions(root: Path, config: Config, base: str, config_path: str | None = None) -> list[str]:
    """merge-base(base, HEAD)에 있던 항목이 HEAD에서 근거 없이 사라졌는가."""
    base = git(root, "merge-base", base, "HEAD").strip()
    relative = _relative(config_path or DEFAULT_CONFIG, "--config")
    if blob_mode(root, base, relative) in ("100644", "100755"):
        # PR이 자기 규칙을 느슨하게 고쳐 통과하지 못하게 기준 시점 설정을 쓴다.
        config = config_from_text(file_at(root, base, relative), f"{base[:12]}:{relative}")
    parser = Parser(config)
    failures: list[str] = []
    for path in dict.fromkeys([config.active, config.done, *config.watched]):
        for ref in (base, "HEAD"):
            mode = blob_mode(root, ref, path)
            if mode is not None and mode not in ("100644", "100755"):
                failures.append(f"{ref if ref == 'HEAD' else ref[:12]}:{path}: 원장은 일반 파일이어야 한다")
        if blob_mode(root, base, path) is not None and blob_mode(root, "HEAD", path) is None:
            failures.append(f"{path}: 원장 파일을 지웠다")
    if failures:
        return failures
    # 규칙 1: 활성 원장에서 사라진 task → 완료 원장의 실질 `[x]` 엔트리
    base_tasks = {item.task_id for item in parser.checkboxes(
        file_at(root, base, config.active), source=f"{base}:{config.active}") if item.task_id}
    head_tasks = {item.task_id for item in parser.checkboxes(
        head_file(root, config.active), source=config.active) if item.task_id}
    removed = base_tasks - head_tasks
    if removed:
        done = _added_done_entries(root, parser, base, config.done)
        live_done = {item.task_id for item in parser.checkboxes(head_file(root, config.done), source=config.done)
                     if item.task_id and item.state == "x"}
        for task in sorted(removed):
            entry = done.get(task)
            if entry is None or task not in live_done:
                failures.append(f"{config.active}: {task} 체크박스가 삭제됐는데 {config.done}에 "
                                "`[x]` 이관 엔트리가 없다")
            elif len(entry.replace(task, "")) < config.done_min_chars:
                failures.append(f"{config.done}: {task} 이관 엔트리가 너무 짧다 — 무엇이 어떻게 "
                                f"완료됐는지 {config.done_min_chars}자 이상 남긴다")
    # 규칙 2: 감시 원장(+그 archive 분리본)의 항목 → 같은 ID의 체크박스가 근거
    if not config.watched:
        return failures
    watched = list(dict.fromkeys([path for ledger in config.watched
                                  for path in (ledger, *_archive_paths(root, config, base, ledger))]))
    locations: dict[str, str] = {}
    for path in watched:
        for watched_id in sorted(parser.watched_ids(file_at(root, base, path), source=f"{base}:{path}")):
            locations.setdefault(watched_id, path)
    head_ids: set[str] = set()
    for path in watched:
        head_ids |= parser.watched_ids(head_file(root, path), source=path)
    justified: set[str] = set()
    for path in dict.fromkeys([*watched, config.active, config.done]):
        live = parser.watched_ids(head_file(root, path), source=path)
        for line in added_lines(root, base, path) if live else []:
            try:
                items = parser.checkboxes(line, source=path)
            except MalformedCheckboxError:
                continue
            for item in items:
                justified |= item.watch_ids() & live
    for watched_id, path in sorted(locations.items()):
        if watched_id not in head_ids and watched_id not in justified:
            failures.append(f"{path}: {watched_id} 항목이 삭제됐는데 같은 변경 어디에도 그 ID를 단 "
                            f"체크박스가 없다 — 옮겼다면 감시 대상 안의 새 자리를, 폐기했다면 "
                            f"`- [x] {watched_id} — 폐기 사유` 한 줄을 남긴다")
    return failures


@dataclass(frozen=True)
class Section:
    title: str
    start: int
    end: int


def split_sections(text: str) -> list[Section]:
    lines = text.splitlines()
    starts = [index for index, line in enumerate(lines) if _SECTION_HEADING.match(line)]
    return [Section(_SECTION_HEADING.match(lines[start]).group("title"), start, end)  # type: ignore[union-attr]
            for start, end in zip(starts, [*starts[1:], len(lines)])]


def _inside_fence(prefix: str) -> bool:
    return Parser.strip_non_content(prefix + "\n" + _PROBE_LINE)[-1] is None


@dataclass(frozen=True)
class Diagnosis:
    fence_markers: int
    enters_inside_fence: bool
    exits_inside_fence: bool
    comment_opens: int
    comment_closes: int

    @property
    def parity(self) -> str:
        return "홀" if self.enters_inside_fence != self.exits_inside_fence else "짝"

    @property
    def movable(self) -> bool:
        return not (self.enters_inside_fence or self.exits_inside_fence
                    or self.comment_opens != self.comment_closes)


def diagnose(text: str, section: Section) -> Diagnosis:
    lines = text.splitlines()
    body = "\n".join(lines[section.start:section.end])
    return Diagnosis(
        fence_markers=sum(1 for line in lines[section.start:section.end] if _FENCE.match(line.strip())),
        enters_inside_fence=_inside_fence("\n".join(lines[:section.start])),
        exits_inside_fence=_inside_fence("\n".join(lines[:section.end])),
        comment_opens=body.count("<!--"), comment_closes=body.count("-->"))


def _fingerprints(parser: Parser, text: str, source: str) -> Counter:
    return Counter((item.indent, item.state, item.task_id, item.criterion_id, item.text)
                   for item in parser.checkboxes(text, source=source))


def _insert_index_row(lines: list[str], anchor_text: str, row: str) -> list[str] | None:
    anchor = next((i for i, line in enumerate(lines) if anchor_text and anchor_text in line), None)
    if anchor is None:
        return None
    last: int | None = None
    for index in range(anchor, len(lines)):
        stripped = lines[index].strip()
        if stripped.startswith(">") and stripped.lstrip("> ").startswith("|"):
            last = index
        elif last is not None and not stripped.startswith(">"):
            break
    return None if last is None else [*lines[:last + 1], row, *lines[last + 1:]]


def plan_archive(config: Config, ledger_text: str, title: str, archive_name: str,
                 label: str | None, today: str) -> tuple[str, str, Diagnosis, list[str]]:
    """(남는 원장, 새 archive, 진단, 거절 사유). 디스크는 건드리지 않는다."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*\.md", archive_name):
        raise ConfigError("--to는 [A-Za-z0-9][A-Za-z0-9._-]*.md 파일 이름이다")
    matched = [section for section in split_sections(ledger_text) if section.title == title]
    if len(matched) != 1:
        raise ConfigError(f"`## {title}` 절이 {len(matched)}개다 — `report`로 제목 원문을 확인한다")
    section = matched[0]
    diagnosis = diagnose(ledger_text, section)
    lines = ledger_text.splitlines()
    section_text = "\n".join(lines[section.start:section.end])
    display = label or title
    depth = len(PurePosixPath(config.archive_dir).parts)
    ledger_link = "../" * depth + config.archive_ledger
    header = config.header.format(ledger_name=PurePosixPath(config.archive_ledger).stem, label=display,
                                  ledger_link=ledger_link, today=today,
                                  fence_markers=diagnosis.fence_markers, parity=diagnosis.parity)
    archive_after = header + section_text.rstrip("\n") + "\n"
    stub = config.stub.format(archive_name=archive_name, today=today)
    remainder = [*lines[:section.start], lines[section.start], "", stub, "", *lines[section.end:]]
    row = config.index_row.format(label=display, archive_name=archive_name,
                                  kib=len(archive_after.encode("utf-8")) // 1024)
    ledger_after = "\n".join(_insert_index_row(remainder, config.index_anchor, row) or remainder) + "\n"

    failures: list[str] = []
    if diagnosis.enters_inside_fence:
        failures.append(f"`## {title}`: 시작 경계가 이미 fence 안이다 — 앞 절이 연 fence가 닫히지 않았다")
    if diagnosis.exits_inside_fence:
        failures.append(f"`## {title}`: 끝 경계가 fence 안이다 — 이 절이 연 fence가 다음 절에서 닫힌다")
    if diagnosis.comment_opens != diagnosis.comment_closes:
        failures.append(f"`## {title}`: HTML 주석이 절 경계를 넘는다")
    relative = sorted({m.group("target") for m in _MARKDOWN_LINK.finditer(section_text)
                       if not re.match(r"[a-z][a-z0-9+.-]*:|#|/", m.group("target"))})
    if relative:
        failures.append(f"`## {title}`: 본문에 상대 링크가 있어 바이트 보존 이동이 불가하다: {relative[:5]}")
    parser = Parser(config)
    try:
        before = _fingerprints(parser, ledger_text, "before")
        after = (_fingerprints(parser, ledger_after, "after")
                 + _fingerprints(parser, archive_after, archive_name))
    except MalformedCheckboxError as error:
        failures.append(f"`## {title}`: 옮긴 결과가 malformed 체크박스를 드러냈다: {error}")
    else:
        lost, gained = before - after, after - before
        if lost or gained:
            failures.append(f"`## {title}`: 옮기면 체크박스 다중집합이 달라진다 — 사라짐 "
                            f"{sum(lost.values())}건, 새로 생김 {sum(gained.values())}건")
    if config.max_bytes and len(archive_after.encode("utf-8")) > config.max_bytes:
        failures.append(f"새 archive가 {config.max_bytes:,} bytes 상한을 넘는다")
    return ledger_after, archive_after, diagnosis, failures


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--config", help=f"저장소 상대 TOML(기본 {DEFAULT_CONFIG}, 없으면 기본값)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("lint", help="마커·malformed 검사")
    deletions = commands.add_parser("deletions", help="조용한 삭제 차단")
    deletions.add_argument("--base", action="append", default=[],
                           help="기준 ref 후보(여러 번; 첫 해석 가능한 것, 기본 origin/main)")
    commands.add_parser("report", help="archive.ledger 절별 fence 진단")
    archive = commands.add_parser("archive", help="닫힌 절을 archive로 옮긴다(기본은 검산만)")
    archive.add_argument("section")
    archive.add_argument("--to", required=True)
    archive.add_argument("--label")
    archive.add_argument("--date", default=dt.date.today().isoformat())
    archive.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        config = load_config(root, args.config)
        if args.command == "lint":
            problems = cmd_lint(root, config)
        elif args.command == "deletions":
            base = resolve_base(root, args.base or ["origin/main"])
            problems = cmd_deletions(root, config, base, args.config)
        else:
            if not config.archive_ledger:
                raise ConfigError("archive.ledger(또는 ledger.watched)가 필요하다")
            text = head_file(root, config.archive_ledger)
            if not text:
                raise ConfigError(f"원장이 없다: {config.archive_ledger}")
            if args.command == "report":
                sections = split_sections(text)
                blocked = 0
                for section in sections:
                    diagnosis = diagnose(text, section)
                    blocked += not diagnosis.movable
                    print(f"  {'OK ' if diagnosis.movable else 'STOP'} L{section.start + 1:>5} "
                          f"fence {diagnosis.fence_markers:>2}개({diagnosis.parity}) │ {section.title[:60]}")
                print(f"{config.archive_ledger}: 절 {len(sections)}개 중 {blocked}개는 경계가 fence·주석 안이다")
                return 0
            ledger_after, archive_after, _, problems = plan_archive(
                config, text, args.section, args.to, args.label, args.date)
            if not problems:
                target = root / config.archive_dir / args.to
                print(f"검산 통과 — 원장 {len(text.encode()):,} → {len(ledger_after.encode()):,} bytes, "
                      f"archive {len(archive_after.encode()):,} bytes")
                if args.apply:
                    if target.exists():
                        raise ConfigError(f"이미 있는 파일을 덮어쓰지 않는다: {config.archive_dir}/{args.to}")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(archive_after, encoding="utf-8", newline="\n")
                    (root / config.archive_ledger).write_text(ledger_after, encoding="utf-8", newline="\n")
                    print(f"옮겼다: {config.archive_dir}/{args.to}")
                else:
                    print("(--apply 없이는 쓰지 않는다)")
    except MalformedCheckboxError as error:
        print(error, file=sys.stderr)
        return 1
    except ConfigError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
