# 2026-12-17 T-223 post-fix Reviewer B 원본

- 관찰 commit `0353cf4da0cadde12a10d88fa178fc41c2b4d4b7`(delta 27 파일), commit object-only + `git archive` scratch에서 CPython 3.14.3 `python -I` 실측, `test_settings_contracts.py` 16 passed, `settings`·`admin_roles` import 뒤 pydantic·fastapi·starlette·sqlalchemy 미적재. reviewer-a evidence 미열람. UI vitest·tarball·Next 스모크·CI 미실행.
- Verdict: **CONDITIONAL**(P0·P1 없음, 새 P2 1건)

## 이전 finding

B-P1-01 FIXED(ADR-024, ADR-015 상태·색인, AC-12, T-312 관계). B-P1-02 FIXED(상수 제거, M8.1 헤더 함수, AC-14, T-308). B-P1-03 FIXED(정본 Redactor, 정규화, `[REDACTED]`, TypeError; 잔여는 B-P2-07). B-P2-01~06 FIXED(B-P2-04는 작성자 확인으로, 소비자 저장소 대조는 미검증). B-P3-01 FIXED / REJECTED_WITH_EVIDENCE 수용.

## 새 finding

- **B-P2-07** 정본 규칙의 `contract_allow_keys`(`signature`·`opensignatures`·`samesignaturecount30d`)가 호출자가 명시한 키보다 먼저 판정되어 `redact_secrets({'signature':'whsec_…'}, ['signature'])`가 원문을 남긴다. "더할 수만 있다"는 문서와 충돌. 명시 키가 허용 키보다 우선하게 하거나 해당 키를 ValueError로 거부하고 시험으로 고정할 것.
- **B-P3-02** `_APP_ID`가 `X-` 접두를 받아 `roles_header_name('X-KTG')` → `X-X-KTG-Roles`. 앞의 `X-`를 거부할 것.

## finding 없음

core 전용 import, 미발행 함수의 동작 변화(빈 문자열 토큰 가림·tuple→list·키 문자열화), Python 3.11, 버전·lock 무변경, 정본 관계(ADR-024↔AC↔§4.9), task 원장 수, 리뷰 아카이브, SPDX.
