# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""FastAPI·ASGI 공용 웹 계층(extra ``web``).

하위 모듈은 서로 독립이며 필요한 것만 import한다. 이 패키지 자체는 아무것도 import하지 않아
``[web]`` extra 없이 ``kortravelcommon.web``을 열어도 실패하지 않는다.

| 모듈 | 내용 |
|---|---|
| ``problems`` | RFC 7807 problem 본문, 가산 ``code`` 멤버, ``Retry-After`` |
| ``db_errors`` | 일시 DB 불가·읽기 경합 분류(``pg_errors`` 위, FastAPI 없이 import) |
| ``transient_db`` | 응답 시작 전 일시 DB 오류를 503 problem으로 바꾸는 ASGI 미들웨어 |
| ``deadline`` | handler 전체 상한 route(``deadline_route``)와 단계 표시 |
| ``read_budget`` | 요청 읽기 마감·문장 상한·마감 연동 pool(FastAPI 없이 import, SQLAlchemy만) |
| ``admission`` · ``rate_limit`` | 동시성 입장 제한, 고정 창 요청 수 제한 |
| ``security_headers`` | API 기본 보안 헤더 |
| ``client_ip`` · ``geoip`` | 신뢰 proxy 뒤 client IP, 대한민국 IP 게이트 |
| ``conditional`` · ``offload`` | 내용 ETag·304, worker thread 직렬화·gzip |
| ``timing`` · ``result_cache`` | Server-Timing·느린 요청 로그, release 키 결과 캐시 |
| ``timing_context`` | 요청 계수 문맥·분리 적재 비용 귀속(Starlette 없이 import) |
| ``warmup`` | 기동 warmup·``/ready`` 상태 |
| ``admin_roles_issues`` | 관리 셸 역할 형식 오류 보고 라우터·상한기(FastAPI, Prometheus 없음) |
| ``admin_roles_issues_metrics`` | 위 보고의 Prometheus 카운터 도우미(extra ``prometheus`` 필요) |
| ``service_tokens`` | 앱끼리의 접근 키 확인. 지금 키와 다음 키를 함께 받고 권한을 나눈다 |
| ``public_api_keys`` | 외부에 발급한 키 확인. 만료, 한도, 허용한 사이트(extra ``pg``·``ops``) |
| ``callers`` | 확인을 통과한 호출자를 요청에 남기고 읽는다 |
| ``access_log`` | uvicorn·httpx 로그에서 주소에 붙은 키를 가리는 필터 |
| ``metrics_auth`` | Prometheus ``/metrics``용 지표 전용 Bearer 의존성(fail-closed, 상수 시간) |

채택 절차는 ``docs/runbooks/web-layer-adoption.md``가 정본이다.
"""
