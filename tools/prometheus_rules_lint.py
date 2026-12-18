# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""앱 저장소 Prometheus 경보 규칙 파일(`deploy/prometheus/alerts.yml`)을 정적으로 검사한다.

계약의 정본은 `docs/standards/prometheus-alerting.md`(PA-n), 채택 절차는 `docs/runbooks/repo-tooling.md` §8이다.

    python tools/prometheus_rules_lint.py --root <repo> [--config prometheus-rules-lint.toml]

표준 라이브러리만 쓴다(PyYAML 없음). 규칙 파일이 쓰는 YAML 부분집합(블록 매핑·시퀀스, 따옴표·블록
스칼라, 한 줄 flow 매핑·시퀀스)만 읽는다. 앵커·별칭·태그·탭 들여쓰기·여러 줄 일반 스칼라·여러 줄 flow 같은
모르는 구문은 **읽지 않고 실패**한다(fail-closed) — 파서가 눈을 감은 채 통과하지 않게. YAML 의미 검증과
PromQL 문법·시험은 이어서 도는 운영 이미지 `promtool`이 맡는다. PromQL은 파싱하지 않고 정규식으로 지표·
라벨·집계 꼴만 본다.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
import re
import sys
import tomllib

DEFAULT_CONFIG = "prometheus-rules-lint.toml"
DEFAULT_RULES = "deploy/prometheus/alerts.yml"
DEFAULT_TESTS = "tests/prometheus/alerts_test.yml"

SEVERITIES = ("warning", "critical")
#: `by`·`on`·`group_*`에 쓸 수 있는 닫힌 라벨 목록(PA-24). 앱이 더하는 라벨은 설정 `by_labels`.
CLOSED_BY_LABELS = frozenset({
    "job", "instance", "host", "provider", "dataset", "cause", "code", "reason", "source", "kind",
    "state", "operation", "outcome", "issue", "sink", "surface", "status_class", "job_type", "le",
})
#: 호스트 가드(`unless on(host) up{job="kor-travel-node-exporter"} == 0`, PA-22)가 고르는 공용 job.
GUARD_JOBS = ("kor-travel-node-exporter",)
_ALERT_NAME = re.compile(r"[A-Za-z][A-Za-z0-9]*")
_DURATION = re.compile(r"(?=\d)(?:\d+y)?(?:\d+w)?(?:\d+d)?(?:\d+h)?(?:\d+m(?!s))?(?:\d+s)?(?:\d+ms)?")
#: 모든 따옴표 꼴(`"`·`'`·백틱)과 부정(`!=`·`!~`)을 읽는다. 값은 따옴표 꼴별 그룹 셋 중 하나에 든다.
_JOB_MATCHER = re.compile(
    r"""\bjob\s*(!=|!~|=~|=)\s*(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)'|`([^`]*)`)""")
#: selector 본문(문자열은 공백으로 지워진 뒤)의 양(positive) job 선택자 `job=`·`job=~`.
_POSITIVE_JOB = re.compile(r"\bjob\s*=~?\s*[\"'`]")
#: selector 본문의 동등(`=`) 라벨 선택자 — `=~`·`!=`·`!~`는 제외한다.
_EQUALITY_MATCHER = re.compile(r"(?<![\w!])([A-Za-z_][A-Za-z0-9_]*)\s*=(?![~=])")
_LABEL_REF = re.compile(r"\$labels\.([A-Za-z_][A-Za-z0-9_]*)")
_DAGSTER_RUN_FAILURE = re.compile(
    r"dagster\w*(?:fail|error)|\brun_failures?\b|\bruns?_failed\b|\bjob_failures?\b", re.IGNORECASE)
_RULE_KEYS = frozenset({"alert", "expr", "for", "keep_firing_for", "labels", "annotations"})
_KEYWORDS = frozenset({
    "and", "or", "unless", "by", "without", "on", "ignoring", "group_left", "group_right", "bool",
    "offset", "inf", "nan", "start", "end",
})
_AGGREGATION = re.compile(
    r"(?<![\w:.])(?:sum|min|max|avg|count|group|stddev|stdvar|topk|bottomk|quantile|count_values)"
    r"\s*(?:(?:by|without)\s*\([^)]*\)\s*)?\(")
_CLAUSE = re.compile(r"(?<![\w:.])(by|without|on|ignoring|group_left|group_right)\s*\(([^)]*)\)")
_COUNTER_FUNCTION = re.compile(
    r"(?<![\w:.])(?:increase|rate|irate|delta|idelta)\s*\(\s*([A-Za-z_:][A-Za-z0-9_:]*)")
_ABSENT = re.compile(r"(?<![\w:.])absent\s*\(\s*([A-Za-z_:][A-Za-z0-9_:]*)")
#: `absent(...)`·`absent_over_time(...)`의 인자 선택자. 결과는 동등 matcher의 라벨만 가진다.
_ABSENT_SELECTOR = re.compile(
    r"(?<![\w:.])absent(?:_over_time)?\s*\(\s*[A-Za-z_:][A-Za-z0-9_:]*\s*(?:\{([^{}]*)\})?")


# ── 설정 ─────────────────────────────────────────────────────────────────────


class ConfigError(ValueError):
    """설정·입력 오류(exit 2)."""


@dataclass(frozen=True)
class Config:
    alert_prefix: str
    jobs: tuple[str, ...]
    rules: str = DEFAULT_RULES
    tests: str = DEFAULT_TESTS
    by_labels: frozenset[str] = frozenset()
    traffic_counters: frozenset[str] = frozenset()
    preinitialized_counters: frozenset[str] = frozenset()
    computed_gauges: dict[str, str] = field(default_factory=dict)


def _relative(value: object, label: str) -> str:
    if (not isinstance(value, str) or not value or "\\" in value or ":" in value
            or PurePosixPath(value).is_absolute()
            or any(part in ("", ".", "..") for part in value.split("/"))):
        raise ConfigError(f"{label}: 정규 POSIX 상대 경로가 아니다")
    return value


def _strings(data: dict, key: str, *, required: bool = False) -> tuple[str, ...]:
    value = data.get(key, [])
    if (not isinstance(value, list) or any(not isinstance(v, str) or not v for v in value)
            or (required and not value)):
        raise ConfigError(f"{key}: 비어 있지 않은 문자열 목록이어야 한다")
    return tuple(value)


def parse_config(data: dict) -> Config:
    spec = {"version", "rules", "tests", "alert_prefix", "jobs", "by_labels", "traffic_counters",
            "preinitialized_counters", "computed_gauges"}
    unknown = sorted(set(data) - spec)
    if unknown:
        raise ConfigError(f"알 수 없는 키 {unknown}")
    if data.get("version") != 1:
        raise ConfigError("version은 1이어야 한다")
    prefix = data.get("alert_prefix")
    if not isinstance(prefix, str) or not _ALERT_NAME.fullmatch(prefix):
        raise ConfigError("alert_prefix: 영문자로 시작하는 영숫자 이름이어야 한다")
    computed = data.get("computed_gauges", {})
    if (not isinstance(computed, dict)
            or any(not isinstance(k, str) or not isinstance(v, str) or not k or not v
                   for k, v in computed.items())):
        raise ConfigError("computed_gauges: {지표 = 짝 지표} 표여야 한다")
    return Config(
        alert_prefix=prefix,
        jobs=_strings(data, "jobs", required=True),
        rules=_relative(data.get("rules", DEFAULT_RULES), "rules"),
        tests=_relative(data.get("tests", DEFAULT_TESTS), "tests"),
        by_labels=frozenset(_strings(data, "by_labels")),
        traffic_counters=frozenset(_strings(data, "traffic_counters")),
        preinitialized_counters=frozenset(_strings(data, "preinitialized_counters")),
        computed_gauges=dict(computed),
    )


def load_config(root: Path, path: str | None) -> Config:
    relative = _relative(path or DEFAULT_CONFIG, "--config")
    source = root / relative
    if not source.is_file():
        raise ConfigError(f"설정 파일이 없다: {relative}")
    try:
        return parse_config(tomllib.loads(source.read_text(encoding="utf-8")))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise ConfigError(f"{relative}: TOML을 읽지 못했다 ({error})") from None


# ── YAML 부분집합 파서 ───────────────────────────────────────────────────────


class YamlError(ValueError):
    """지원하지 않거나 잘못된 YAML(줄 번호 포함)."""

    def __init__(self, line: int, message: str) -> None:
        super().__init__(f"{line}: {message}")
        self.line = line
        self.message = message


class Map(dict):
    """줄 번호를 아는 매핑(키별 줄은 `key_lines`)."""

    line: int
    key_lines: dict


class Seq(list):
    """줄 번호를 아는 시퀀스(원소별 줄은 `item_lines`)."""

    line: int
    item_lines: list


def _new_map(line: int) -> Map:
    result = Map()
    result.line = line
    result.key_lines = {}
    return result


def _new_seq(line: int) -> Seq:
    result = Seq()
    result.line = line
    result.item_lines = []
    return result


_BLOCK_HEADER = re.compile(r"^([|>])([+-]?)([1-9]?)([+-]?)$")


class _Parser:
    def __init__(self, text: str) -> None:
        self.lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        self.pos = 0
        for number, raw in enumerate(self.lines, 1):
            body = raw.lstrip(" ")
            if body.startswith("\t") or (raw.startswith(" ") and "\t" in raw[: len(raw) - len(body) + 1]):
                raise YamlError(number, "들여쓰기에 탭을 쓸 수 없다")
        if self.lines and self.lines[0].startswith("﻿"):
            self.lines[0] = self.lines[0][1:]

    # 줄 도우미 ---------------------------------------------------------------

    @staticmethod
    def _indent(raw: str) -> int:
        return len(raw) - len(raw.lstrip(" "))

    def _meaningful(self, start: int) -> int | None:
        for index in range(start, len(self.lines)):
            stripped = self.lines[index].strip()
            if stripped and not stripped.startswith("#"):
                return index
        return None

    @staticmethod
    def strip_comment(text: str) -> str:
        quote = ""
        index = 0
        while index < len(text):
            char = text[index]
            if quote:
                if char == "\\" and quote == '"':
                    index += 2
                    continue
                if char == quote:
                    quote = ""
            elif char in "'\"" and (index == 0 or text[index - 1] in " 	[{,:"):
                quote = char
            elif char == "#" and (index == 0 or text[index - 1] in " 	"):
                return text[:index].rstrip()
            index += 1
        return text.rstrip()

    # 문서 ------------------------------------------------------------------

    def parse(self) -> object:
        start = self._meaningful(0)
        if start is None:
            return None
        if self.lines[start].strip() in ("---",):
            start = self._meaningful(start + 1)
            if start is None:
                return None
        for number in range(start, len(self.lines)):
            if self.lines[number].rstrip() in ("---", "...") and number != start:
                raise YamlError(number + 1, "여러 문서는 지원하지 않는다")
        self.pos = start
        value = self._block(self._indent(self.lines[start]))
        extra = self._meaningful(self.pos)
        if extra is not None:
            raise YamlError(extra + 1, "들여쓰기가 맞지 않는 줄이 남았다")
        return value

    def _block(self, indent: int) -> object:
        index = self._meaningful(self.pos)
        if index is None:
            return None
        text = self.lines[index][indent:]
        if self._indent(self.lines[index]) != indent:
            raise YamlError(index + 1, "들여쓰기가 맞지 않는다")
        if text == "-" or text.startswith("- "):
            return self._sequence(indent)
        return self._mapping(indent)

    # 시퀀스 ----------------------------------------------------------------

    def _sequence(self, indent: int) -> Seq:
        result = _new_seq(self.pos + 1)
        while True:
            index = self._meaningful(self.pos)
            if index is None or self._indent(self.lines[index]) != indent:
                break
            raw = self.lines[index]
            text = raw[indent:]
            if not (text == "-" or text.startswith("- ")):
                break
            result.item_lines.append(index + 1)
            rest = text[1:]
            stripped = rest.lstrip(" ")
            offset = indent + 1 + (len(rest) - len(stripped))
            body = self.strip_comment(stripped)
            if not body:
                self.pos = index + 1
                nxt = self._meaningful(self.pos)
                if nxt is not None and self._indent(self.lines[nxt]) > indent:
                    result.append(self._block(self._indent(self.lines[nxt])))
                else:
                    result.append(None)
            elif self._is_mapping_line(body):
                self.lines[index] = " " * offset + stripped
                self.pos = index
                result.append(self._mapping(offset))
            else:
                self.pos = index + 1
                result.append(self._scalar(body, index + 1))
                self._reject_continuation(indent, index)
        return result

    # 매핑 ------------------------------------------------------------------

    @staticmethod
    def _is_mapping_line(body: str) -> bool:
        if body[0] in "{[":
            return False
        try:
            _Parser._split_key(body, 0)
        except YamlError:
            return False
        return True

    @staticmethod
    def _split_key(body: str, line: int) -> tuple[str, str]:
        if body[0] in "'\"":
            end = _Parser._closing_quote(body, 0, line)
            key = _Parser._unquote(body[: end + 1], line)
            rest = body[end + 1:]
            if not (rest == ":" or rest.startswith(": ")):
                raise YamlError(line, "매핑 키 뒤에 ':'가 없다")
            return key, rest[1:].strip()
        quote = ""
        for index, char in enumerate(body):
            if char in "'\"" and not quote and index == 0:
                quote = char
            if char == ":" and (index + 1 == len(body) or body[index + 1] == " "):
                key = body[:index].rstrip()
                if not key:
                    raise YamlError(line, "빈 매핑 키")
                return key, body[index + 1:].strip()
        raise YamlError(line, "매핑 키 뒤에 ':'가 없다")

    def _mapping(self, indent: int) -> Map:
        result = _new_map(self.pos + 1)
        while True:
            index = self._meaningful(self.pos)
            if index is None or self._indent(self.lines[index]) != indent:
                break
            text = self.lines[index][indent:]
            if text == "-" or text.startswith("- "):
                break
            number = index + 1
            body = self.strip_comment(text)
            key, rest = self._split_key(body, number)
            if key in result:
                raise YamlError(number, f"같은 키가 두 번 있다: {key}")
            result.key_lines[key] = number
            self.pos = index + 1
            if not rest:
                nxt = self._meaningful(self.pos)
                if nxt is not None:
                    nxt_indent = self._indent(self.lines[nxt])
                    nxt_text = self.lines[nxt][nxt_indent:]
                    if nxt_indent > indent or (
                            nxt_indent == indent and (nxt_text == "-" or nxt_text.startswith("- "))):
                        result[key] = self._block(nxt_indent)
                        continue
                result[key] = None
            elif _BLOCK_HEADER.match(rest.split("#", 1)[0].strip()) and rest[0] in "|>":
                result[key] = self._block_scalar(rest.split("#", 1)[0].strip(), indent, number)
            else:
                result[key] = self._scalar(rest, number)
                self._reject_continuation(indent, index)
        return result

    def _reject_continuation(self, indent: int, index: int) -> None:
        nxt = self._meaningful(index + 1)
        if nxt is not None and self._indent(self.lines[nxt]) > indent:
            raise YamlError(nxt + 1, "여러 줄 일반·따옴표·flow 스칼라는 지원하지 않는다(블록 스칼라 `|`를 쓴다)")

    def _block_scalar(self, header: str, indent: int, number: int) -> str:
        match = _BLOCK_HEADER.match(header)
        assert match is not None
        style = match.group(1)
        chomp = (match.group(2) or match.group(4) or "clip")
        chomp = {"-": "strip", "+": "keep", "clip": "clip"}[chomp]
        collected: list[str] = []
        index = self.pos
        content_indent: int | None = None
        while index < len(self.lines):
            raw = self.lines[index]
            if raw.strip() == "":
                collected.append("")
                index += 1
                continue
            current = self._indent(raw)
            if current <= indent:
                break
            if content_indent is None:
                content_indent = current
            if current < content_indent:
                raise YamlError(index + 1, "블록 스칼라 들여쓰기가 맞지 않는다")
            collected.append(raw[content_indent:])
            index += 1
        self.pos = index
        trailing = 0
        while collected and collected[-1] == "":
            collected.pop()
            trailing += 1
        if style == "|":
            text = "\n".join(collected)
        else:
            text = ""
            for position, piece in enumerate(collected):
                if position == 0:
                    text = piece
                elif piece == "":
                    text += "\n"
                elif collected[position - 1] == "":
                    text += piece
                else:
                    text += " " + piece
        if not collected:
            return "\n" * trailing if chomp == "keep" else ""
        if chomp == "strip":
            return text
        if chomp == "keep":
            return text + "\n" * (trailing + 1)
        return text + "\n"

    # 스칼라·flow --------------------------------------------------------------

    @staticmethod
    def _closing_quote(text: str, start: int, line: int) -> int:
        quote = text[start]
        index = start + 1
        while index < len(text):
            char = text[index]
            if quote == '"' and char == "\\":
                index += 2
                continue
            if char == quote:
                if quote == "'" and text[index + 1: index + 2] == "'":
                    index += 2
                    continue
                return index
            index += 1
        raise YamlError(line, "따옴표가 같은 줄에서 닫히지 않는다(여러 줄 따옴표는 지원하지 않는다)")

    @staticmethod
    def _unquote(text: str, line: int) -> str:
        if text[0] == "'":
            return text[1:-1].replace("''", "'")
        escapes = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\", "/": "/", "0": "\0",
                   " ": " ", "a": "\a", "b": "\b", "f": "\f", "v": "\v", "e": "\x1b"}
        out: list[str] = []
        body = text[1:-1]
        index = 0
        while index < len(body):
            char = body[index]
            if char != "\\":
                out.append(char)
                index += 1
                continue
            nxt = body[index + 1: index + 2]
            if nxt in escapes:
                out.append(escapes[nxt])
                index += 2
            elif nxt in ("x", "u", "U"):
                width = {"x": 2, "u": 4, "U": 8}[nxt]
                digits = body[index + 2: index + 2 + width]
                try:
                    out.append(chr(int(digits, 16)))
                except ValueError:
                    raise YamlError(line, f"잘못된 이스케이프 \\{nxt}{digits}") from None
                index += 2 + width
            else:
                raise YamlError(line, f"지원하지 않는 이스케이프 \\{nxt}")
        return "".join(out)

    def _scalar(self, text: str, line: int) -> object:
        text = self.strip_comment(text)
        if not text:
            return None
        first = text[0]
        if first in "&*!":
            raise YamlError(line, "앵커·별칭·태그는 지원하지 않는다")
        if first in "'\"":
            end = self._closing_quote(text, 0, line)
            if text[end + 1:].strip():
                raise YamlError(line, "닫는 따옴표 뒤에 글자가 있다")
            return self._unquote(text[: end + 1], line)
        if first in "{[":
            value, end = self._flow(text, 0, line)
            if text[end:].strip():
                raise YamlError(line, "flow 값 뒤에 글자가 있다")
            return value
        if first in "%@`|>" or text.startswith(("- ", "? ")):
            raise YamlError(line, f"일반 스칼라를 {first!r}로 시작할 수 없다")
        if ": " in text or text.endswith(":"):
            raise YamlError(line, "일반 스칼라 안에 ': '가 있다 — 따옴표로 감싼다")
        if text in ("~", "null", "Null", "NULL"):
            return None
        return text

    def _flow(self, text: str, start: int, line: int) -> tuple[object, int]:
        opener = text[start]
        closer = "}" if opener == "{" else "]"
        index = start + 1
        mapping = _new_map(line) if opener == "{" else None
        sequence = _new_seq(line) if opener == "[" else None
        while True:
            while index < len(text) and text[index] in " ,":
                index += 1
            if index >= len(text):
                raise YamlError(line, "flow가 같은 줄에서 닫히지 않는다")
            if text[index] == closer:
                return (mapping if mapping is not None else sequence), index + 1
            if mapping is not None:
                item_start = index
                if text[index] in "'\"":
                    end = self._closing_quote(text, index, line)
                    key = self._unquote(text[index: end + 1], line)
                    index = end + 1
                else:
                    while index < len(text) and text[index] not in ":,}":
                        index += 1
                    key = text[item_start:index].strip()
                if index >= len(text) or text[index] != ":":
                    raise YamlError(line, "flow 매핑 키 뒤에 ':'가 없다")
                index += 1
                while index < len(text) and text[index] == " ":
                    index += 1
                value, index = self._flow_value(text, index, line)
                if key in mapping:
                    raise YamlError(line, f"같은 키가 두 번 있다: {key}")
                mapping[key] = value
                mapping.key_lines[key] = line
            else:
                value, index = self._flow_value(text, index, line)
                sequence.append(value)
                sequence.item_lines.append(line)

    def _flow_value(self, text: str, index: int, line: int) -> tuple[object, int]:
        if index >= len(text):
            raise YamlError(line, "flow가 같은 줄에서 닫히지 않는다")
        char = text[index]
        if char in "{[":
            return self._flow(text, index, line)
        if char in "'\"":
            end = self._closing_quote(text, index, line)
            return self._unquote(text[index: end + 1], line), end + 1
        end = index
        while end < len(text) and text[end] not in ",}]":
            end += 1
        raw = text[index:end].strip()
        if raw and raw[0] in "&*!":
            raise YamlError(line, "앵커·별칭·태그는 지원하지 않는다")
        return (None if raw in ("", "~", "null") else raw), end


def parse_yaml(text: str) -> object:
    """YAML 부분집합을 읽는다. 모르는 구문은 `YamlError`."""
    return _Parser(text).parse()


# ── PromQL 정규식 수준 분석 ───────────────────────────────────────────────────


def _blank_strings(expr: str) -> str:
    out: list[str] = []
    quote = ""
    index = 0
    while index < len(expr):
        char = expr[index]
        if quote:
            if char == "\\" and quote != "`":
                out.append("  ")
                index += 2
                continue
            if char == quote:
                quote = ""
                out.append(char)
            else:
                out.append(" ")
        elif char in "\"'`":
            quote = char
            out.append(char)
        else:
            out.append(char)
        index += 1
    return "".join(out)


@dataclass
class ExprInfo:
    metrics: list[tuple[str, str | None]]
    clause_labels: dict[str, set[str]]
    has_aggregation: bool
    uses_without: bool
    counter_arguments: list[str]
    absent_arguments: list[str]
    job_matchers: list[tuple[str, str]]
    #: 결과 라벨이 동등 matcher 라벨뿐인 `absent(...)`가 있는가와 그 라벨 합집합.
    has_absent: bool = False
    absent_labels: set[str] = field(default_factory=set)


def analyze_expr(expr: str) -> ExprInfo:
    # 값 그룹은 따옴표 꼴마다 하나이고 그중 하나만 참여한다(`lastindex`).
    job_matchers = [(match.group(1), match.group(match.lastindex or 1))
                    for match in _JOB_MATCHER.finditer(expr)]
    clean = _blank_strings(expr)
    clean = re.sub(r"\[[^\]]*\]", "[]", clean)
    clean = re.sub(r"(?<![\w:.])offset\s+-?\d+[a-z]+(?:\d+[a-z]+)*", " ", clean)
    counter_arguments = _COUNTER_FUNCTION.findall(clean)
    absent_arguments = _ABSENT.findall(clean)
    has_aggregation = _AGGREGATION.search(clean) is not None
    absent_selectors = [match.group(1) or "" for match in _ABSENT_SELECTOR.finditer(clean)]
    absent_labels = {label for body in absent_selectors for label in _EQUALITY_MATCHER.findall(body)}
    clause_labels: dict[str, set[str]] = {}
    uses_without = False

    def take_clause(match: re.Match[str]) -> str:
        nonlocal uses_without
        kind = match.group(1)
        labels = {name.strip() for name in match.group(2).split(",") if name.strip()}
        clause_labels.setdefault(kind, set()).update(labels)
        if kind == "without":
            uses_without = True
        return " " * len(match.group(0))

    clean = _CLAUSE.sub(take_clause, clean)
    metrics: list[tuple[str, str | None]] = []
    matchers: list[tuple[int, int, str]] = []
    for match in re.finditer(r"\{([^{}]*)\}", clean):
        matchers.append((match.start(), match.end(), match.group(1)))
    blanked = list(clean)
    for start, end, _ in matchers:
        for position in range(start, end):
            blanked[position] = " "
    bare = "".join(blanked)
    for match in re.finditer(r"(?<![\w.:])[A-Za-z_:][A-Za-z0-9_:]*", bare):
        name = match.group(0)
        tail = bare[match.end():].lstrip()
        if name in _KEYWORDS or tail.startswith("("):
            continue
        selector: str | None = None
        for start, end, body in matchers:
            if start == match.end() or (start >= match.end() and not bare[match.end():start].strip()):
                selector = body
                break
        metrics.append((name, selector))
    # `{...}`만 있는 선택자(이름 없음)의 job 검사는 job_matchers가 맡는다.
    return ExprInfo(metrics, clause_labels, has_aggregation, uses_without, counter_arguments,
                    absent_arguments, job_matchers, bool(absent_selectors), absent_labels)


# ── 검사 ─────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Problem:
    path: str
    line: int
    code: str
    message: str

    def render(self) -> str:
        return f"{self.path}:{self.line}: {self.code} {self.message}"


def _duration_ok(value: object) -> bool:
    return isinstance(value, str) and (value == "0" or _DURATION.fullmatch(value) is not None)


def _text(value: object) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def check_rules(document: object, config: Config, path: str) -> list[Problem]:
    problems: list[Problem] = []

    def add(line: int, code: str, message: str) -> None:
        problems.append(Problem(path, line, code, message))

    if not isinstance(document, Map) or not isinstance(document.get("groups"), Seq):
        add(1, "PRL001", "최상위 `groups` 목록이 없다")
        return problems
    for key in document:
        if key != "groups":
            add(document.key_lines.get(key, 1), "PRL001", f"알 수 없는 최상위 키 {key!r}")
    seen: dict[str, int] = {}
    alerts: list[tuple[str, int, Map, ExprInfo | None]] = []
    for group in document["groups"]:
        if not isinstance(group, Map) or not _text(group.get("name")) or not isinstance(
                group.get("rules"), Seq):
            line = group.line if isinstance(group, (Map, Seq)) else 1
            add(line, "PRL001", "그룹에는 `name`과 `rules` 목록이 있어야 한다")
            continue
        for rule in group["rules"]:
            if not isinstance(rule, Map):
                add(group.line, "PRL001", "규칙은 매핑이어야 한다")
                continue
            if "record" in rule:
                continue  # record 규칙은 이 검사기의 대상이 아니다
            line = rule.key_lines.get("alert", rule.line)
            name = _text(rule.get("alert"))
            if name is None:
                add(line, "PRL001", "규칙에 `alert` 이름이 없다")
                continue
            for key in rule:
                if key not in _RULE_KEYS:
                    add(rule.key_lines[key], "PRL001", f"{name}: 알 수 없는 규칙 키 {key!r}")
            expr = _text(rule.get("expr"))
            if expr is None:
                add(line, "PRL001", f"{name}: `expr`가 비어 있다")
            if not _ALERT_NAME.fullmatch(name) or not name.startswith(config.alert_prefix):
                add(line, "PRL002", f"{name}: 이름은 `{config.alert_prefix}`로 시작하는 영숫자여야 한다")
            if name in seen:
                add(line, "PRL002", f"{name}: 이름이 {seen[name]}줄과 중복된다")
            seen[name] = line
            alerts.append((name, line, rule, analyze_expr(expr) if expr else None))
    for name, line, rule, info in alerts:
        labels = rule.get("labels")
        severity = labels.get("severity") if isinstance(labels, Map) else None
        if severity not in SEVERITIES:
            add(line, "PRL003", f"{name}: labels.severity는 {'·'.join(SEVERITIES)} 중 하나여야 한다")
        annotations = rule.get("annotations")
        texts: dict[str, str] = {}
        for key in ("summary", "description"):
            value = _text(annotations.get(key)) if isinstance(annotations, Map) else None
            if value is None:
                add(line, "PRL004", f"{name}: annotations.{key}가 없거나 비어 있다(Telegram 제목·본문)")
            else:
                texts[key] = value
        for key in ("for", "keep_firing_for"):
            if key in rule and not _duration_ok(rule[key]):
                add(rule.key_lines[key], "PRL005", f"{name}: {key} {rule[key]!r}는 Prometheus duration이 아니다")
        if info is None:
            continue
        expr = rule["expr"]
        used = {label for text in texts.values() for label in _LABEL_REF.findall(text)}
        if (info.has_aggregation or info.has_absent) and used:
            if info.uses_without:
                add(line, "PRL006", f"{name}: `without()`는 살아남는 라벨을 증명할 수 없다 — by()를 쓴다")
            else:
                # `ignoring(...)` 라벨은 결과에서 지워지는 쪽이므로 살아남는 라벨이 아니다.
                # `absent(...)`는 인자의 동등 matcher 라벨만 남긴다.
                alive = set(info.absent_labels).union(
                    *(labels for kind, labels in info.clause_labels.items()
                      if kind not in ("without", "ignoring")))
                for label in sorted(used - alive):
                    add(line, "PRL006", f"{name}: description·summary의 $labels.{label}는 집계가 지운다 "
                                        "— by()에 넣거나 문구에서 뺀다")
        allowed = CLOSED_BY_LABELS | config.by_labels
        for kind, labels in sorted(info.clause_labels.items()):
            for label in sorted(labels - allowed):
                add(line, "PRL007", f"{name}: {kind}({label})는 닫힌 라벨 목록에 없다 — "
                                    "설정 by_labels에 선언하거나 뺀다")
        known_jobs = (*config.jobs, *GUARD_JOBS)
        for operator, value in info.job_matchers:
            if operator in ("!=", "!~"):
                add(line, "PRL008", f"{name}: job{operator}{value!r} 부정 선택자는 쓰지 않는다 — "
                                    "설정 jobs를 `job=`·`job=~`로 고른다")
                continue
            if operator == "=":
                ok = value in known_jobs
            else:
                try:
                    ok = any(re.fullmatch(value, job) for job in known_jobs)
                except re.error:
                    ok = False
            if not ok:
                add(line, "PRL008", f"{name}: job{operator}{value!r}가 설정 jobs {list(config.jobs)}와 맞지 않는다")
        for metric, selector in info.metrics:
            if metric == "up" and (selector is None or not _POSITIVE_JOB.search(selector)):
                add(line, "PRL008", f"{name}: `up`은 `job=`·`job=~` 양(positive) 선택자로 job을 골라야 한다")
        declared = config.traffic_counters | config.preinitialized_counters
        for metric in info.counter_arguments:
            if metric.endswith("_total") and metric not in declared:
                add(line, "PRL010", f"{name}: {metric}를 rate/increase에 쓰는데 설정 "
                                    "preinitialized_counters·traffic_counters에 선언되지 않았다(첫 사건 손실 방침)")
        for gauge, companion in config.computed_gauges.items():
            if any(metric == gauge for metric, _ in info.metrics) and gauge not in info.absent_arguments:
                if "keep_firing_for" not in rule:
                    add(line, "PRL009", f"{name}: 계산 gauge {gauge}를 쓰는 규칙에는 keep_firing_for가 있어야 한다")
                if not any(companion in other.absent_arguments
                           for _n, _l, _r, other in alerts if other is not None):
                    add(line, "PRL009", f"{name}: {gauge}의 상태 불명 짝 `absent({companion})` 규칙이 없다")
        if _DAGSTER_RUN_FAILURE.search(expr):
            add(line, "PRL012", f"{name}: Dagster run 실패를 세는 규칙은 두지 않는다(앱 Telegram·plane watchdog가 맡는다)")
    return problems


def _tested_alerts(document: object) -> dict[str, bool] | None:
    """promtool 시험 파일의 `alert_rule_test`를 읽어 {alertname: 울림을 기대하는 시험이 있는가}.

    `exp_alerts`가 비었거나 없는 사례(`alertname: X` + `exp_alerts: []`)는 "안 울린다"는 음성
    사례일 뿐이므로 그 규칙이 시험됐다는 증거가 아니다 — 규칙마다 `exp_alerts`가 한 개 이상인
    사례가 하나는 있어야 한다. 구조가 다르면 None.
    """
    if not isinstance(document, Map) or not isinstance(document.get("tests"), Seq):
        return None
    tested: dict[str, bool] = {}
    for case in document["tests"]:
        if not isinstance(case, Map):
            return None
        entries = case.get("alert_rule_test")
        if entries is None:
            continue
        if not isinstance(entries, Seq):
            return None
        for entry in entries:
            if not isinstance(entry, Map):
                return None
            alertname = entry.get("alertname")
            if not isinstance(alertname, str) or not alertname:
                return None
            expected = entry.get("exp_alerts")
            fires = isinstance(expected, Seq) and len(expected) > 0
            tested[alertname] = tested.get(alertname, False) or fires
    return tested


def check_tests(text: str, rule_names: list[str], rules_path: str, path: str) -> list[Problem]:
    problems: list[Problem] = []
    try:
        tested = _tested_alerts(parse_yaml(text))
    except YamlError as error:
        return [Problem(path, error.line, "PRL011", f"시험 파일을 YAML 부분집합으로 읽지 못했다: {error.message}")]
    if tested is None:
        return [Problem(path, 1, "PRL011", "`tests[].alert_rule_test[]`에 문자열 `alertname`이 있는 promtool 시험 구조가 아니다")]
    for name in rule_names:
        if name not in tested:
            problems.append(Problem(path, 1, "PRL011", f"{name}: `alertname: {name}` 시험이 없다 (promtool test는 필수)"))
        elif not tested[name]:
            problems.append(Problem(path, 1, "PRL011", f"{name}: 시험이 모두 `exp_alerts`가 비어 있다 — "
                                                       "울리는 경우를 `exp_alerts`에 하나 이상 시험한다"))
    for name in sorted(set(tested) - set(rule_names)):
        problems.append(Problem(path, 1, "PRL011", f"시험이 규칙에 없는 이름을 가리킨다: {name}"))
    expected = f"/etc/prometheus/{PurePosixPath(rules_path).name}"
    if not re.search(rf"^\s*-\s*[\"']?{re.escape(expected)}[\"']?\s*$", text, re.MULTILINE):
        problems.append(Problem(path, 1, "PRL011", f"rule_files에 `{expected}`가 없다(workflow가 규칙 디렉터리를 /etc/prometheus로 마운트한다)"))
    return problems


def lint(root: Path, config: Config) -> tuple[int, list[Problem]]:
    rules_file = root / config.rules
    if not rules_file.is_file():
        return 0, [Problem(config.rules, 1, "PRL001", "규칙 파일이 없다")]
    try:
        document = parse_yaml(rules_file.read_text(encoding="utf-8"))
    except YamlError as error:
        return 0, [Problem(config.rules, error.line, "PRL001", f"YAML 부분집합으로 읽지 못했다: {error.message}")]
    except UnicodeDecodeError:
        return 0, [Problem(config.rules, 1, "PRL001", "UTF-8이 아니다")]
    problems = check_rules(document, config, config.rules)
    if not isinstance(document, Map):
        return 0, problems  # 빈 파일(None)·최상위 목록 등: PRL001은 check_rules가 이미 냈다
    names = [rule.get("alert") for group in (document.get("groups") or [])
             if isinstance(group, Map) and isinstance(group.get("rules"), Seq)
             for rule in group["rules"] if isinstance(rule, Map) and isinstance(rule.get("alert"), str)]
    tests_file = root / config.tests
    if not tests_file.is_file():
        problems.append(Problem(config.tests, 1, "PRL011", "규칙 시험 파일이 없다 (promtool test rules는 필수)"))
    else:
        try:
            problems += check_tests(tests_file.read_text(encoding="utf-8"), names, config.rules, config.tests)
        except UnicodeDecodeError:
            problems.append(Problem(config.tests, 1, "PRL011", "UTF-8이 아니다"))
    return len(names), problems


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Prometheus 경보 규칙 파일 검사(PA-n)")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--config", help=f"저장소 상대 TOML(기본 {DEFAULT_CONFIG}, 필수)")
    parser.add_argument("--print-paths", action="store_true",
                        help="검사하지 않고 설정의 규칙·시험 파일 경로를 `rules=`·`tests=` 줄로 출력(workflow가 promtool에 쓴다)")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        config = load_config(root, args.config)
    except ConfigError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    if args.print_paths:
        print(f"rules={config.rules}")
        print(f"tests={config.tests}")
        return 0
    count, problems = lint(root, config)
    for problem in problems:
        print(problem.render(), file=sys.stderr)
    if not problems:
        print(f"Prometheus 규칙 검사 통과 (규칙 {count}개)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
