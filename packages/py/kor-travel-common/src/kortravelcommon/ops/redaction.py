# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""운영 콘솔 가림(redaction) — 규칙 정본은 같은 디렉터리의 `redaction.json` 하나다.

설계 `docs/architecture/ops-console.md` §10. 저장 전(원장 `emit_event` 직전, 로그·호출 로그·
동작 사유 저장 직전)과 응답 직렬화 직전, 외부로 나가는 경보 본문에 적용한다. UI는 같은 JSON에서
생성한 `ops-redaction.gen.ts`로 한 번 더 가린다(이중 방어). 두 구현은 공용 벡터
(`tests/ops/redaction_vectors.json`)로 동등성을 시험한다.

앱은 `Redactor(extra_...)`로 규칙을 **더할** 수 있으나 뺄 수 없다.

한계: 이메일 가림은 로컬 부분을 최대 64자까지 본다(RFC 5321 상한). 그보다 긴 로컬 부분은 끝 64자와
도메인만 가려지고 앞부분은 남는다. URL 밖 맨 `&` 뒤 `code`의 1~10자리 숫자 값은 행정
코드로 보고 남긴다(`region=seoul&code=11`, 폼 본문의 숫자 일회용 인증번호도 남는다). URL 안
`?code=`는 값과 무관하게 가린다.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import cache
from importlib import resources
from typing import Any
from urllib.parse import unquote_plus

from .request_id import is_valid_request_id

__all__ = [
    "Redactor",
    "default_redactor",
    "is_observation_id",
    "load_rules",
    "redact_observation",
    "redact_text",
    "redact_url",
    "redact_value",
]

_ROW_ID = re.compile(r"[crl]_[0-9a-f]{12}4[0-9a-f]{3}[89ab][0-9a-f]{15}")
_ID_FIELDS = frozenset({"ref", "log_id", "request_log_id", "call_id", "run_id", "request_id"})
_TEMPLATE_GROUP = re.compile(r"\{([0-9]{1,2})\}")  # 치환 틀의 그룹 번호(0~99)
#: query 이름 비교용 — 영숫자만 남긴다(`key%20`·`key%00`·`key[]`·`X-Amz-Credential`).
_NON_ALNUM = re.compile(r"[^a-z0-9]")
#: URL 밖·인코딩된 구분자 뒤의 매개변수(`a b&key=…`·`&amp;code=…`·JSON `\u0026key=…`).
_LOOSE_PARAM = re.compile(r"(&(?:amp;)?|\\u0026)([^=&\s\"'<>#?;]{1,64})=([^&#\s\"'<>]*)")
#: 매개변수 값 안의 중첩 query를 다시 읽는 깊이 상한. 넘으면 값을 통째로 가린다(fail closed).
_MAX_NESTED_QUERY = 8
#: URL 밖 맨 `&code=`에서 남기는 값(행정구역 코드).
_REGION_CODE = re.compile(r"[0-9]{1,10}")


def is_observation_id(field: str, value: object) -> bool:
    """관측 행의 공개 ID 열과 값 형식을 함께 검사한다. 비밀값 검사는 별도로 적용한다."""
    return field in _ID_FIELDS and isinstance(value, str) and (
        is_valid_request_id(value)
        or (field not in {"request_id", "run_id"} and _ROW_ID.fullmatch(value) is not None)
    )


@cache
def load_rules() -> dict[str, Any]:
    """패키지에 들어 있는 규칙 JSON을 읽는다(읽기 전용으로 다룬다)."""
    text = resources.files(__package__).joinpath("redaction.json").read_text("utf-8")
    return json.loads(text)


def _normalize_key(key: str) -> str:
    return key.lower().replace("-", "").replace("_", "")


def _compile(pattern: str, flags: str) -> re.Pattern[str]:
    value = 0
    for flag in flags:
        if flag != "i":
            raise ValueError(f"지원하지 않는 정규식 flag: {flag!r}")
        value |= re.IGNORECASE
    return re.compile(pattern, value)


_HOST = re.compile(r"\[[0-9A-Fa-f:.]*(?:%[A-Za-z0-9._~%-]+)?\]|[A-Za-z0-9._~%-]*")
_INFRA_IPV6 = re.compile(r"::1$|f[cd][0-9a-f]{2}:|fe[89ab][0-9a-f]:")
_PORT_ONLY = re.compile(r"[0-9]{0,5}")
_B64_TOKEN = re.compile(r"[A-Za-z0-9+/_-]+=+")
_PORT = re.compile(r":[0-9]{1,5}")
_SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9+.-]{0,31}")
_NUMERIC_HOST = re.compile(r"(?:0[xX][0-9A-Fa-f]+|[0-9]+)(?:\.(?:0[xX][0-9A-Fa-f]+|[0-9]+)){0,3}")


def _ipv4_int(text: str) -> int | None:
    """정규 점 4개 10진 IPv4만(앞자리 0은 8진 해석이 갈려 받지 않는다)."""
    parts = text.split(".")
    if len(parts) != 4:
        return None
    value = 0
    for part in parts:
        if (not part.isascii() or not part.isdigit() or len(part) > 3 or int(part) > 255
                or (len(part) > 1 and part[0] == "0")):
            return None
        value = (value << 8) | int(part)
    return value


def _cidr(text: str) -> tuple[int, int]:
    base, _, bits = text.partition("/")
    net = _ipv4_int(base)
    if net is None or not bits.isdigit() or not 0 <= int(bits) <= 32:
        raise ValueError(f"잘못된 CIDR: {text!r}")
    mask = (0xFFFFFFFF << (32 - int(bits))) & 0xFFFFFFFF
    return net & mask, mask


def _expand(template: str, match: re.Match[str]) -> str:
    return _TEMPLATE_GROUP.sub(lambda m: match.group(int(m.group(1))) or "", template)


@dataclass(frozen=True)
class _Pattern:
    regex: re.Pattern[str]
    replace: str
    requires: tuple[str, ...] = ()
    fold: bool = False
    skip_infra_ipv4: bool = False
    pre_url: bool = False
    post_text: bool = False

    def applies(self, text: str, lowered: str) -> bool:
        """싼 사전 검사: `requires` 문자열이 하나도 없으면 정규식을 돌리지 않는다."""
        if not self.requires:
            return True
        hay = lowered if self.fold else text
        return any(r in hay for r in self.requires)


class Redactor:
    """규칙 JSON + 앱이 더한 규칙으로 값을 가린다. 인스턴스는 불변이고 스레드 안전하다."""

    def __init__(
        self,
        *,
        extra_key_substrings: Iterable[str] = (),
        extra_key_exact: Iterable[str] = (),
        extra_query_params: Iterable[str] = (),
        extra_query_suffixes: Iterable[str] = (),
        extra_value_patterns: Iterable[tuple[str, str]] = (),
    ) -> None:
        rules = load_rules()
        self.replacement: str = rules["replacement"]
        self.pii_replacement: str = rules["pii_replacement"]
        self._substrings = tuple(rules["key_substrings"]) + tuple(
            _normalize_key(s) for s in extra_key_substrings
        )
        self._exact = frozenset(rules["key_exact"]) | {_normalize_key(s) for s in extra_key_exact}
        self._allow = frozenset(rules["contract_allow_keys"])
        self._query_exact = frozenset(rules["query_param_exact"]) | {
            _normalize_key(s) for s in extra_query_params
        }
        # 공용 규칙에는 끝말 규칙이 없다(비밀 아닌 `*_key` 식별자 보호). 앱이 opt-in으로 더한다.
        self._query_suffixes = tuple(_normalize_key(s) for s in extra_query_suffixes)
        self._opaque_min = int(rules["query_value_min_opaque_length"])
        self._opaque = re.compile(r"[A-Za-z0-9+/=_%.-]+")
        self._url = re.compile(rules["url_pattern"])
        self._relative_url = re.compile(rules["relative_url_pattern"])
        compiled = tuple(
            _Pattern(_compile(p["pattern"], p["flags"]), p["replace"],
                     tuple(p.get("requires", ())), "i" in p["flags"],
                     pre_url=bool(p.get("pre_url")), post_text=bool(p.get("post_text")))
            for p in rules["value_patterns"]
        )
        self._values = tuple(p for p in compiled if not p.post_text) + tuple(
            _Pattern(re.compile(p), r) for p, r in extra_value_patterns
        )
        # `post_text` 패턴은 URL·조각으로 나눠 가린 뒤 합친 전체 텍스트에 한 번 더 건다
        # (URL 정규식이 TAB에서 끊겨 앞뒤가 다른 조각에 있는 query 값 꼬리).
        self._post = tuple(p for p in compiled if p.post_text)
        self._pii = tuple(
            _Pattern(_compile(p["pattern"], p["flags"]), self.pii_replacement,
                     tuple(p.get("requires", ())), "i" in p["flags"],
                     bool(p.get("skip_infra_ipv4")))
            for p in rules["pii_patterns"]
        )
        self._host_placeholder: str = rules["url_host_placeholder"]
        self._userinfo_placeholder: str = rules["url_userinfo_placeholder"]
        self._infra = tuple(_cidr(c) for c in rules["infra_ipv4_cidrs"])

    # 키 판정 -----------------------------------------------------------------
    def is_sensitive_key(self, key: str) -> bool:
        """키 이름이 비밀을 담는 이름인가(소문자·`-`·`_` 제거 뒤 부분 문자열/정확 일치)."""
        norm = _normalize_key(key)
        if norm in self._allow:
            return False
        return norm in self._exact or any(s in norm for s in self._substrings)

    def _is_sensitive_param(self, name: str, value: str, opaque: bool = True) -> bool:
        decoded = unquote_plus(name).lower()
        if decoded.startswith("amp;"):  # HTML escape된 구분자(`&amp;code=`)
            decoded = decoded[4:]
        norm = _NON_ALNUM.sub("", decoded)
        # 계약 허용 키는 JSON 키에만 적용한다(`Signature=` 같은 query 서명은 가린다).
        if norm in self._query_exact or norm in self._exact or (
            self._query_suffixes and norm.endswith(self._query_suffixes)
        ) or any(s in norm for s in self._substrings):
            return True
        return (opaque and len(value) >= self._opaque_min
                and self._opaque.fullmatch(value) is not None)

    def _redact_pairs(self, part: str, opaque: bool = True, depth: int = 0) -> str:
        """`&`로 나눈 매개변수의 비밀 값을 가린다. `opaque=False`면 이름 규칙만 쓴다.

        비밀이 아닌 매개변수의 값 안도 다시 본다: 중첩 query(`next=https://y/q?key=…`·`a=1?key=…`)와
        `;` 구분 매개변수(`a=1;code=…`, Geo 두 번째 단계). 앞 단계가 이미 가린 값은 그대로 둔다."""
        out = []
        for pair in part.split("&"):
            name, sep, value = pair.partition("=")
            if not sep or value == self.replacement:
                out.append(pair)
            elif self._is_sensitive_param(name, value, opaque):
                out.append(f"{name}={self.replacement}")
            elif "?" in value:
                if depth >= _MAX_NESTED_QUERY:
                    out.append(f"{name}={self.replacement}")
                else:
                    out.append(f"{name}={self._redact_query(value, opaque, depth + 1)}")
            elif ";" in value:
                out.append(f"{name}={self._redact_semicolon_pairs(value, opaque)}")
            else:
                out.append(pair)
        return "&".join(out)

    def _redact_semicolon_pairs(self, value: str, opaque: bool) -> str:
        out = []
        for index, item in enumerate(value.split(";")):
            name, sep, sub = item.partition("=")
            if index and sep and sub != self.replacement and self._is_sensitive_param(
                name, sub, opaque
            ):
                out.append(f"{name}={self.replacement}")
            else:
                out.append(item)
        return ";".join(out)

    # 값 가림 -----------------------------------------------------------------
    def is_infra_ipv4(self, text: str) -> bool:
        """사설·loopback·link-local·CGNAT IPv4인가(기반 시설 주소 — 개인정보 아님)."""
        value = _ipv4_int(text)
        return value is not None and any((value & mask) == net for net, mask in self._infra)

    def _redact_host(self, host: str) -> str:
        """host 하나 — 기반 시설 IP·일반 host 이름은 그대로, 나머지는 파싱 가능한 자리표시자로.

        끝의 `.`(문장 마침표·FQDN 점)은 떼고 판정한 뒤 다시 붙인다."""
        core = host.rstrip(".")
        if core != host:
            return self._redact_host(core) + host[len(core):] if core else host
        if host.startswith("[") and host.endswith("]"):
            inner = host[1:-1].lower().partition("%")[0]  # zone id(`%25eth0`)는 판정에서 뺀다
            if inner.startswith("::ffff:") and _ipv4_int(inner[7:]) is not None:
                return host if self.is_infra_ipv4(inner[7:]) else self._host_placeholder
            if _INFRA_IPV6.match(inner):
                return host  # loopback·link-local·ULA(_INFRA_IPV6) — 기반 시설
            return self._host_placeholder if inner else host  # 공인 IPv6
        if _ipv4_int(host) is not None:
            return host if self.is_infra_ipv4(host) else self._host_placeholder
        if host and _NUMERIC_HOST.fullmatch(host):
            return self._host_placeholder  # 0 붙은 8진·10진·16진 표기 IP — 해석이 갈린다
        if host and self._redact_plain(host) != host:
            return self._host_placeholder  # host 이름에 개인정보·앱 추가 패턴
        return host

    @staticmethod
    def _is_userinfo(text: str) -> bool:
        """`@` 앞이 userinfo인가(애매하면 userinfo로 보고 가린다).

        `?`·`#`·`=`가 없거나 base64 패딩 토큰이면 userinfo. 있으면 그보다 앞에 `:`가 있어야 하고,
        `:` 뒤가 포트 숫자뿐이며 바로 `?`, 그 뒤에 `=`가 오는 모양(`host:443?e=a@b`)만 query다.
        `user:pa?ss@`·`u:1234?ab@`·`app:2024#P@`는 userinfo. `:` 없는 토큰에 `?`·`#`가 섞인
        userinfo(`tok#en@`)는 구분하지 못한다(§10 한계)."""
        cut = min((i for i in (text.find("?"), text.find("#"), text.find("=")) if i >= 0),
                  default=-1)
        if cut < 0 or _B64_TOKEN.fullmatch(text):
            return True  # `?#=` 없음, 또는 base64 패딩으로 끝나는 토큰(`dGVzdA==@`)
        colon = text.find(":", 0, cut)
        if colon < 0:
            return False
        # `:` 뒤가 포트 숫자뿐이면 host:port일 수도, 숫자로 시작하는 비밀번호일 수도 있다.
        # query는 거의 언제나 `=`를 담으므로 `=`가 있을 때만 query로 본다(비밀번호 유출보다 낫다).
        return not (_PORT_ONLY.fullmatch(text[colon + 1:cut]) and text[cut] == "?"
                    and "=" in text[cut:])

    def redact_url(self, url: str) -> str:
        """URL 하나를 파싱 가능한 모양으로 가린다: userinfo → `redacted@`, host는 `_redact_host`,
        포트는 그대로, 나머지(경로·query·fragment·뒤에 붙은 텍스트)는 값·개인정보 가림."""
        scheme, sep, rest = url.partition("://")
        if not sep:
            return self._redact_plain(self._redact_query(url))
        if not _SCHEME.fullmatch(scheme):  # URL 하나가 아니라 자유 텍스트를 받았다
            return self.redact_text(url)
        slash = rest.find("/")
        segment = rest if slash < 0 else rest[:slash]
        at = segment.rfind("@")
        prefix = ""
        if at >= 0:
            if self._is_userinfo(segment[:at]):
                prefix = f"{self._userinfo_placeholder}@"
                rest = rest[at + 1:]
        host_match = _HOST.match(rest)
        host = host_match.group(0) if host_match else ""
        rest = rest[len(host):]
        port_match = _PORT.match(rest)
        port = port_match.group(0) if port_match else ""
        rest = rest[len(port):]
        return (scheme + "://" + prefix + self._redact_host(host) + port
                + self._redact_plain(self._redact_query(rest)))

    def _redact_query(self, url: str, opaque: bool = True, depth: int = 0) -> str:
        """query·fragment의 비밀 매개변수 값을 가린다."""
        base, qsep, rest = url.partition("?")
        if qsep:
            query, fsep, fragment = rest.partition("#")
            result = base + "?" + self._redact_pairs(query, opaque, depth)
            if fsep:
                result += "#" + (
                    self._redact_pairs(fragment, opaque, depth) if "=" in fragment else fragment
                )
            return result
        base, fsep, fragment = url.partition("#")
        if fsep and "=" in fragment:
            return base + "#" + self._redact_pairs(fragment, opaque, depth)
        return url

    def _sub_outside_urls(self, pattern: _Pattern, text: str) -> str:
        """URL 밖에서 시작하는 일치만 바꾼다 — `http://token-service:8080/…`의 host:port를
        할당으로 오인해 URL을 깨지 않게 한다(URL 안은 `redact_url`이 맡는다)."""
        spans = [m.span() for m in self._url.finditer(text)]

        def repl(m: re.Match[str]) -> str:
            if any(start <= m.start() < end for start, end in spans):
                return m.group(0)
            return _expand(pattern.replace, m)

        return pattern.regex.sub(repl, text)

    def redact_text(self, text: str) -> str:
        """자유 텍스트: URL은 `redact_url`(구조 유지)로, 그 밖은 값 패턴 → 개인정보 순서로."""
        return self._post_text(self._redact_text(text))

    def _post_text(self, text: str) -> str:
        for pattern in self._post:
            if pattern.applies(text, text.lower()):
                text = pattern.regex.sub(lambda m, p=pattern: _expand(p.replace, m), text)
        return text

    def _redact_text(self, text: str) -> str:
        if "://" not in text:
            return self._redact_segment(text)
        for pattern in self._values:  # 값이 URL인 할당(`token=https://…`)은 나누기 전에
            if pattern.pre_url and pattern.applies(text, text.lower()):
                text = self._sub_outside_urls(pattern, text)
        out: list[str] = []
        last = 0
        for match in self._url.finditer(text):
            out.append(self._redact_segment(text[last:match.start()]))
            out.append(self.redact_url(match.group(0)))
            last = match.end()
        out.append(self._redact_segment(text[last:]))
        return "".join(out)

    def _relative_query(self, match: re.Match[str]) -> str:
        found = match.group(0)
        head, _, tail = found.partition("?")
        if "/" not in head and "?" in tail and "/" in tail.partition("?")[0]:
            # `what?/v1/x?key=…` — 첫 `?` 앞은 경로가 아니고 뒤에 경로+query가 붙었다.
            return head + "?" + self._redact_query(tail)
        if "/" not in head:
            # 경로 없는 맨 query(`?key=…`·`a?key=…`) — 문장 속 `?`일 수 있어 이름 규칙만 쓴다
            # (긴 불투명 값 규칙은 경로가 있을 때만). `이름=값` 꼴이 아니면 그대로다.
            return self._redact_query(found, opaque=False)
        return self._redact_query(found)

    def _redact_segment(self, text: str) -> str:
        """URL 밖 텍스트: scheme 없는 경로+query(`GET /v1/x?key=…`)·맨 query(`?key=…`)의
        매개변수를 먼저 가린다."""
        if "?" in text:
            text = self._relative_url.sub(self._relative_query, text)
        return self._redact_plain(text)

    def _redact_secrets(self, text: str) -> str:
        for pattern in self._values:
            if pattern.applies(text, text.lower()):
                text = pattern.regex.sub(lambda m, p=pattern: _expand(p.replace, m), text)
        return text

    @staticmethod
    def _is_region_code(name: str, value: str) -> bool:
        """URL 밖 맨 `&code=`의 짧은 숫자 값(행정구역 코드 `11`·`11110`)인가."""
        decoded = unquote_plus(name).lower()
        if decoded.startswith("amp;"):
            decoded = decoded[4:]
        return _NON_ALNUM.sub("", decoded) == "code" and _REGION_CODE.fullmatch(value) is not None

    def _loose_param(self, match: re.Match[str]) -> str:
        lead, name, value = match.group(1), match.group(2), match.group(3)
        if value == self.replacement or not self._is_sensitive_param(name, value, opaque=False):
            return match.group(0)
        # URL 밖 맨 `&` 뒤 `code`의 1~10자리 숫자는 행정 코드로 보고 남긴다(`region=seoul&code=11`).
        # OAuth 인가 코드(영숫자)·`key`·`sig`는 언제나 가린다(폼 본문·raw query string 포함).
        if lead == "&" and self._is_region_code(name, value):
            return match.group(0)
        return f"{lead}{name}={self.replacement}"

    def _redact_plain(self, text: str) -> str:
        if "&" in text or "\\u0026" in text:
            text = _LOOSE_PARAM.sub(self._loose_param, text)
        text = self._redact_secrets(text)
        for pattern in self._pii:
            if pattern.applies(text, text.lower()):
                if pattern.skip_infra_ipv4:
                    text = pattern.regex.sub(
                        lambda m, p=pattern: m.group(0) if self.is_infra_ipv4(m.group(0))
                        else p.replace,
                        text,
                    )
                else:
                    text = pattern.regex.sub(pattern.replace, text)
        return text

    def redact_observation(self, row: Mapping[str, Any]) -> dict[str, Any]:
        """서버가 구성한 관측 행에만 쓴다. 형식이 맞는 최상위 ID는 값 패턴으로 부분 치환하지 않는다.

        기본 전화번호 규칙은 UUID에는 맞지 않고(16진 경계) ULID에는 사실상 맞지 않으므로,
        이 예외는 앱이 더한 값 패턴이 ID 일부를 바꿔 검색·연결을 깨지 않게 하는 방어다
        (맞으면 통째로 가린다).

        앱의 추가 키·값 가림은 그대로 적용한다. 메시지와 세부 JSON은 중첩된 키 이름과
        무관하게 일반 가림을 거치므로 임의 입력을 이 함수에 직접 넘기지 않는다.
        """
        out: dict[str, Any] = {}
        for key, value in row.items():
            if value is not None and self.is_sensitive_key(key):
                out[key] = self.replacement
            elif is_observation_id(key, value):
                out[key] = value if self._redact_secrets(value) == value else self.replacement
            else:
                out[key] = self.redact_value(value)
        return out

    def redact_value(self, value: Any) -> Any:
        """JSON 호환 값을 재귀로 가린다. 비밀 키의 값(null 제외)은 통째로 치환한다."""
        if isinstance(value, str):
            return self.redact_text(value)
        if isinstance(value, Mapping):
            out: dict[str, Any] = {}
            for key, item in value.items():
                key_text = str(key)
                if item is not None and self.is_sensitive_key(key_text):
                    out[key_text] = self.replacement
                else:
                    out[key_text] = self.redact_value(item)
            return out
        if isinstance(value, (list, tuple)):
            return [self.redact_value(item) for item in value]
        return value


@cache
def default_redactor() -> Redactor:
    return Redactor()


def redact_text(text: str) -> str:
    return default_redactor().redact_text(text)


def redact_url(url: str) -> str:
    return default_redactor().redact_url(url)


def redact_value(value: Any) -> Any:
    return default_redactor().redact_value(value)


def redact_observation(row: Mapping[str, Any]) -> dict[str, Any]:
    """신뢰하는 관측 행의 최상위 ID만 형식 검증 후 보존한다."""
    return default_redactor().redact_observation(row)
