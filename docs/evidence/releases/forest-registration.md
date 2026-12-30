# T-515 Forest 등록과 기존 일곱 앱의 회귀 검증

2026-12-30 KST · [T-515 완료 기준](../../tasks/T-515-forest-consumer.md) · [기존 설치본 조사](common-117-consumers.md)

**Forest 등록을 수용한다.** Forest의 자체 이름 전환과 해당 CI를 확인했다. 나머지 일곱 앱에서 Forest 등록만 달리했을 때 버전 보고서의 판정이 같았고, 로그인과 관리 메뉴 상태를 비교한 1,176쌍에서 화면·선택 DOM·접근성 트리 차이가 없었다. 아래에서 당시 실제 채택 이력과 12월 30일 고정 입력으로 재구성한 비교를 구분한다.

## 등록과 이름 전환

- 12월 22일 [Common #295](https://github.com/digitie/kor-travel-common/pull/295)가 `kor-travel-forest`와 별칭 `forest`를 report 모드로 추가했다. [1.8.0 후보](https://github.com/digitie/kor-travel-common/pull/306)를 사용한 [Forest #30](https://github.com/digitie/kor-travel-forest/pull/30)에서 Transport의 이름을 빌리던 CI·잠금 파일과 메뉴를 전환했다. [Common 검사](https://github.com/digitie/kor-travel-forest/actions/runs/51058829326), [CI](https://github.com/digitie/kor-travel-forest/actions/runs/51058829151), [격리 E2E](https://github.com/digitie/kor-travel-forest/actions/runs/51058828015)가 성공했다.
- [Common #307](https://github.com/digitie/kor-travel-common/pull/307)에서 Forest 관리 메뉴 색을 숲 초록으로 바꿨다. [1.8.1 제작 기록](ops-console-ui-1.8.1-catalog.md)과 [발행 기록](https://github.com/digitie/kor-travel-common/pull/313)에 따라 1.8.0은 미발행 후보로 구분한다. 정식 1.8.1을 채택한 [Forest #35](https://github.com/digitie/kor-travel-forest/pull/35)의 [Common 검사](https://github.com/digitie/kor-travel-forest/actions/runs/51134001386), [CI](https://github.com/digitie/kor-travel-forest/actions/runs/51134001440), [격리 E2E](https://github.com/digitie/kor-travel-forest/actions/runs/51134000701)도 성공했다.
- 12월 30일 09:37 KST에 [Forest #62](https://github.com/digitie/kor-travel-forest/pull/62) 병합본 `160c2dba24c4`의 [CI](https://github.com/digitie/kor-travel-forest/blob/160c2dba24c443943d3f9aeb2ff874d064b5ba33/.github/workflows/ci.yml#L129)와 [Common 검사](https://github.com/digitie/kor-travel-forest/blob/160c2dba24c443943d3f9aeb2ff874d064b5ba33/.github/workflows/common-adoption.yml#L38)의 `--repo`, [잠금 파일](https://github.com/digitie/kor-travel-forest/blob/160c2dba24c443943d3f9aeb2ff874d064b5ba33/kor-travel-common.lock.json#L3)의 `repo`가 `kor-travel-forest`임을 확인했다. [관리 메뉴](https://github.com/digitie/kor-travel-forest/blob/160c2dba24c443943d3f9aeb2ff874d064b5ba33/packages/kor-travel-forest-admin/frontend/components/admin-nav.ts#L15)의 `ADMIN_RAIL_SERVICE`는 `forest`다. [CI](https://github.com/digitie/kor-travel-forest/actions/runs/51913193431)·[Common adoption](https://github.com/digitie/kor-travel-forest/actions/runs/51913193439)·[관리자 격리 E2E](https://github.com/digitie/kor-travel-forest/actions/runs/51913193289)는 모두 성공했다.

## 당시 채택 전후

12월 22~24일에 각 앱의 관리자 화면이 1.7.4에서 Forest 토큰을 포함한 버전으로 처음 옮겨간 main과 직전 main을 추적했다. 다른 기능도 함께 바뀌어 시험 수와 입력 조건이 다르다. 이 기록으로 실제 채택과 검사 실행을 확인하고, 등록만의 효과는 다음 절에서 비교했다.

| 앱 | 직전 → 첫 채택 커밋 | UI | 대표 시험 통과 건수와 실행 링크 |
|---|---|---|---|
| Map | [9a02d928](https://github.com/digitie/kor-travel-map/commit/9a02d928302e8658ed8f7f7bb88b2eff3be8dc7e) → [004130b3](https://github.com/digitie/kor-travel-map/commit/004130b3a46538dc21464ba6a9be32707d89c3a6) | 1.9.0 | 관리자 모의 E2E [323](https://github.com/digitie/kor-travel-map/actions/runs/51189606068/job/158105118726) → [327](https://github.com/digitie/kor-travel-map/actions/runs/51229771678/job/158240095155) |
| Geo | [81fc4314](https://github.com/digitie/kor-travel-geo/commit/81fc43140f67db85c1f0f85d4fbbd14c080f8cfe) → [f21d41ef](https://github.com/digitie/kor-travel-geo/commit/f21d41ef20165a735a63a5701c29b77afb509e53) | 1.9.0 | 단위 / E2E [489 / 58](https://github.com/digitie/kor-travel-geo/actions/runs/51187804000/job/158098783694) → [495 / 62](https://github.com/digitie/kor-travel-geo/actions/runs/51240407478/job/158275200488) |
| Weather | [66d34104](https://github.com/digitie/kor-travel-weather/commit/66d3410481e1acd32c83fc3c33a28519ecbec68f) → [b9457a8a](https://github.com/digitie/kor-travel-weather/commit/b9457a8ad1f46305f7bb164f2cf870ab323ef779) | 1.9.0 | 단위 / 브라우저 두 묶음 [627 / 95+5](https://github.com/digitie/kor-travel-weather/actions/runs/51187632150/job/158098190539) → [627 / 95+5](https://github.com/digitie/kor-travel-weather/actions/runs/51250256388/job/158308024290) |
| Transport | [da17d77f](https://github.com/digitie/kor-travel-transport/commit/da17d77fb857def4430e476983ec271418eb0658) → [4640a41c](https://github.com/digitie/kor-travel-transport/commit/4640a41ccd9adf6c5b57dd87887e4c1a279bb3db) | 1.10.0 | 관리자 단위 [1,035](https://github.com/digitie/kor-travel-transport/actions/runs/51243757835/job/158288719869) → [1,053](https://github.com/digitie/kor-travel-transport/actions/runs/51445837423/job/158975658749) |
| Concierge | [ca0d6e56](https://github.com/digitie/kor-travel-concierge/commit/ca0d6e56d06e16ac1ad3cbafb692b423f158b492) → [896ccb1a](https://github.com/digitie/kor-travel-concierge/commit/896ccb1aaadded3c97161f004e592b38c7520dd1) | 1.10.0 | 단위 / E2E [588 / 50](https://github.com/digitie/kor-travel-concierge/actions/runs/51190601945/job/158108383861) → [583 / 50](https://github.com/digitie/kor-travel-concierge/actions/runs/51445834457/job/158974685907) |
| Manager | [8ef65936](https://github.com/digitie/kor-travel-docker-manager/commit/8ef65936958d4d99dfe674637479d6a4f74902a8) → [850ec777](https://github.com/digitie/kor-travel-docker-manager/commit/850ec777980e358ece6aededc22c52ce263159c6) | 1.10.0 | 단위 / E2E [118 / 28](https://github.com/digitie/kor-travel-docker-manager/actions/runs/51288084372/job/158432041247) → [118 / 28](https://github.com/digitie/kor-travel-docker-manager/actions/runs/51446161048/job/158975733854) |
| PinVi | [aefa4bac](https://github.com/digitie/pinvi/commit/aefa4bac42479837379573cbea4f99f98bd47b9b) → [49527c84](https://github.com/digitie/pinvi/commit/49527c846307bfd01c40f067e4c243d8b2694cd7) | 1.8.0 | 웹 mocked [273+1](https://github.com/digitie/pinvi/actions/runs/51028003796/job/157578322983) → [299+1](https://github.com/digitie/pinvi/actions/runs/51131531455/job/157903237374) |

Pinvi 웹은 직전 #953에서 실행되지 않아 [#952 실행](https://github.com/digitie/pinvi/actions/runs/51028003796)을 사용했다. 웹 모의 시험의 생략은 73건에서 81건으로 바뀌었다. 별도 1.8.1 채택 [#966](https://github.com/digitie/pinvi/pull/966)의 [웹](https://github.com/digitie/pinvi/actions/runs/51233001124)은 성공했고 [모바일](https://github.com/digitie/pinvi/actions/runs/51233001202)은 실패했다. [Transport 격리 E2E](https://github.com/digitie/kor-travel-transport/actions/runs/51445836653)에는 생략 사례가 있고 live E2E는 전후 모두 생략됐다. 당시 Manager 화면 파일 일부는 해시가 달랐다. 입력과 시각이 고정됐는지 알 수 없어 원인은 미확인이다.

## 12월 30일 비교 설계

각 앱의 아래 커밋과 권한·선택 메뉴·본문을 고정했다. 배포 패키지는 Pinvi 웹의 `apps/web/vendor`에서 읽었다. A/B/C의 등록부와 화면을 각각 바꿔 비교했다.

| 조건 | UI·tokens 출처 | Forest 메뉴 선택자 | 등록부의 Forest 항목 |
|---|---|---|---|
| A | [1.7.4](https://github.com/digitie/pinvi/tree/aefa4bac42479837379573cbea4f99f98bd47b9b/apps/web/vendor) | 없음 | 없음 |
| B | [1.8.0 후보](https://github.com/digitie/pinvi/tree/49527c846307bfd01c40f067e4c243d8b2694cd7/apps/web/vendor) | `#64155f` | report |
| C | [1.8.1](https://github.com/digitie/pinvi/tree/179cf56811daf9fb30ce42e4b4d9ac9fb680b14c/apps/web/vendor) | `#2d5a08` | warn |

C의 warn은 비교에 사용한 [등록부](https://github.com/digitie/kor-travel-common/blob/b07bbb51de3e868fe3d02e9179490c455d3398f8/versions.json)의 값이다. 1.8.1 발행 시점의 모드를 뜻하지 않는다.

1. **버전 검사** — [검사기](https://github.com/digitie/kor-travel-common/blob/b07bbb51de3e868fe3d02e9179490c455d3398f8/tools/check_versions.py)와 [스키마](https://github.com/digitie/kor-travel-common/blob/b07bbb51de3e868fe3d02e9179490c455d3398f8/tools/manifest_schema.py)를 고정했다. 앱별 매니페스트·의존성 선언·잠금·constraints·루트 workflow를 고정하고 Forest 항목만 바꿨다. `--repo`에는 앱의 정식 이름, `--today`에는 `2026-12-30`을 지정했다. 세 JSON에서 입력 파일 위치인 `registry.path`만 제외하고 전체 필드를 비교했다.
2. **고정 설치본** — 같은 UI·tokens 1.17.0 앱 번들에서 Forest 레일 선택자를 제거하거나 위 색의 블록을 적용했다. 해당 블록 밖의 CSS 바이트와 앱별 JS가 같다.
3. **과거 모듈** — 앱별 로그인 컴포넌트와 메뉴 생성기는 그대로 두고 당시 배포본의 login-form·admin-shell·app-menu와 관련 JS 네 모듈, 같은 버전의 tokens.css를 사용했다. 일곱 모듈과 앱별 최종 JS의 해시가 세 조건에서 같았다. 최신 앱이 참조하는 일부 export는 당시 없어서 과거 패키지 전체를 설치한 결과로 해석하지 않는다.

### 앱별 입력과 결과

버전 열은 세 조건 모두에서 같은 **정상 / 권장 외 / 잠금 없음 / engines 없음** 건수다. 화면 열은 아래 14상태 × 2엔진 × 2방식 × 3쌍 중 하나라도 다른 쌍의 수다.

| 앱과 고정 소스 | 메뉴 수 | 레일 배경 | 버전 보고 | 화면·DOM·ARIA 차이 |
|---|---:|---|---|---:|
| Map [9eb41158a569](https://github.com/digitie/kor-travel-map/commit/9eb41158a569b8c3a7ce393f4baba376cf00c802) | 31 | `#104424` | 107 / 11 / 0 / 0 | 0 / 168 |
| Geo [67ce6aaa81a8](https://github.com/digitie/kor-travel-geo/commit/67ce6aaa81a8bc569babed2933d4a8c785ecf759) | 26 | `#102f65` | 67 / 16 / 0 / 0 | 0 / 168 |
| Weather [ec39671a49c0](https://github.com/digitie/kor-travel-weather/commit/ec39671a49c08d1f40c71cf13e1ef7d974f2653b) | 18 | `#003236` | 68 / 17 / 0 / 1 | 0 / 168 |
| Transport [e366a4b736af](https://github.com/digitie/kor-travel-transport/commit/e366a4b736af2773410500407e137e283806fee9) | 32 | `#542e05` | 114 / 15 / 0 / 0 | 0 / 168 |
| Concierge [b2689b4bf962](https://github.com/digitie/kor-travel-concierge/commit/b2689b4bf9625784d10ea05ed63c961fa927dd05) | 17 | `#3c125f` | 66 / 20 / 37 / 5 | 0 / 168 |
| Docker Manager [eba57c66b32c](https://github.com/digitie/kor-travel-docker-manager/commit/eba57c66b32ccad5e4e228f43bd21ca0aae4a632) | 9 | `#111824` | 68 / 18 / 0 / 1 | 0 / 168 |
| Pinvi 관리자 [e4fed877ca85](https://github.com/digitie/pinvi/commit/e4fed877ca85bcaba84547988fbbb674a0b66b3c) | 34 | `#59132f` | 150 / 30 / 0 / 0 | 0 / 168 |

일곱 앱의 버전 검사는 report 모드에서 모두 0으로 종료했다. Forest 자체는 A에서 미등록으로 거부됐고 B와 C에서 인식됐다(2/0/0). 별도의 [정적 레일 검사](https://github.com/digitie/kor-travel-common/blob/b07bbb51de3e868fe3d02e9179490c455d3398f8/tools/check_admin_rail.mjs#L23-L31)는 식별자·속성 참조를 문자열 리터럴로 읽지 못해 일곱 앱에서 세 조건 모두 같은 진단으로 실패했다(1/1/1). 이 실패와 기존 경고는 성공 건수에 포함하지 않았다. 강제 수준은 [T-502](../../tasks/T-502-gate-promotion-enforce-fail.md)에서 다룬다.

### 화면과 대조군

Playwright 1.66.1, Chromium 161.0.8219.4, Firefox 162.0.1, 1440×900 및 390×844, DPR 1, 밝은 테마, ko-KR, Asia/Seoul을 사용했다. 시각을 2026-12-22 10:47:27 UTC로 고정하고 애니메이션·전환·커서를 숨겼다. 로컬 문서와 모의 응답을 사용했으며 실제 인증과 목적지 이동은 차단했다.

- 로그인 5상태는 기본, 비밀번호 키보드 초점, 제출 버튼 호버, 모바일 기본과 오류다.
- 메뉴 9상태는 펼침, 링크 호버·누름, 접힘, Tab 이동, 재펼침, 모바일 닫힘, 서랍 열림, Escape 복귀다. 메뉴 순서·서비스명·현재 항목과 초점 복귀도 확인했다.
- 두 화면 폭은 14상태에 포함된다. 같은 엔진과 방식 안에서 7앱 × 14상태 × 2엔진 × 2방식 = 392개 입력을 A/B/C로 렌더링했다. 이미지 1,176장으로 A↔B, A↔C, B↔C 총 1,176쌍을 비교했다. PNG 해시가 다르면 RGBA 채널 하나만 달라도 차이로 셌다.

| 방식·엔진 | 7앱에서 다른 화면 수 A↔B / A↔C / B↔C (각 98장) | Forest에서 다른 화면 수 (각 14장) |
|---|---:|---:|
| 고정 설치본 Chromium | 0 / 0 / 0 | 12 / 12 / 12 |
| 고정 설치본 Firefox | 0 / 0 / 0 | 12 / 12 / 12 |
| 과거 모듈 Chromium | 0 / 0 / 0 | 7 / 7 / 7 |
| 과거 모듈 Firefox | 0 / 0 / 0 | 7 / 7 / 7 |

Forest 대조군 168쌍 중 114쌍에서 PNG가 달랐다. 고정 설치본에서는 모바일 메뉴가 닫힌 두 상태를 빼고 차이가 나타났다. 과거 로그인 폼에는 서비스 전용 레일이 없어 메뉴가 보이는 일곱 상태에서만 차이가 났다.

## 예외와 판정 범위

- **과거 모듈 Firefox Transport**에서 링크를 누른 직후 접기 클릭이 첫 시도 B와 재시도 A에서 시간 초과됐다. 주 비교에는 A/B/C 모두 Enter를 사용했다. 별도 포인터 확인에서는 클릭 전 400ms를 두자 각각 접기와 펼치기 클릭이 한 번씩 기록됐고 14상태가 일치했다. 빠른 연속 클릭 안정성은 미확인이다.
- **별도 Chromium 제출 시험**에서 빈 아이디, 실패와 재시도를 확인했다. Manager는 모의 어댑터의 일반 실패만 확인했다. 다른 여섯 앱은 401과 429를 순차 반환했다. Map 재시도 A↔B·A↔C와 Transport A↔C·B↔C에서 입력란 모서리 6픽셀씩 최대 한 단계의 채널 차이가 있었다. 같은 조건 반복에서도 출력이 달라져 등록 영향으로 특정할 수 없었다. 이 시험은 주 비교에 합산하지 않았다.
- 09:29~09:32 KST에 원본 PNG와 선택 DOM·ARIA의 해시, 버전 보고서와 상태별 집계를 다시 대조했다. 당시 모든 업무 화면·CI의 동일성이나 실제 인증·배포 결과까지 판정하지 않는다. 이 범위에서 기존 일곱 앱에 Forest 등록으로 인한 회귀가 관찰되지 않았다.

비교 자료의 SHA-256은 입력 목록 `2ab6600642b31c8ecd690b0bf9a4daae7aaf09bb8f35d627015df519eeb736df`, Forest 대조군을 포함한 상태별 1,344행 CSV `484da7230736dd0faae02130f80f79b7792603867cdd556d14f7baf50eebae0d`다.
