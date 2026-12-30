# 2026년 4분기 소비자 감사

2026-12-30 06:57 KST에 [소비자 여덟 곳의 로컬 커밋](../survey/README.md)과 Common `fba30891b48a33844335812d29fbe580c9b1e729`을 대조했다. 비교 중인 이관 작업과 구분하기 위해 `git archive`에서 검사 대상 소스·설정·잠금 파일만 추출하고, 추적 경로 검색에는 같은 SHA를 사용했다. 검사 도구는 Python 3.14.4, Git 2.53.0과 해당 Common 커밋의 `check_versions.py`, `validate_manifest.py`, `ux_lint.py`다. 통합 지도는 이번 [T-012](../tasks/T-012-collect-manifests.md) 도구로 생성했다.

**30일 이내 재검토하거나 만료되는 예외가 없었다.** Docker Manager는 Dagster 호스트와 백엔드가 서로 다른 Python 버전을 사용한다. Provider 세 종류는 앱마다 커밋이 다르다. 우선 이 두 범위를 앱별로 확인해야 한다.

## 1. 7개 항목 실측

| 앱 | 버전 권장 차이 / 엔진 미확인 | 매니페스트 형식 · 잠금 파일 수 | 버전 예외 | OpenAPI 3월 / 6월 | 대비 기준선 | UX 지적 / 경고 | 추적 UI 패치 | 종합 판정 |
|---|---|---|---|---|---|---|---|---|
| concierge | 42 / 1 | 통과 · 7 | 0 | 1 / 7 | 0 | 130 / 5 | 0 | |
| docker-manager | 18 / 1 | 통과 · 3, 호스트 별도 | 0 | 0 / 2 | 0 | 26 / 0 | 0 | |
| forest | 15 / 0 | 통과 · 3 | 0 | 1 / 2 | 0 | 50 / 0 | 0 | |
| geo | 16 / 0 | 통과 · 2 | 0 | 0 / 6 | 0 | 51 / 0 | 0 | |
| map | 11 / 0 | 통과 · 2 | 0 | 1 / 1 | 0 | 64 / 8 | 0 | |
| pinvi | 30 / 0 | 통과 · 4 | 0 | 1 / 3 | 0 | 108 / 74 | 0 | |
| transport | 15 / 0 | 통과 · 4 | 0 | 1 / 2 | 0 | 111 / 2 | 0 | |
| weather | 17 / 1 | 통과 · 2 | 0 | 2 / 1 | 0 | 78 / 2 | 0 | |

- **버전**은 `NOT_RECOMMENDED`와 `NO_ENGINES`의 판정 수다. 나머지 결과는 모두 `OK`였다. 엔진 확인 대상은 각 앱 `.github/workflows/ci.yml`의 Node 설정이다. Concierge 124행, Docker Manager 129행, Weather 195행을 다음 CI 수정 때 확인한다.
- **매니페스트**는 8곳의 루트 파일이 모두 형식 검사를 통과했고 선언 경로 27개가 있었다. npm 잠금 파일의 tokens·ui는 각 선언과 같은 1.15.1이다. Common 기준 커밋의 권장값은 1.16.0이다. Python 선언은 모두 1.17.0이다. Forest·PinVi·Transport·Weather는 `uv.lock`의 버전, Geo·Map·Concierge는 `pyproject.toml` 또는 `requirements.txt`의 Git 참조를 [1.17.0 제작 커밋](../evidence/releases/py-1.17.0.md)과 대조했다.
- **Docker Manager**의 `docker/dagster-host/requirements.txt`와 `docker/dagster-host/vendor/README.md`는 1.12.0으로 일치한다. 백엔드 사본의 Common 참조와 호스트 wheel의 관리 범위가 다르다. 다음 호스트 변경 시 [T-506](../tasks/T-506-quarterly-drift-audit.md)에서 이 분리 유지 여부를 확인한다.
- **예외**는 [버전 레지스트리](../../versions.json)의 `exceptions` 및 각 매니페스트의 두 예외 목록이 모두 비어 있었다. [OpenAPI 레지스트리](../standards/openapi-exceptions.yaml)의 31건은 별도로 집계했다. `airport`는 Transport, `ktdm`은 Docker Manager다. `review`는 2027-03-31이 7건, 2027-06-25가 24건이고 `sunset`은 모두 비어 있다. 2027-01-29까지 기한이 오는 항목이 없어 연장 대상도 없다. 3월에는 Map M3.3, PinVi·Forest·Transport M8.1, Concierge M6, Weather M8.1·M3.3을 재검토한다.
- **기준선**은 매니페스트에 경로가 없고 추적 파일 중 대비·UX 기준선 JSON도 없었다. 대비 자체는 `NOT_RUN(시각 검사 범위 밖)`이다. UX는 앱 루트 전체의 `findings`와 `warnings` 개수다. 토큰 파일을 제외하지 않은 결과여서 실제 수정 건수는 별도 판정한다. Transport의 P2 1건, P3 3건, P5 6건, P8 3건 외에는 모두 P4b였다.
- **UI 패치**는 추적 패치 파일 및 설치 스크립트 후보가 모두 없었다. [T-211](../tasks/T-211-ui-registry-channel-drift.md)에서 종료한 `ui_drift.py`와 설치본·이력 비교는 `NOT_RUN(도구 미제공, 설치본 미수집)`이다. 표의 0은 현재 추적 파일 수에만 적용한다.

## 2. Provider SHA

[감사 절차](../runbooks/quarterly-drift-audit.md) §7의 Git 참조를 이름과 40자리 SHA로 중복 제거했다. 총 22종 가운데 두 앱 이상에서 SHA가 달랐던 항목은 다음과 같다. 표에는 앞 12자리만 썼다.

| 패키지 | 앱별 커밋 | 후속 |
|---|---|---|
| python-knps-api | Forest `0bb7a0560435`, Map `ec44def1d31f` | 두 앱이 쓰는 국립공원 데이터 모델을 다음 provider 갱신 때 대조 |
| python-krforest-api | Forest `64890741fd8c`, Weather `d88a87b76b75` | 두 앱의 산림 데이터 호환성 확인 |
| python-khoa-api | Map `54ab5011393e`, Weather `008f65ef3b9b` | 해양 데이터 응답을 두 앱에서 함께 확인 |

세 패키지에는 `versions.json`의 고정 ref가 없다. ref가 명시된 python-kasi-api, python-krex-api, python-vworld-api는 관측한 SHA와 일치했다. 이전 분기와의 변화는 `NOT_RUN(첫 감사)`이며 이 표를 다음 비교의 기준으로 쓴다.

## 3. 실행 근거와 외부 선행

[재실행 절차](../runbooks/quarterly-drift-audit.md) §2~7을 사용했다. 버전 검사의 감사일은 `--today 2026-12-30`으로 지정했다. 여덟 앱의 버전·매니페스트·UX 검사는 각각 종료 코드 0이었다. 원시 파일은 저장소 밖에 보관했다. 아래의 `<app>`은 표의 첫 열이다.

| 파일 | 확인한 값 |
|---|---|
| `<app>.sha`, `<app>.manifest.log`, `integration-map.md` | 입력 커밋, 형식, 앱별 선언. 실측 지도 SHA-256은 `57662533720f9e0357e6abd12f6c7069eb0b847c342682f2cb484575fa8e5f30`이다. |
| `<app>.versions.json`, `<app>.ux.json` | 버전 판정 및 UX 전체 지적·경고 |
| `<app>.audit.json`, `<app>.patches.txt`, `<app>.patch-candidates.txt`, `<app>.providers.txt` | 잠금 파일 수, 추적 기준선·패치, provider 전체 SHA |

원격 main 확인, 승인 핀 변경, GitHub Actions smoke 실행은 `NOT_RUN(로컬 감사 범위)`이다. [승인 목록](../../consumers.pins.json)은 Map·Weather·옛 Airport의 4개 역할을 담고 있다. 이 목록을 8개 앱 전체의 감사 시점으로 해석하지 않는다. 각 역할의 유효성 확인, 핀 갱신과 smoke 성공 URL은 외부 선행으로 남기고 종합 판정은 비웠다.

## 4. 12월 30일 승인 핀 실측

첫 감사 뒤에 권한과 버전을 다시 확인했다. [Map #1746](https://github.com/digitie/kor-travel-map/pull/1746)의 병합 커밋 `b7085e10d5ba6bb4567b712e076ab7ff693f1d3c`에 대해 승인된 map-tokens만 갱신했다. 다른 역할의 핀과 승인 범위는 유지한다.

| 실행 | 관찰과 조치 |
|---|---|
| [최초](https://github.com/digitie/kor-travel-common/actions/runs/52664082470) | 루트 설치 후 하위 앱에서 잠금을 빼고 다시 풀자 TypeScript 6.0.3과 openapi-typescript의 5.x 요구가 충돌했다. 시험 핀을 `6bd8b92`에서 복원했다. |
| [설치 수정](https://github.com/digitie/kor-travel-common/actions/runs/52664871637) | 루트 작업 공간에서 설치와 타입 검사가 통과했다. 정적 페이지 생성에 필요한 Map 주소가 없어 `d9726fd`에서 핀을 다시 복원했다. |
| [최종](https://github.com/digitie/kor-travel-common/actions/runs/52665379219) | `6b85fd6`에서 세 주소는 Map CI와 같은 루프백을 사용했다. 공개한 tokens 1.18.0의 digest와 설치 경로에 해당하는 npm 무결성, 통합 지도 보관, 타입 검사, Webpack과 Turbopack 빌드가 통과했다. |

독립 앱 잠금, 루트 자체, 루트 작업 공간, 서로 무관한 두 잠금, 다른 이름과 같은 버전의 다른 파일을 회귀 시험으로 구분했다. 설치 도구는 실행한 workflow 커밋에서 읽고, 승인과 패키지 검사는 지정한 Common 기준에서 읽는다. 로컬 빌드는 Next.js의 Geist Mono 글꼴 사본을 사용했다. Turbopack에서는 같은 파일을 임시 루프백 서버로 제공했다.

후속은 [T-506](../tasks/T-506-quarterly-drift-audit.md)에서 관리한다. 이번 실측은 Map 토큰 1건이다. 다른 소비자의 설치본, 과거 우회 이력과 OpenAPI 예외 제거는 따로 확인한다.
