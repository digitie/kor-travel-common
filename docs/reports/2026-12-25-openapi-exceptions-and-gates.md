# OpenAPI 예외 대조와 앱별 기준 위반 수 (2026-12-25)

재검토 기한이 2026-12-31이던 예외를 앱의 main과 하나씩 대조하고, 세 검사가 앱마다 몇 건을 찾는지 다시 셌다. 이 문서는 조사 기록이며 규칙이 아니다. 예외의 정본은 [openapi-exceptions.yaml](../standards/openapi-exceptions.yaml), 버전 기준의 정본은 [versions.json](../../versions.json)이다. 할 일은 [T-506](../tasks/T-506-quarterly-drift-audit.md)과 [T-502](../tasks/T-502-gate-promotion-enforce-fail.md)에서 관리한다. 앱의 코드는 고치지 않았다.

## 1. 결론

- **OpenAPI 예외 47건 가운데 17건을 지우고 30건을 남겼다.** 남긴 것은 표면을 좁히거나 이유를 지금 코드에 맞게 다시 적었다.
- **남긴 30건 가운데 12건은 고칠 수 있다.** 재검토 기한을 2027-03-31로 두고 앱별 할 일로 나눴다. 나머지 18건은 다른 앱, 설치된 모바일 앱이나 기존 화면이 읽는 계약이라 2027-06-25로 두었다.
- **버전 예외 3건은 모두 풀려서 지웠다.** 여덟 앱의 검사에서 예외를 쓰는 판정은 0건이었다.
- **어느 앱도 아직 승격 조건을 채우지 않았다.** 의존성만 보면 forest와 weather는 0건이다. 네 앱은 공용 검사 도구가 workflow를 끝까지 읽지 못해 도구를 먼저 고쳐야 한다.

## 2. 대조한 커밋

| 앱 | main 커밋 |
|---|---|
| map | `6ae24061a78b` |
| geo | `fb5178e6effc` |
| weather | `a4d37f41ebcf` |
| concierge | `b2a4e29fd463` |
| forest | `2c268db1ebb5` |
| ktdm | `5a8a94e7e697` |
| pinvi | `759d7a490cde` |
| transport(airport) | `515ad11216bf` |

커밋한 OpenAPI 산출물과 라우터 코드, CI 설정을 읽었다. 실행 중인 서버의 응답은 확인하지 않았다(NOT_RUN: 읽기 조사). weather의 산출물이 실행 환경에 따라 달라지는지는 두 환경으로 뽑아 견주지 않고 코드로만 확인했다(NOT_RUN: 시험 대기열이 길다).

## 3. OpenAPI 예외

### 지운 것

| 앱 | 규칙 | 까닭 |
|---|---|---|
| map | M3.2 | 규칙이 앱 소유의 안정된 `type` 주소를 허용한다. 오류 코드 목록은 앱 문서에 있다 |
| map | BE-3 | Starlette 1.x로 올렸다 |
| geo | N5 | M6 항목과 같은 내용이다 |
| geo, pinvi | S7.1 | 오류 코드 이름은 이제 앱이 정한다 |
| pinvi, concierge, ktdm | M1 | 산출물을 커밋하고 CI가 `--check`로 대조한다 |
| pinvi | S2, S5, S10.1 | 계층 3을 채택하지 않은 것은 예외로 등록하지 않는다([§6.2](../standards/openapi.md)) |
| concierge | M4 | 공용 요청 ID 미들웨어를 쓴다 |
| concierge | M8 | 인증 방식을 선언했다 |
| airport | M4 | 공용 요청 ID 미들웨어를 쓴다 |
| airport | N4 | 검증 오류에 공용 정리 함수를 쓴다 |
| airport | S9 | 계층 3을 채택하지 않은 것은 예외로 등록하지 않는다 |
| weather | M9 | 환경에 따라 산출물에 들고 나는 경로가 코드에 없다 |

### 남긴 것

| 앱 | 건수 | 2027-03-31까지 고칠 것 | 2027-06-25에 다시 볼 것 |
|---|---:|---|---|
| geo | 8 | M5, M8 | M3(v1, v2), M3.1, M6, N2, S1 |
| concierge | 7 | M6 | M3, M5.1, N2, S1, S2, S3 |
| ktdm | 5 | M7, M8, N2 | M3, M5.1 |
| pinvi | 4 | M6, M8 | M3, M5.1 |
| airport | 4 | M3, N1, N8 | M1 |
| weather | 2 | M8.1 | M6 |

concierge와 pinvi의 N5는 지금 있는 표면의 이름 문제라 M6으로 바꿔 적었다. N5는 새 표면에 쓰는 규칙이다.

## 4. 버전 예외

| 저장소 | 축 | 예외를 둔 버전 | 지금 버전 |
|---|---|---|---|
| map | `@playwright/test` | 1.60 | 1.66.1 |
| map | `starlette` | 1.0 미만 | 1.11.2 |
| airport | `typescript` | 7.0 | 6.0.3 |

세 건을 `versions.json`에서 지웠다. 검사 날짜를 2027-01-02로 바꿔 돌려도 결과가 같다. 앱은 고정한 커밋의 기준을 쓰므로 이 변경을 기다릴 필요가 없다.

## 5. 앱별 위반 수

### 의존성과 workflow

`check_versions`의 실패 후보다. 권장 버전보다 낮지만 하한을 넘은 것(`NOT_RECOMMENDED`)은 실패 후보가 아니다.

| 앱 | npm·Python 실패 후보 | 내용 | workflow |
|---|---:|---|---|
| forest | 0 | | 0 |
| weather | 0 | | 도구가 읽지 못함 |
| map | 2 | `NO_LOCK` 1, `NO_ENGINES` 1 | 도구가 읽지 못함 |
| geo | 2 | `NO_LOCK` 1, `NO_ENGINES` 1 | 0 |
| ktdm | 4 | `NO_LOCK` 2, `NO_ENGINES` 2 | 1(`NO_ENGINES`) |
| concierge | 41 | `NO_LOCK` 37, `NO_ENGINES` 4 | 도구가 읽지 못함 |
| pinvi, transport | NOT_RUN | UI 1.13.1 채택 PR을 병합한 뒤의 main으로 센다 | NOT_RUN |

concierge의 41건은 requirements 파일이 정확한 버전 대신 범위를 적기 때문이다.

### 화면 규칙

`ux_lint` 전체 실행의 건수다. 색 정의 파일은 색을 직접 적는 자리라 따로 셌다. 고칠 것은 "그 밖"이다.

| 앱 | 전체 | 색 정의 파일 | 그 밖 | 그 밖의 내용 |
|---|---:|---:|---:|---|
| forest | 53 | 53 | 0 | |
| weather | 131 | 131 | 0 | |
| map | 69 | 64 | 5 | P1 2, P8 3 |
| geo | 93 | 86 | 7 | P2 3, P5 3, P6 1 |
| ktdm | 42 | 26 | 16 | P2 3, P5 5, P6 1, P8 7(잘못 센 것) |
| concierge | 201 | 134 | 67 | P1 3, P2 57, P3 2, P5 4, P6 1 |
| pinvi, transport | NOT_RUN | NOT_RUN | NOT_RUN | 병합한 뒤의 main으로 센다 |

ktdm의 P8 7건은 공용 확인 창(`usePanelConfirm`)을 브라우저의 `window.confirm`으로 잘못 센 것이다.

### 색 대비

`kt_contrast`를 앱의 색 파일 전체에 바로 돌리지 못했다. 앱마다 색 이름과 CSS 조건 블록이 달라 도구가 받는 형식이 아니다. 대신 앱의 채택 검사가 대조하는 두 쌍(기본 글자와 바탕, 보조 글자와 바탕)을 map, forest, ktdm에서 계산했다. 모두 4.5:1을 넘고 가장 낮은 값은 5.99:1이다. 나머지 쌍과 앱은 NOT_RUN이다.

## 6. 공용에서 먼저 고칠 것

1. `check_versions`가 workflow의 여러 줄 문자열(`with: skippable: |`)을 읽지 못한다. 공용 `gate`를 쓰는 앱은 workflow 검사가 모두 멈춘다.
2. `ux_lint`가 `usePanelConfirm`이 준 `confirm()`을 `window.confirm`으로 센다.
3. 색 정의 파일을 `ux_lint`가 알지 못해 전체 건수가 0이 될 수 없다. 채택 검사의 `--token-file`과 같은 길이 필요하다.
4. OpenAPI 규칙은 매니페스트의 `openapi.exceptions`에 레지스트리 주소를 적으라고 하지만 채택 검사는 빈 목록만 받는다. 둘을 맞춘다.
