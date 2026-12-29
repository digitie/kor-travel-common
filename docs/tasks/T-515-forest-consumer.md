# T-515 kor-travel-forest를 공통 소비자로 등록

- 상태: IN_PROGRESS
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

위 자료로 등록과 이름 변경을 확인했다. 등록 이전과 이후에 나머지 일곱 앱의 검사와 화면이 같았는지는 당시 비교 기록으로 확인해야 한다. 현재 설치본의 대비 시험만으로 완료 처리하지 않는다.
