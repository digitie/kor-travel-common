# ADR-023: 운영 콘솔을 위해 요청 ID·로그 레코드·호출 로그를 공통화한다(ADR-020 #7 재개방)

- 상태: proposed — 소유자가 2026-12-12 관련 질문(Q4 공용 Telegram, Q7 A안, Q8 표본·보존, Q10 멱등 키 이름)을 설계대로 판정. 최종 리뷰 뒤 accepted로 바꾼다. 승인되면 [ADR-020](020-python-ui-scope-after-resurvey.md)을 `partially superseded by ADR-023`(#7의 request-id 보류 부분과, 운영 표면 `{ops}` 한정의 #2·#9)으로 바꾼다
- 날짜: 2026-12-12
- 근거 문서: [공용 운영 콘솔 설계](../architecture/ops-console.md) §1·§9·§10·§11, [공통화 재조사·계획](../plan/commonization-plan-2026-11-17.md) K-23·K-24, [T-307](../tasks/T-307-request-id-and-metrics.md), [openapi](../standards/openapi.md) M4·M4.1
- Supersedes: ADR-020 결정 표 #7의 "보류(request-id 미들웨어)" 부분, 그리고 **운영 표면 `{ops}`에 한해** #2(응답 본문은 서비스별 계약)·#9(오류 형식은 앱별). #7의 "수락(로깅 설정은 저장소별)"·#8(지표)·#11(재시도·circuit)·#1(OpenAPI export CLI 보류)과, `{ops}` 밖 표면의 #2·#9는 그대로 둔다

## 컨텍스트

ADR-020 #7은 request-id 미들웨어를 "신뢰 정책(`trust_incoming`)과 길이·문자 제한을 정한 뒤 공유"하도록 보류했고, K-24는 지표·로깅·redaction을 "이름·라벨이 대시보드 계약"이라 공유하지 않기로 했다. 그 판정은 각 앱의 **로깅 설정과 지표 이름**에 대한 것이었다.

운영 콘솔(설계 문서 §3)은 그 판정이 다루지 않은 새 요구를 만든다.

- **요청 타임라인**은 여러 앱의 로그·호출·동작을 `request_id`로 합친다(PinVi `admin_request_timeline`이 이미 PinVi와 Map 원천을 합친다). 앱마다 레코드 모양이 다르면 합치는 쪽이 앱 수만큼 변환기를 갖는다.
- **실패 원인 사슬**의 마지막 고리(상위 API 응답)와 **API 호출 화면**의 quota 막대는 아웃바운드 호출 기록이 필요하다. 지금은 PinVi만 httpx hook으로 기록하고(손실 허용 큐), Map·Geo·Transport·Weather는 없다(Transport `raw_api_responses`는 데이터 원천 보관이라 목적이 다르다).
- **가림(redaction)** 규칙이 앱마다 다르다(PinVi `[masked]`·`***`, Transport `[REDACTED]`, 키 목록도 다름). 공용 JSON 보기 창이 "가려졌다"고 보장하려면 규칙이 하나여야 한다.
- request-id의 재개 조건(`trust_incoming`·길이·문자 제한)은 [openapi](../standards/openapi.md) M4.1이 이미 정했다(UUID v4/v7·ULID, 128자 이하 인쇄 가능 ASCII, `trust_incoming=False` 앱 옵션).

## 결정

1. **request-id 미들웨어를 공통화한다.** ADR-020 #7의 재개 조건은 M4.1로 충족됐다. [T-307](../tasks/T-307-request-id-and-metrics.md)의 request-id 절반(순수 ASGI `RequestIdMiddleware`·`current_request_id()`·logging Filter)을 지표와 분리해 구현한다. 지표 절반(#8)은 계속 공유하지 않는다.
2. **운영 저장 레코드의 모양을 공통으로 정한다**: `ops_log`(system 로그)·`ops_request_log`(인바운드)·`ops_call_log`(아웃바운드)·`ops_action`(동작 감사)의 열과 의미(설계 문서 §9.2). common은 DDL 생성기와 레코드를 만드는 훅(`OpsLogHandler`·요청 로그 ASGI 미들웨어·httpx 호출 로그 훅)을 제공한다. 표의 스키마 위치·보존 값·표본 비율은 앱 설정이다.
3. **로깅 설정은 계속 앱 소유다**(ADR-020 #7 수락 부분 유지). handler 구성·format·structlog 설정·stdout 로그는 바꾸지 않는다. `OpsLogHandler`는 앱이 자기 설정에 더하는 handler 하나일 뿐이다.
4. **아웃바운드 호출 로그 훅**은 관측만 한다. 재시도·circuit·timeout 정책은 넣지 않는다(ADR-020 #11 유지). 기록은 손실 허용(메모리 큐, 넘치면 버리고 셈)이어서 업무 호출을 느리게 하거나 실패시키지 않는다. PinVi `api_call_logging`을 이식 원천으로 한다. common `bounded_request`는 hook 금지를 유지하고 `sink` 인자로 같은 모양의 기록을 내며, 일반 httpx client는 `instrument()` hook을 쓴다(소유자 결정 Q7 A안, 2026-12-12).
5. **가림 규칙은 common의 데이터 파일 하나가 정본**이다. Python이 적용하고 UI는 생성 사본을 쓰며 동등성 시험으로 drift를 막는다. 저장 전에 가린다(DB에 원문을 남기지 않는다). 앱은 키를 더할 수 있으나 뺄 수 없다.
6. **보존**은 표마다 기본값을 두고(설계 문서 §11) 삭제는 common `purge_older_than`을 앱의 정비 job이 부른다.
7. **운영 표면 `{ops}`는 다섯 앱이 공유하는 새 계약이다.** 경로 접미사·envelope(S1 + `live_cursor`·`sources`)·problem+json(M3 + `result`·`action_id`)·스키마가 앱마다 같다. 정본은 common `kortravelcommon.ops.models`의 Pydantic 모델이며, 각 앱 OpenAPI export가 그 모델을 그대로 포함하고 앱의 `gen:types`(S10)가 생성한다. common UI 타입은 같은 모델의 JSON Schema 스냅샷에서 생성하고 drift 시험을 둔다. 공유 OpenAPI export CLI(#1, C12)는 여전히 보류다 — 앱별 export·비교 규칙은 그대로이고 공유하는 것은 모델뿐이다. 그 결과 PinVi(`{error:{}}`)·geo v2처럼 `{ops}` 밖에서 다른 오류 형식을 쓰는 앱은 두 형식을 함께 갖는다. 이는 `{ops}`가 관리자 전용 신규 표면이라 받아들인다.

## 대안 검토

- **ADR-020 판정 유지(앱별)**: 타임라인 병합기가 앱 수만큼 변환기를 갖고, 가림 보장이 앱마다 달라 공용 JSON 창이 안전을 약속할 수 없다. 운영 콘솔의 단일 정본 원칙과 맞지 않아 기각한다.
- **로깅 설정까지 공통화(structlog 구성 포함)**: K-23·K-24가 확인한 대로 저장소마다 이유 있는 차이가 있고, 콘솔에는 저장 레코드만 필요하다. 범위를 넘으므로 기각한다.
- **OpenTelemetry(trace·span) 도입**: 상관 키·호출 기록·타임라인을 표준으로 얻지만 collector·저장소(예: Tempo)라는 상주 서비스가 n150에 생기고, 다섯 앱의 계측을 전부 바꿔야 한다. 지금 필요한 것은 `request_id` 하나의 상관과 소량의 호출 기록이다. 기각한다. 필요해지면 새 ADR로 다시 정한다.
- **Loki 같은 로그 저장소**: PinVi에 비활성 흔적(`loki_enabled:false`)이 있다. 상주 서비스·질의 언어가 늘고 앱 DB의 `request_id` 결합을 잃는다. 기각한다.

## 결과

- T-307은 request-id 절반만 이 ADR로 구현 대상이 되고, 지표 절반은 ADR-020 #8대로 공유하지 않는다. T-022가 원장 재분류 때 반영한다.
- 각 앱은 채택 때 자기 로그·호출 기록 표를 공통 레코드로 옮긴다(Map `system_log`·`api_call_log`, PinVi `api_call_log`, Geo `run_failure_alerts`는 실패 서명 표로). 같은 사실을 두 표에 두지 않는다.
- Python 공통 패키지에 extra `ops`가 생긴다(FastAPI·httpx 의존은 그 extra 안). 기존 extra와 무관한 앱은 영향이 없다.
- [openapi](../standards/openapi.md) M4의 "로그에 바인딩"이 공통 구현으로 강제 가능해진다.
- 동작 멱등 키는 openapi S6(`Idempotency-Key`·`Idempotency-Replayed`·불일치 409)을 따른다. 소유자 요구의 "request_id"는 M3·S1의 `request_id`(HTTP 상관 키)와 이름이 겹쳐 응답에서 `action_id`라 부른다.

## 후속·적용 위치

- [공용 운영 콘솔 설계](../architecture/ops-console.md) §9·§10·§11·§12.
- 승인 뒤: ADR-020 상태 갱신, T-307 분할(T-022), 구현 task(P0) 개설, [backend-stack](../standards/backend-stack.md) 모듈 목록 갱신(T-027과 조율).
