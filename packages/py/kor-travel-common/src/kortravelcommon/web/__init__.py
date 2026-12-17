# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""FastAPI·ASGI 공용 웹 계층(extra ``web``).

하위 모듈은 서로 독립이며 필요한 것만 import한다. 이 패키지 자체는 아무것도 import하지 않아
``[web]`` extra 없이 ``kortravelcommon.web``을 열어도 실패하지 않는다.

| 모듈 | 내용 |
|---|---|
| ``problems`` | RFC 7807 problem 본문, 가산 ``code`` 멤버, ``Retry-After`` |
| ``db_errors`` | 일시 DB 불가·읽기 경합 분류(``pg_errors`` 위) |
| ``transient_db`` | 응답 시작 전 일시 DB 오류를 503 problem으로 바꾸는 ASGI 미들웨어 |
| ``deadline`` | handler 전체 상한 route와 요청 읽기 마감·문장 상한 |

채택 절차는 ``docs/runbooks/web-layer-adoption.md``가 정본이다.
"""
