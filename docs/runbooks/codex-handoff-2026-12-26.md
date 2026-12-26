# 공용 1.15.1·1.17.0 채택과 배포 — Codex 인계 (2026-12-26)

**2026-12-26 갱신** — 여덟 앱의 배포와 [공용 정식 발행](../evidence/releases/ops-console-ui-1.15.1-catalog.md#발행)을 마쳤다. 아래 1~3절은 인계 당시 기록이다. 4절의 날씨 #436은 #437에 합쳤다. 기존 특보 복제 작업과 데이터는 유지한다.

Claude의 사용 한도 때문에 진행 중인 일을 Codex에 넘긴다. **1순위는 배포, 2순위는 문서다**(소유자, 2026-12-26). 이 문서는 전체 순서와 규칙을 담는다. 서버 주소, 명령, 로그 위치처럼 공개하지 않는 것은 개발 PC의 비공개 인계 폴더에 있다.

## 1. 먼저 읽을 것

1. 이 문서
2. 개발 PC 소유자 홈의 `ops/handoff-20261226/` (저장소에 올리지 않는다)

| 파일 | 내용 |
|---|---|
| `private/coordinator-summary.md` | 전체 상태, 소유자의 결정과 원문, 금지 사항. 17시 무렵까지의 기록이다 |
| `private/brief.md` | 결정과 단계를 시간순으로 적은 기록. 맨 아래가 가장 새것이다 |
| `geo.md`, `weather.md`, `transport.md`, `concierge.md`, `forest.md` | 앱마다 지금 판, 되돌릴 판, 배포와 되돌리기 명령, 확인 항목 |
| `map.md`, `pinvi.md`, `n150-pair.md` | Map 이미지, PinVi PR, 두 앱을 함께 배포하는 절차 |
| `manager.md` | Manager PR과 두 서버 설치 |
| `common.md`, `common-release/` | 공용 다음 PR과 정식 릴리스 준비물 |
| `weather-screen.md` | 날씨 다음 화면 PR |

3. 각 저장소의 `AGENTS.md`

앱 파일은 배포 단계마다 고쳐 적는다. **이 문서의 표와 다르면 앱 파일을, 앱 파일과도 다르면 GitHub와 서버의 실제 상태를 믿는다.**

## 2. 이어받을 때 가장 먼저 할 일

1. Claude 세션이 아직 일하는지 소유자에게 묻는다. 같은 서버를 둘이 함께 바꾸면 안 된다.
2. 아래 PR의 상태를 GitHub에서 확인한다.
3. 두 서버에서 실제로 도는 이미지의 커밋을 읽고 앱 파일과 견준다. 교체는 서버에서 따로 도는 스크립트가 하므로, 세션이 끊겨도 끝났거나 스스로 되돌아갔을 수 있다. **끝난 교체를 다시 돌리지 않는다.**
4. 멈춘 수집 일정이 남았는지 확인한다. 교체는 일정을 멈추고 끝에 되살린다. 일부러 꺼 둔 일정은 앱 파일에 적혀 있다.

## 3. 1순위: 배포

여덟 앱에 UI·tokens·toast 1.15.1과 Python 1.17.0을 넣어 배포한다. 묶음과 핀은 [UI 1.15.1](../evidence/releases/ops-console-ui-1.15.1-catalog.md)과 [Python 1.17.0](../evidence/releases/py-1.17.0.md)에 있다.

2026-12-26 17시 30분의 상태다.

| 앱 | PR | 상태 | 남은 것 |
|---|---|---|---|
| forest | [#62](https://github.com/digitie/kor-travel-forest/pull/62) | 배포함 | 없음 |
| concierge | [#380](https://github.com/digitie/kor-travel-concierge/pull/380) | 배포함 | 없음 |
| geo | [#744](https://github.com/digitie/kor-travel-geo/pull/744) | 병합함 | 도는 수집이 없을 때 교체 |
| weather | [#435](https://github.com/digitie/kor-travel-weather/pull/435) | 리뷰·CI·화면 시험 통과 | 로컬 백엔드 전체 시험, 병합, 배포 |
| transport | [#485](https://github.com/digitie/kor-travel-transport/pull/485) | 리뷰·CI·화면 시험 통과 | 로컬 백엔드 전체 시험, 병합, 배포 |
| Manager | [#790](https://github.com/digitie/kor-travel-docker-manager/pull/790) | 리뷰·CI 통과 | 로컬 전체 시험, 병합, 설치 |
| Map | [#1742](https://github.com/digitie/kor-travel-map/pull/1742) | 병합함, 이미지 준비함 | PinVi와 함께 배포 |
| PinVi | [#982](https://github.com/digitie/pinvi/pull/982) | 리뷰 조건부 승인 | weather 핀, 시험, 병합, 배포 |

### 순서

1. **geo** 교체를 끝낸다.
2. **weather**와 **transport**는 geo 다음에 먼저 준비된 쪽부터 한다. 같은 서버의 교체는 겹치지 않는다. weather는 DB 변경이 있으므로 `weather.md`의 순서를 지킨다.
3. **weather #435의 병합 커밋**으로 PinVi #982의 weather 명세와 핀, 짝 계약을 갱신한다. 바뀐 부분을 두 리뷰어가 다시 본다.
4. **Manager #790**은 병합한 뒤, 새 Manager에 맞는 Map·PinVi 되돌리기 도구를 만들어 리뷰받는다. weather 배포와 이 도구가 모두 끝나야 설치한다. 순서를 바꾸면 Map과 PinVi를 되돌릴 수 없다.
5. **Map과 PinVi**를 함께 배포한다. Map이 먼저다. 병합 직전에 PinVi `apps/api/Dockerfile`의 되돌리기 라벨이 지금 운영 중인 PinVi 커밋과 같은지 확인한다.
6. 여덟 앱의 실제 판을 확인한 뒤 공용 **UI 1.15.1과 Python 1.17.0을 정식으로 릴리스**한다. 절차는 [release.md](release.md), 준비물은 `common-release/`에 있다.

### 배포를 시작해도 되는 조건

- 그 서버에서 실제로 도는 수집, 백업, 업데이트, 다른 교체가 없다.
- 비정상 컨테이너가 없고 디스크에 여유가 있다.
- 다가오는 정기 수집 시각은 기다리지 않는다(소유자 결정). 다만 앱 파일에 적힌 피할 시간은 지킨다.
- 운영 이미지는 **병합 커밋으로만** 개발 PC에서 만들고 파일로 보낸다. 서버에서 빌드하지 않는다.

### 되돌리기

교체하는 동안 새 API가 정상으로 뜨지 않으면 스크립트가 스스로 되돌린다. **교체가 끝난 뒤에 문제가 보이면 멈추고 소유자에게 먼저 묻는다.** DB를 함께 내려야 하는 앱은 새 이미지로 DB를 내린 뒤 옛 이미지를 켠다.

## 4. 배포 뒤에 이어 갈 일

배포에 자리를 내주려고 아래 PR의 시험은 멈췄다. 모두 병합하지 않은 draft다.

| 일 | PR | 다음에 할 것 |
|---|---|---|
| 공용 UI 1.16.0 | [common #366](https://github.com/digitie/kor-travel-common/pull/366) | 관련 시험, 상태 배지·로그 목록·지도 요약의 앞뒤 그림, 전체 브라우저 시험, 리뷰 두 건 |
| Map 적재 속도(migration 491) | [Map #1743](https://github.com/digitie/kor-travel-map/pull/1743) | 실제 크기 사본에서 결과가 같고 **분명히 빠른지** 확인. 빨라지지 않으면 넣지 않는다. 2027-01-04의 인허가 적재를 시작하기 전에 배포한다 |
| 날씨 다음 화면 | [weather #436](https://github.com/digitie/kor-travel-weather/pull/436) | #435 병합 뒤 main으로 옮기기, 브라우저 시험, 리뷰. 상세 제목 아래에 "무안군 대표 지점"처럼 지역 이름을 적는 안으로 정했다 |
| 기상특보 새 구조 | [weather #437](https://github.com/digitie/kor-travel-weather/pull/437) | 설계안만 있다. 화면 시안을 소유자에게 확인받은 뒤 그 PR의 순서대로 구현한다 |

앱마다 남은 할 일은 각 저장소의 `docs/tasks.md`에, 공용은 [tasks.md](../tasks.md)와 [T-534](../tasks/T-534-next-ui-py.md)에 있다.

### 날짜가 정해진 일

| 날짜(KST) | 할 일 | 자세한 곳 |
|---|---|---|
| 12-27 새벽 | geo 응답 시간을 배포 전과 비교 | `geo.md` |
| 12-27 아침 | 여객선 시간표와 유가 수집이 새 시각에 처음 도는 것 확인 | `transport.md` |
| 12-27 저녁 | concierge 정기 수집을 본 뒤 받아쓰기 재시도. 막히면 바로 멈춘다 | `concierge.md` |
| 12-28 새벽 | 고캠핑 수집 확인 | `n150-pair.md` |
| 01-02 | 월간 백업 확인 뒤 Map의 숲·산 삭제 도구 정리 | `private/coordinator-summary.md` |
| 01-03 밤 | 인허가 원본 받기가 모든 종류에서 성공했는지 확인 | `private/procedure-mois-0104.txt` |
| 01-04 | 인허가 장소 적재 시작. 적재하는 동안 DB 구조를 바꾸지 않는다 | 같은 문서 |
| 01-17 전 | 주유소 90일 미관측 규칙이 배포됐는지 확인 | `private/coordinator-summary.md` |

## 5. 소유자에게 묻고 해야 하는 일

아래는 답이 없거나 승인받지 않았다. 추천이 있어도 먼저 묻는다.

- 날씨 캐시의 비밀번호 바꾸기(추천: 다음 날씨 배포 때)
- 서버 관리 포트의 접속 제한 넓히기, 서버 재시작
- PinVi 자동 삭제의 승인 단추. 소유자만 누른다
- PinVi 관리 화면의 새 주소와 분리
- 배포가 끝난 앱 되돌리기, Map의 중복 장소 합치기 되돌리기
- 운영 자료, 백업, 이미지 지우기
- 새 유료 호출이나 외부 자료의 새 이용

이미 정한 것은 다시 묻지 않는다. 목록은 `private/coordinator-summary.md`의 "Owner decisions"에 있다. 특히 Manager는 계정 하나로 두고, 배포 전 백업은 하지 않으며, 외부 개발자에게는 자료를 열지 않는다.

## 6. 작업 규칙

- main에 직접 push하지 않는다. 착수하면 바로 draft PR을 열고 자주 push한다. 저장소마다 PR은 하나로 묶는다.
- 코드 PR은 **최종 head의 CI, 로컬 백엔드 전체 시험, 렌즈가 다른 리뷰 두 건**을 모두 마치고 병합한다. 뒤에 바뀐 부분도 두 리뷰어가 본다. 문서만 바꾼 PR은 CI만 본다.
- `.github`나 공용 정책 파일이 바뀐 PR은 그 차이를 직접 읽고 병합한다.
- 병합 방법: PinVi와 Manager는 squash, 나머지는 merge commit. 늘 `--match-head-commit`을 쓴다.
- 화면이 달라지면 앞뒤 그림을 소유자에게 보이고 진행한다.
- PR의 제목, 본문, 댓글은 한국어로 쓴다.
- **저장소는 모두 공개다.** 운영 주소와 경로, 비밀값, 운영 건수와 시각, 접근 제어의 약점, 장애의 자세한 내용, 이용자 자료를 PR·커밋·문서·시험 이름에 적지 않는다.
- 비밀값과 컨테이너 환경값은 화면에 출력하지 않는다. 이름과 설정 여부만 본다.
- `git worktree prune`과 이름 없는 `git stash`를 쓰지 않는다. Map에서 `ruff format`을 쓰지 않는다.
- Docker의 `system prune`, `volume prune`, `builder prune`을 쓰지 않는다. 다른 세션의 컨테이너와 파일을 건드리지 않는다.
- 개발 PC의 무거운 시험은 WSL의 `heavy` 줄에 세운다. 배포를 막는 시험이 먼저다.
- 운영 DB에서 큰 표를 통째로 세거나 분석 도구를 돌리지 않는다.

## 7. 이 문서를 닫는 때

여덟 앱의 배포와 정식 릴리스가 끝나고 4절의 PR이 저마다의 할 일로 옮겨지면, 이 문서에 끝난 날짜를 적고 [README](README.md)의 목록에서 지난 인계로 옮긴다.
