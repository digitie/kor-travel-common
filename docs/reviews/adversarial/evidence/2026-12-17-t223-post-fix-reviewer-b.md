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

## 마무리 확인 1(`0353cf4..b5386b3`, 관찰 `b5386b3`)

Verdict **BLOCK**. B-P2-07 FIXED as stated, B-P3-02 FIXED(단독 `X`는 남음). 새 **B-P1-04**: `walk`가 명시 키만 먼저 보고 dict·list·tuple 값은 바로 순회해 정본 비밀 키(`credentials`·`api_tokens`·`secret`·`session`) 아래 값을 통째로 가리지 않는다. `ops.redaction.redact_value`와 결과가 다르다. 권고: 순회 전에 `is_sensitive_key`를 함께 보고 대조 시험 추가. `_normalize` 중복은 선택 정리.

## 마무리 확인 2(`b5386b3..4040e2c`, 관찰 `4040e2c705ebb2c23481625c37a94d8264e9d408`)

Verdict **PASS**. 16 passed(단독 실행; 전체 tests는 dagster 미설치로 미실행, ruff 미설치로 lint 미실행). B-P1-04 FIXED — 8개 입력에서 `redact_secrets`와 `redact_value` 결과 일치, 시험 고정. B-P2-07 유지, B-P3-02 FIXED(`X`·`x`·`X-KTG`·`x-ktg` 거부, `XK`·`Xavier`는 정상 AppId). 중복 정규화 제거. P3 nit: `AuthEventRecord` 앞 공백 세 줄(ruff 기본 규칙 밖). 누적: B 영역 P0·P1·P2 미해결 없음.

## main 병합 뒤 재확인(관찰 `eada5b49b4d16e456c5ad2eddec32ce0ae921551`)

Verdict **PASS**. 시험 16/16(단독). secret-scan 예외는 시험 파일·두 규칙으로 한정되어 적절, 원본 evidence 32행 수정은 의미 보존, CHANGELOG·journal·리뷰 색인 충돌 해소 정확. #228의 가림 규칙 변경 뒤에도 `redact_secrets`와 `redact_value` 5개 입력 결과 일치, 명시 키 우선 유지. 버전 1.5.0·1.7.0과 새 extra lock 정합. **B-P3-03** 원본 evidence 수정을 리뷰 기록에 남길 것, **B-P3-04** `""` scope 선택지 제출 불가(A-P3-10과 같음). 누적: B 영역 미해결 없음.
