# T-515 kor-travel-forest를 공통 소비자로 등록

- 상태: READY
- 우선순위: P2
- Gate: 등록부 검사, forest CI, 다른 7개 소비자 회귀 없음
- 선행: 없음

## 배경

[kor-travel-forest](https://github.com/digitie/kor-travel-forest)는 숲·산 데이터를 맡을 새 앱이다. transport(`bc721730`)를 복사해 시작했으므로 Common 1.9.2·UI 1.7.3을 이미 쓰지만, Common에는 forest가 등록되어 있지 않다. 그래서 forest는 임시로 transport의 이름을 빌려 검사를 통과하고 있다.

forest의 가져오기(#1)와 정리(#3) PR은 2026-12-22에 병합됐다. 등록할 웹 앱은 관리 화면(`packages/kor-travel-forest-admin/frontend`)과 MCP 화면(`packages/kor-travel-forest-mcp-ui`) 두 개이고, `frontend/`는 없어졌다.

## 지금 빌려 쓰는 이름

| forest 위치 | 지금 값 | 바꿀 값 |
|---|---|---|
| `.github/workflows/ci.yml`, `common-adoption.yml`의 `--repo` | `kor-travel-transport` | `kor-travel-forest` |
| `kor-travel-common.lock.json`의 `repo` | `kor-travel-transport` | `kor-travel-forest` |
| 관리 화면의 `railService` | `transport` | `forest` |

## 할 일

1. `versions.json`의 `consumers`에 `kor-travel-forest`를 더한다. 처음에는 transport와 같이 `enforce: report`로 시작하고, 별칭은 `forest`로 한다.
2. 관리 메뉴 색을 정한다.
   - `packages/ui`의 `AdminRailService`에 `forest`를 더한다.
   - `packages/tokens/tokens.css`에 `data-kt-service="forest"` 값을 더하고 [관리 화면 표준](../standards/admin-console.md)의 색 표에 적는다.
   - 초록 계열은 Map 관리 메뉴가 이미 쓰므로 겹치지 않는 색을 고른다. [T-511](T-511-admin-rail-tone-identity-contrast.md)의 구분·대비 기준을 따른다.
3. `templates/fragments`, `templates/task-ledger`, `templates/vendored`에 forest용 파일이 필요한지 확인한다. transport 것과 같으면 새로 만들지 않고 그 이유를 적는다.
4. `tools/frontend_guard_lag_report.py`의 저장소 목록에 더한다.
5. 숲·산 제공자 라이브러리(`python-krforest-api`, `python-knps-api`, `python-krmount-api`)는 `providers` 정책이 보고만 하므로 등록이 꼭 필요한지 확인한다.
6. [T-513](T-513-consumer-followups.md)의 소비자 표와 "7개 앱"으로 적힌 문서를 찾아 8개로 바꾼다. 과거 증거 기록은 고치지 않는다.
7. `docs/integration-map.md`에 forest의 역할과 연결을 적는다. 이전이 끝나기 전에는 예정으로 표시한다.
8. 산림 데이터의 공통 계약이 필요한지 확인한다. 지금 `feature-contract`에는 주유소·공항 등 transport 참조 형식만 있다. [T-514](T-514-feature-contract.md)와 함께 판단한다.

## 순서

UI 형식과 토큰이 바뀌므로 1·2번은 패키지 릴리스가 필요하다. 릴리스한 뒤 forest가 새 버전을 고정하면서 빌려 쓴 이름을 한 번에 바꾼다. forest가 먼저 이름을 바꾸면 검사가 실패한다.

## 완료 기준

- forest에 transport를 빌린 이름이 남지 않는다. common이 소유한 모듈의 고유 이름은 제외한다.
- forest CI의 Common 검사가 모두 `kor-travel-forest`로 통과한다.
- 다른 소비자의 검사 결과와 화면이 바뀌지 않는다.
