# T-515 kor-travel-forest를 공통 소비자로 등록 — 완료 (2026-12-30, PR #377)

- 상태: DONE
- 우선순위: P2
- Gate: 등록부 검사, forest CI, 다른 7개 소비자 회귀 없음
- 선행: 없음
- 외부 선행: UI·tokens·toast 발행, forest 저장소의 이름 전환 PR

## 배경

[kor-travel-forest](https://github.com/digitie/kor-travel-forest)는 숲·산 데이터를 맡을 새 앱이다. transport(`bc721730`)를 복사해 시작했으므로 Common 1.10.0·UI 1.7.3을 이미 쓰지만, 등록 전이라 forest는 임시로 transport의 이름을 빌려 검사를 통과하고 있다.

forest의 가져오기(#1)와 정리(#3) PR은 2026-12-22에 병합됐다. 등록할 웹 앱은 관리 화면(`packages/kor-travel-forest-admin/frontend`)과 MCP 화면(`packages/kor-travel-forest-mcp-ui`) 두 개이고, `frontend/`는 없어졌다.

## 등록 전 빌려 쓰던 이름

| forest 위치 | 등록 전 값 | 바꿀 값 |
|---|---|---|
| `.github/workflows/ci.yml`, `common-adoption.yml`의 `--repo` | `kor-travel-transport` | `kor-travel-forest` |
| `kor-travel-common.lock.json`의 `repo` | `kor-travel-transport` | `kor-travel-forest` |
| 관리 화면의 `railService` | `transport` | `forest` |

## 등록 결과(2026-12-22)

forest `3f7cd9d8`을 기준으로 했다.

- [x] `versions.json`에 `kor-travel-forest`를 `enforce: report`, 별칭 `forest`로 등록했다.
- [x] 관리 메뉴 색은 소유자가 정한 숲 초록(`#2d5a08`)이다(2026-12-22, UI·tokens 1.8.1). 가장 가까운 Map(`#104424`)과의 배경 ΔEOK는 0.090, 그다음 Transport와는 0.143이고 글자·아이콘·테두리 대비가 [T-511](T-511-admin-rail-tone-identity-contrast.md) 기준을 통과한다. 배경이 다른 앱보다 밝아 hover(`#254c05`)와 누름(`#204404`)은 어두워지는 쪽으로 정했다. 밝히면 공통 테두리·비활성·위험 색이 기준에 못 미친다. 1.8.0에는 처음 제안한 자주색이 들어 있다.
- [x] `templates/fragments`, `templates/task-ledger`, `templates/vendored`에 forest용 파일을 만들지 않았다. forest는 transport 것을 이미 복사해 쓰며 규칙이 같고 주석의 앱 이름만 다르다. `vendored`는 forest 저장소의 `kor-travel-common.vendored.json`이 직접 갖는다.
- [x] `tools/frontend_guard_lag_report.py`의 저장소 목록에 추가했다.
- [x] 숲·산 제공자 라이브러리는 `providers`에 등록하지 않았다. `python-*-api` 이름은 목록에 없어도 보고되고, forest는 아직 이 라이브러리를 쓰지 않는다. 고정 커밋을 맞출 소비자가 둘 이상이 되면 등록한다.
- [x] 현재 소비자 수를 적은 문서를 8개로 고쳤다. 조사와 증거, T-513의 7개 앱 적용 결과는 당시 기록이므로 그대로 둔다.
- [x] [통합 지도](../integration-map.md)와 [소비자](../architecture/consumers.md)에 역할과 채택 버전을 적었다. Map·Pinvi와의 연결은 예정으로 표시했다.
- [x] 산림 데이터의 공통 형식은 지금 만들지 않는다. forest에 숲·산 응답이 아직 없어 필드를 추측하게 된다. forest가 첫 숲·산 export를 정하면 [feature-contract](../architecture/feature-contract.md)의 `kind` 판별 형식에 추가한다. 모르는 `kind`는 소비자가 무시하므로 나중에 더해도 호환된다.
- [x] UI·tokens·toast를 발행한다.
- [x] forest가 새 버전을 고정하면서 위 표의 이름을 바꾼다(forest 저장소 PR).

forest를 임시로 복제해 `--repo kor-travel-forest`와 매니페스트 `repo`만 바꾸고 이 브랜치의 `tools/consumer_adoption.py`를 돌리면 통과한다. `check_versions.py`는 보고 모드로 통과하지만 `backend`의 `mcp` 2.3.0을 `BLOCKED`로 알린다. transport에서 이어받은 상태다. forest #2가 MCP 화면을 지우는 중이므로, 병합된 뒤 `mcp` 의존성이 남는지 보고 `enforce`를 올릴지 정한다.

## 순서

UI 형식과 토큰이 바뀌므로 패키지 릴리스가 먼저다. 릴리스한 뒤 forest가 새 버전을 고정하면서 빌려 쓴 이름을 한 번에 바꾼다. forest가 먼저 이름을 바꾸면 검사가 실패한다.

## 완료 기준

- forest에 transport를 빌린 이름이 남지 않는다. common이 소유한 모듈의 고유 이름은 제외한다.
- forest CI의 Common 검사가 모두 `kor-travel-forest`로 통과한다.
- 다른 소비자의 검사 결과와 화면이 바뀌지 않는다.

## 2026-12-30 후속 근거

Forest `160c2db`의 검사와 매니페스트에 `kor-travel-forest`가 들어 있고 메뉴도 `forest`를 쓴다. [소비 앱 검증](../evidence/releases/common-117-consumers.md)에서 색과 실제 프로필을 확인했다. 새 카탈로그로 검사한 결과와 모드 승격은 따로 확인한다.

## 등록 확인 (2026-12-30)

[Forest #62](https://github.com/digitie/kor-travel-forest/pull/62)의 관리자 시험, Common 검사와 사본 검사가 통과했다. 병합본 160c2db에서 ci.yml과 common-adoption.yml의 --repo, 잠금 파일의 repo는 kor-travel-forest이며 admin-nav.ts의 ADMIN_RAIL_SERVICE는 forest다. [UI 1.15.1](https://github.com/digitie/kor-travel-common/releases/tag/ui-v1.15.1)까지 이미 채택했다. 나머지 앱과 함께 [실제 설치본](../evidence/releases/common-117-consumers.md)을 검사했다. 게이트 강제 여부는 [T-502](T-502-gate-promotion-enforce-fail.md)에서 다룬다.

위 자료로 등록과 이름 변경을 확인했다. 기존 앱의 당시 CI와 당시 소프트웨어로 다시 구성한 [회귀 검증 기록](../evidence/releases/forest-registration.md)을 대조했다.


## 종료 (2026-12-30)

Forest의 등록과 이름 변경은 위의 Forest #62에서 확인했다. 이어서 기존 7개 서비스의 로그인과 메뉴에서 등록 전후에 차이가 생겼는지 두 방법으로 재현했다. 운영 데이터를 사용하지 않았다.

| 조건 | Pinvi 저장소에서 가져온 패키지 | Forest 선택자 |
|---|---|---|
| A | [1.7.4](https://github.com/digitie/pinvi/commit/aefa4bac42479837379573cbea4f99f98bd47b9b) | 없음 |
| B | [1.8.0 후보](https://github.com/digitie/pinvi/commit/49527c846307bfd01c40f067e4c243d8b2694cd7) | #64155f |
| C | [1.8.1](https://github.com/digitie/pinvi/commit/179cf56811daf9fb30ce42e4b4d9ac9fb680b14c) | #2d5a08 |

1. Map·Pinvi·Weather·Geo·Transport·Concierge·Manager의 입력 소스를 고정했다. 설치본 1.17.0에서 Forest 선택자만 바꾸는 비교와 각 시점의 로그인, 메뉴, 관리 셸 모듈을 넣는 비교를 따로 했다.
2. Chromium과 Firefox에서 1440×900, 390×844, 한국어 밝은 테마를 사용했다. 로그인 초점과 오류, 메뉴 펼침과 접힘, 키보드 이동, 모바일 서랍을 포함한 14가지 상태를 앱마다 확인했다. A↔B, A↔C, B↔C 합계 1,176건에서 픽셀과 선택한 DOM 및 접근성 트리가 일치했다. 같은 조건에서 대조군인 Forest 레일은 배경색이 달라졌다.
3. 같은 앱 소스와 세 버전표로 실행한 버전 보고서는 경로를 제외하고 일치했다. 기존 권장 버전·잠금·엔진 경고가 남아 있다. 이전 레일 검사의 문자열 판독 한계도 세 조건에 공통이다.

### 검증 범위

과거 모듈의 Firefox Transport에서 메뉴 접기 클릭이 일부 시도에 시간 초과해 Enter로 확인했다. 별도 로그인 실패·재시도 시험은 Map과 Transport에 최대 1단계 색 차이가 있었고 같은 입력의 재시험에서도 달라졌다. 키보드와 포인터의 모든 동작이나 운영 화면 전체가 동일하다는 결론은 내리지 않는다. 등록 자체에 따른 차이가 없다는 판정이며 경고를 실패로 승격할지는 T-502에서 추적한다.
