# OpenAPI 예외 대조와 앱별 기준 위반 수 (2026-12-25)

재검토 기한이 2026-12-31이던 예외를 앱의 main과 하나씩 대조하고, 세 검사가 앱마다 몇 건을 찾는지 다시 셌다. 이 문서는 조사 기록이며 규칙이 아니다. 예외의 정본은 [openapi-exceptions.yaml](../standards/openapi-exceptions.yaml), 버전 기준의 정본은 [versions.json](../../versions.json)이다. 할 일은 [T-506](../tasks/T-506-quarterly-drift-audit.md)과 [T-502](../tasks/T-502-gate-promotion-enforce-fail.md)에서 관리한다. 앱의 코드는 고치지 않았다.

## 1. 결론

- **OpenAPI 예외 47건 가운데 17건을 지우고 30건을 남겼다. 등록되지 않은 차이 14건을 더해 44건이 됐다.** 남긴 것은 표면을 좁히거나 이유를 지금 코드에 맞게 다시 적었다.
- **44건 가운데 23건은 고칠 수 있다.** 재검토 기한을 2027-03-31로 두고 앱별 할 일로 나눴다. 나머지 21건은 다른 앱, 설치된 모바일 앱이나 기존 화면이 읽는 계약이라 2027-06-25로 두었다.
- **버전 예외 3건은 모두 풀려서 지웠다.** 여덟 앱의 검사에서 예외를 쓰는 판정은 0건이었다.
- **의존성 실패 후보는 여덟 앱 모두 0건이다.** 화면 규칙은 forest만 0건이고 map 3건, ktdm 9건, weather 11건, pinvi 30건, transport 55건, geo 64건, concierge 65건을 고쳐야 한다. 승격은 앱 배포가 모두 끝난 뒤 forest부터 한다.

## 2. 대조한 커밋

| 앱 | main 커밋 |
|---|---|
| map | `6ae24061a78b` |
| geo | `fb5178e6effc` |
| weather | `a4d37f41ebcf` |
| concierge | `b2a4e29fd463` |
| forest | `2c268db1ebb5` |
| ktdm | `5a8a94e7e697` |
| pinvi | 예외는 `759d7a490cde`, 위반 수는 `1e448fd18234` |
| transport(airport) | 예외는 `515ad11216bf`, 위반 수는 `87627e930900` |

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
| concierge | M8 | 규약에 맞췄다 |
| airport | M4 | 공용 요청 ID 미들웨어를 쓴다 |
| airport | N4 | 검증 오류에 공용 정리 함수를 쓴다 |
| airport | S9 | 계층 3을 채택하지 않은 것은 예외로 등록하지 않는다 |
| weather | M9 | 환경에 따라 산출물에 들고 나는 경로가 코드에 없다 |

### 남긴 것과 더한 것

굵은 글씨가 이번에 새로 등록한 14건이다.

| 앱 | 건수 | 2027-03-31까지 고칠 것 | 2027-06-25에 다시 볼 것 |
|---|---:|---|---|
| map | 2 | **M1**, **M5** | |
| geo | 8 | M5, M8 | M3(v1, v2), M3.1, M6, N2, S1 |
| concierge | 8 | M6, **M5** | M3, M5.1, N2, S1, S2, S3 |
| ktdm | 6 | M7, M8, N2, **M5** | M3, M5.1 |
| pinvi | 6 | M6, M8, **M5**, **N1** | M3, M5.1 |
| forest | 4 | **M3**, **M5** | **M1**, **M6** |
| airport | 6 | M3, N1, N8, **M5** | M1, **M6** |
| weather | 4 | M8.1, **M1**, **M5** | M6 |

concierge와 pinvi의 N5는 지금 있는 표면의 이름 문제라 M6으로 바꿔 적었다. N5는 새 표면에 쓰는 규칙이다.

## 4. 버전 예외

| 저장소 | 축 | 예외를 둔 버전 | 지금 버전 |
|---|---|---|---|
| map | `@playwright/test` | 1.60 | 1.66.1 |
| map | `starlette` | 1.0 미만 | 1.11.2 |
| airport | `typescript` | 7.0 | 6.0.3 |

세 건을 `versions.json`에서 지웠다. 검사 날짜를 2027-01-02로 바꿔 돌려도 결과가 같다. 앱은 고정한 커밋의 기준을 쓰므로 이 변경을 기다릴 필요가 없다.

## 5. 앱별 위반 수

검사 도구의 오탐을 고친 뒤(§6) 다시 센 값이다.

| 앱 | 실제로 고칠 것 | 고친 오탐 | 유지할 예외 |
|---|---:|---:|---:|
| forest | 0 | 0 | 0 |
| weather | 11 | 1 | 0 |
| map | 3 | 4 | 0 |
| geo | 64 | 2 | 0 |
| ktdm | 9 | 12 | 0 |
| concierge | 65 | 44 | 0 |
| transport | 55 | 0 | 0 |
| pinvi | 30 | 0 | 0 |

### 의존성과 workflow

여덟 앱 모두 `check_versions`의 실패 후보가 0건이다. 권장 버전보다 낮지만 하한을 넘은 것(`NOT_RECOMMENDED`)은 실패 후보가 아니다. 고치기 전에 나오던 것은 모두 오탐이었다.

| 앱 | 오탐 | 까닭 |
|---|---:|---|
| map, geo | 2씩 | Dagster 이미지의 constraints 파일을 잠그지 않은 requirements로 봤다 |
| ktdm | 5 | constraints와 해시 잠금 파일 4건, `.nvmrc`로 정한 Node 버전 1건 |
| concierge | 42 | requirements의 범위 37건과 Python 버전 4건, `.nvmrc` 1건. 이미지와 CI는 `backend/application-constraints.txt`가 고정한 버전을 설치하고, 범위로 적은 패키지는 모두 그 파일에 있다 |
| weather | 1 | `.nvmrc`로 정한 Node 버전 |

### 화면 규칙

`ux_lint` 전체 실행의 건수다. 색 변수(`--이름: 값`)를 정하는 줄은 색을 직접 적는 자리라 뺐다. 규칙에 바로 적은 색(P4b)은 셌다.

| 앱 | 실제로 고칠 것 | 내용 | 고친 오탐 |
|---|---:|---|---|
| forest | 0 | | |
| weather | 11 | P4b 11(지도 표시와 그림자) | |
| map | 3 | P8 3(`window.confirm`) | P1 2: 설명 글과 열 이름의 낱말 `transition` |
| geo | 64 | P2 3, P4b 57, P5 3, P6 1 | |
| transport | 55 | P1 1, P2 2, P3 3, P4b 40, P5 6, P6 1, P7 2 | |
| pinvi | 30 | 웹 27(P1 6, P2 1, P3 4, P4b 2, P5 13, P6 1), 모바일 3(P5) | |
| ktdm | 9 | P2 3, P5 5, P6 1 | P8 7: 공용 확인 창에서 받은 `confirm` |
| concierge | 65 | P1 3, P2 57, P5 4, P6 1 | P3 2: radius 토큰에서 1px을 뺀 안쪽 모서리 |

geo, ktdm, concierge의 P6 세 건은 모두 토스트를 담는 목록의 `outline-none`이다.

### 색 대비

`kt_contrast`를 앱의 색 파일 전체에 바로 돌리지 못했다. 앱마다 색 이름과 CSS 조건 블록이 달라 도구가 받는 형식이 아니다. 대신 앱의 채택 검사가 대조하는 두 쌍(기본 글자와 바탕, 보조 글자와 바탕)을 map, forest, ktdm에서 계산했다. 모두 4.5:1을 넘고 가장 낮은 값은 5.99:1이다. 나머지 쌍과 앱은 NOT_RUN이다.

## 6. 검사 도구

이번에 고친 것이다. 진짜 위반을 계속 잡는 시험을 함께 두었다.

- `check_versions`가 공용 `gate`의 `skippable: |`를 읽는다. 전에는 workflow 검사가 여기서 멈췄다.
- `check_versions`가 constraints 파일과 해시 잠금 파일을 잠금으로 본다. requirements는 앱의 정책 파일이 그 폴더에 쓴다고 적은 constraints와만 대조하고, 거기에 없거나 버전이 맞지 않으면 `NO_LOCK`으로 남긴다.
- `check_versions`가 저장소 루트의 `.nvmrc`에 적힌 정확한 버전을 읽는다.
- `ux_lint`가 훅의 결과나 함수 매개변수로 받은 `confirm`을 브라우저의 것으로 세지 않는다. `window`에서 꺼낸 것은 계속 센다.
- `ux_lint`가 `id`와 설명 속성에 쓴 낱말 `transition`, radius 토큰에서 px를 뺀 값을 세지 않는다.

남은 것이다.

1. `ux_lint`는 색 변수를 정하는 줄도 P4b로 세어 전체 건수가 0이 될 수 없다. 파일째 빼면 같은 파일의 진짜 위반도 빠지므로 변수를 정하는 줄만 빼는 편이 낫다.
2. OpenAPI 규칙은 매니페스트의 `openapi.exceptions`에 레지스트리 주소를 적으라고 하지만 채택 검사는 빈 목록만 받는다. 둘을 맞춘다.
