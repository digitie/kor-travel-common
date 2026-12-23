# T-524 서버끼리 쓰는 접근 키의 확인 공용화와 끊김 없는 교체

- 상태: IN_PROGRESS
- 우선순위: P2
- Gate: 공용 시험, 독립 리뷰 두 건, 앱 채택 승인
- 선행: 없음
- 외부 선행: 앱 채택은 진행 중인 앱 배포 완료와 소유자 승인

## 목표

앱끼리 부를 때 헤더로 보내는 접근 키(서비스 토큰)를 확인하는 코드를 공용으로 만들고, 서비스를 멈추지 않고 키를 바꿀 수 있게 한다. Python 1.12.0에 넣는다. 앱이 할 일과 키를 바꾸는 순서는 [채택 안내](../runbooks/service-tokens.md)에 있다.

## 조사한 것

2026-12-23에 앱들의 `main`을 읽었다.

| 앱 | 다른 앱이 부르는 길의 확인 | 이 작업의 대상 |
|---|---|---|
| forest, Transport | 앱 고유 헤더의 키 하나와 접속 주소. 통과하지 못하면 모두 404 | 예 |
| Weather | 앱 고유 헤더의 키 하나. 401, 꺼져 있으면 404 | 예 |
| Map | 일반 키, 운영 키(읽기, 취소, 로그), 용도마다 SHA-256만 저장한 키. 401, 403, 503 | 예 |
| Concierge | 고정 키 목록과 DB에 해시로 저장한 공개 API 키 | 아니오 |
| Geo | DB에 해시로 저장한 공개 API 키 | 아니오 |
| PinVi | 부르는 쪽 | 아니오 |

Concierge와 Geo는 이미 키를 여러 개 함께 받는다. 새 키를 발급하고 부르는 쪽을 바꾼 뒤 옛 키를 끄면 되므로 이 모듈이 필요 없다.

## 고정 결정

- 앱마다 다른 헤더 이름, 환경 변수 이름, 응답 코드, 지금 쓰는 키 값은 그대로 둔다. 채택할 때 키를 바꾸거나 부르는 앱과 함께 배포하지 않는다.
- 키 값은 앱마다 따로 둔다.
- 지금 키와 다음 키 두 개까지 함께 받는다. 다음 키의 환경 변수는 지금 이름 뒤에 `_NEXT`를 붙인다.
- 키가 설정되지 않았거나 쓸 수 없는 값이면 막는다. 개발 환경에서 열어 두는 앱만 그 뜻을 코드에 적는다.
- 공용 코드는 원문을 보관하지 않고 SHA-256만 든다. 로그를 남기지 않는다.
- 부르는 쪽 도우미는 만들지 않는다. 이유는 [채택 안내](../runbooks/service-tokens.md#부르는-쪽)에 있다.

## 구현 범위

- `kortravelcommon.service_tokens`: 키 선언, 비교, 쓸 수 없는 값 검사, 사용 지표, 환경 변수 점검 명령. FastAPI 없이 쓴다.
- `kortravelcommon.web.service_tokens`: 헤더와 접속 주소 확인, FastAPI 의존성, OpenAPI 표기.
- 채택 안내와 [OpenAPI 규약](../standards/openapi.md)의 규칙.

## 범위 밖

- 관리 화면과 백엔드 사이의 비밀, 관리자 로그인
- 앱이 외부에 발급하는 공개 API 키(`public_api_keys`)와 MCP 토큰(`mcp_tokens`)
- 지표 수집용 Bearer 토큰(`web.metrics_auth`)
- 키를 DB에 저장하거나 화면에서 바꾸는 기능

## 예상 변경 파일

- `packages/py/kor-travel-common/src/kortravelcommon/service_tokens.py`, `web/service_tokens.py`와 시험
- `docs/runbooks/service-tokens.md`, `docs/standards/openapi.md`, `CHANGELOG.md`

## 수용 기준

공용:

- [ ] 지금 키와 다음 키를 함께 받고, 어느 쪽으로 들어왔는지 값 없이 센다.
- [ ] 너무 짧거나 예시인 값, 헤더에 실을 수 없는 값은 받지 않는다.
- [ ] 키가 없으면 막고, 헤더가 여러 개면 막는다.
- [ ] 앱마다 다른 응답 코드와 본문을 그대로 낼 수 있다.
- [ ] 권한이 다른 키를 같은 함수로 나눈다.
- [ ] 로그, 예외 문구와 traceback, `repr`, 응답, 지표, OpenAPI에 키가 나오지 않는다.
- [ ] 전체 시험이 최종 head에서 통과하고 독립 리뷰 두 건이 승인한다.

앱:

- [ ] 채택 전후로 같은 요청에 같은 상태 코드와 본문을 낸다.
- [ ] 자체 비교 코드가 남지 않는다.
- [ ] 시험 환경에서 키를 끊김 없이 한 번 바꿔 본다.

## 검증 명령

```bash
python3 -B -X utf8 tools/validate_plan.py
python3 -B -X utf8 tools/validate_document_links.py
git diff --check
```

## evidence

- 2026-12-23: 조사와 설계. 앱의 코드는 읽기만 했다.

## rollback

공용은 PR을 되돌리면 된다. 앱은 앱 PR을 되돌린다. 키와 환경 변수가 그대로라 옛 이미지가 그대로 돈다. 키를 바꾸는 중이면 부르는 쪽을 먼저 옛 키로 되돌린다.
