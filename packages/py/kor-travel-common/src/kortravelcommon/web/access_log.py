# SPDX-License-Identifier: GPL-3.0-or-later AND GPL-3.0-only
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
# Origin: kor-travel-geo@f21d41ef20165a735a63a5701c29b77afb509e53 src/kortravelgeo/api/log_redaction.py
# Derived-From: SecretQueryParamFilter, install_log_redaction
# Modified: 2026-12-23 — 앱 고유의 가림 규칙과 logger 이름을 인자로 받고 로그 수준은 바꾸지 않는다.
"""접근 로그와 오류 로그에서 주소에 붙은 키를 가린다(표준 라이브러리와 ``ops.redaction``만).

uvicorn의 접근 로그는 주소를 query까지 그대로 쓴다. ``?key=``로 키를 받는 앱은 앱을 만드는 함수에서
:func:`install_access_log_redaction`을 부른다. uvicorn은 로그 설정을 먼저 적용하고 앱을 불러오며, 로그
설정은 logger에 붙은 필터를 지우지 않는다.

앞단(gateway, CDN)의 접근 로그는 여기서 가릴 수 없다. 그쪽 형식에서 query를 빼야 한다.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping

from ..ops.redaction import Redactor, default_redactor

__all__ = ["REDACTED_LOGGERS", "SecretQueryLogFilter", "install_access_log_redaction"]

REDACTED_LOGGERS = ("uvicorn.access", "uvicorn.error", "httpx")


class SecretQueryLogFilter(logging.Filter):
    """메시지, 인자, traceback의 비밀값을 가린다. 줄을 버리지는 않는다.

    인자 묶음의 모양은 그대로 둔다. uvicorn의 접근 로그 형식이 자리로 읽는다.
    """

    def __init__(self, redactor: Redactor | None = None) -> None:
        super().__init__()
        self._redact = (redactor or default_redactor()).redact_text

    def _value(self, value: object) -> object:
        if isinstance(value, str):
            return self._redact(value)
        if value is None or isinstance(value, (bool, int, float)):
            return value
        # httpx.URL 같은 객체. 가릴 것이 없으면 객체를 그대로 두어 형식 지정이 깨지지 않게 한다.
        try:
            original = str(value)
        except Exception:
            return value
        redacted = self._redact(original)
        return value if redacted == original else redacted

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(self._value(arg) for arg in record.args)
        elif isinstance(record.args, Mapping):
            record.args = {key: self._value(arg) for key, arg in record.args.items()}
        message = self._value(record.msg)
        if message != record.msg and record.args:
            # 가림이 형식 문자열의 자리표시자를 바꿨다. 원래 문자열로 완성한 뒤 전체를 가린다.
            try:
                message = self._redact(str(record.msg) % record.args)
            except (TypeError, ValueError, KeyError):
                message = record.msg
            else:
                record.args = ()
        record.msg = message
        if record.exc_info and not record.exc_text:
            record.exc_text = logging.Formatter().formatException(record.exc_info)
        if record.exc_text:
            masked = self._redact(record.exc_text)
            if masked != record.exc_text:
                record.exc_text = masked
                # exc_info로 traceback을 다시 만드는 formatter가 가림을 되돌리지 않게 한다.
                record.exc_info = None
        if record.stack_info:
            record.stack_info = self._redact(record.stack_info)
        return True


def install_access_log_redaction(
    redactor: Redactor | None = None, *, loggers: Iterable[str] = REDACTED_LOGGERS
) -> None:
    """logger에 필터를 붙인다. 여러 번 불러도 하나만 붙는다."""
    for name in loggers:
        logger = logging.getLogger(name)
        for item in [item for item in logger.filters if isinstance(item, SecretQueryLogFilter)]:
            logger.removeFilter(item)
        logger.addFilter(SecretQueryLogFilter(redactor))
