# T-518 프로젝트별 CI 대기 시간 줄이기와 구성 통일 — 완료 (2026-12-30, PR #384)

- 상태: DONE
- 우선순위: P2
- Gate: 저장소별 CI와 개선 전후 측정
- 선행: 없음

## 목표

PR을 올리고 모든 검사가 끝날 때까지의 시간을 모든 저장소에서 중앙값 10분, p90 20분 이하로 줄이고 구성을 맞춘다. 모의 계산에서 순서 1~4만으로는 p90이 31분쯤이라 목표는 순서 6까지 마친 뒤 판정한다. 근거는 [2026-12-22 조사](../reports/2026-12-22-ci-survey.md)에 있다.

## 고정 결정

- 시험을 빼거나 약하게 하지 않는다. 같은 시험의 중복만 없애고 나머지는 나누거나 병렬로 돌린다.
- Python은 모든 저장소를 먼저 3.12로 통일하고, 끝나면 3.14로 옮긴다. manager는 운영이 3.14라 처음부터 3.14로 시험한다(소유자, 2026-12-22).
- 필수 검사는 버전 없는 이름 `gate` 하나이고 모든 저장소에 켠다([ADR-027](../adr/027-single-gate-required-check.md)). 저장소 설정은 유지자가 바꾼다.
- 앱의 필수 검사는 그 앱의 `policy`가 통과한 뒤에 바꾼다. 먼저 필요한 일은 [조사 §6](../reports/2026-12-22-ci-survey.md#필수-검사를-gate로-바꾸는-순서)에 있다.
- draft PR에서도 지금처럼 모두 돌린다. 순서 1~4를 마치고 다시 잰 뒤 정한다.
- 요금제는 순서 1~5 뒤에 다시 본다.
- 자체 runner는 쓰지 않는다. 대상 저장소가 모두 공개다.

## 구현 범위

- [x] 조사 결과와 다시 재는 도구 `tools/ci_timing.py`
- [x] 1. Python 3.12 통일(앱별 `claude/python-312` PR, common은 #308)
- [x] 2. 앱 8곳에서 `policy / check`가 통과했다. 별도로 남은 같은 검사를 대조해 중복만 제거한다.
- [x] 3. 8개 앱의 정책 파일로 CI와 push 전 로컬 검사가 같은 `tools/policy.py`를 사용한다. 아래에서 다시 실행한 로컬 범위는 gate 구성이다.
- [x] 4. Common과 소비 앱 8곳에 집계 `gate`를 적용했다. Pinvi는 aggregate-ci.yml에서 모은다. 필수 검사 설정은 별도다. 절차는 [CI policy와 gate](../runbooks/ci-gate.md)에 있다.
  - [x] 다른 PR 위에 쌓은 PR의 조각 검사와 앱 자체 검사를 PR의 base와 main 둘 다와 비교하기. 손으로 돌린 `gate`는 필수 검사로 쓰이지 않는 것을 확인했다.
  - [x] 기본 브랜치가 아닌 PR의 검사 범위 축소를 공용 집계에서 거절한다. 정책 실행에는 `--stacked`를 넘긴다. 두 경로의 역할은 아래에 구분했다.
- [x] 5. Map 단위·API·통합 시험을 나눴다. API와 통합은 각각 두 조각이다.
- [x] 6. transport, weather, pinvi 백엔드 시험의 병렬 실행과 조각 균형
- [x] 7. main에서만 캐시 저장
- [x] 8. 같은 입력과 같은 범위의 중복 제거. 설치본·서로 다른 DB 조합은 별개로 유지한다.
- [x] 9. 공용 composite action과 빠진 검사 채우기. [T-401](T-401-reusable-workflows-quality.md), [T-403](T-403-consumer-ci-alignment.md)의 기존 공용 설정을 재사용한다.

## 범위 밖

앱의 시험 내용 변경, 배포 자동화, 요금제 변경, 저장소 ruleset의 실제 변경(소유자 승인 뒤 따로 한다).

## 예상 변경 파일

- common: `.github/workflows/`의 재사용 workflow, `.github/actions/`, `tools/`, `docs/standards/ci-deploy.md`, `docs/runbooks/branch-protection.md`
- 앱: `.github/workflows/`, `.python-version`, 시험 병렬화에 필요한 `conftest.py`

## 수용 기준

- [x] 변경 전후에 모은 시험 개수가 같다. 나눈 조각의 합이 전체 목록과 같다.
- [x] `gate`가 앞 job의 실패, 취소, 예상하지 않은 건너뜀에서 실패하는 것을 시험으로 고정한다.
- [x] 단계별 표본 수와 측정값을 남긴다. `tools/ci_timing.py`의 실행 묶음과 작업별 대기를 구분했다.
- [x] 순서 1~5가 끝난 뒤 저장소별 중앙값과 p90을 다시 재고, 순서 6이 끝난 뒤 목표와 비교한다.

## 검증 명령

```bash
python -B -X utf8 -m unittest tests.test_ci_timing
python tools/ci_timing.py collect --out <폴더> --since <날짜> --until <날짜>
python tools/ci_timing.py report --data <폴더>
```

## evidence

- 조사: [2026-12-22 보고서](../reports/2026-12-22-ci-survey.md), [job별 시간](../evidence/ci-2026-12/job-times.csv), [모의 계산](../evidence/ci-2026-12/whatif.py)
- 순서 6의 병렬 실행 효과: `NOT_RUN(가정값만 있음)`

## rollback

저장소마다 PR 하나로 나눠 되돌린다. 필수 검사를 `gate`로 바꾼 뒤에는 `gate`를 둔 채 옛 job을 되살리는 PR을 병합하고, 설정을 옛 이름으로 바꾸고, 그 뒤 `gate`를 지운다([조사 §6](../reports/2026-12-22-ci-survey.md#필수-검사를-gate로-바꾸는-순서)).

## 2026-12-30 후속 근거

[소비 앱 검증](../evidence/releases/common-117-consumers.md)에서 시험 분할 전후 목록을 대조했다. 시간은 고정 커밋과 작업 범위를 구분해 비교한다.

## 2026-12-30 추가 확인 (PR #377)

앞 job 실패·취소·예상하지 않은 생략을 막는 gate 회귀 기준을 충족했다. 소비 앱 8곳 작업본에서 policy-check와 gate가 연결됐고 구성 검사도 통과했다. Pinvi는 aggregate-ci.yml을 쓴다. 12월 25~29일 UTC 첫 시도 성공 PR 258묶음의 중앙값은 10.2분, p90은 17.0분이다. 소비 앱 208묶음의 기존 집계는 유지한다. Common은 UTC 마감까지 5건을 보태 50건 16.2 / 21.1분으로 갱신한다. Map 14.6 / 17.2분, Transport 13.1 / 15.9분도 목표 미달이다. [#372의 Next 검증](https://github.com/digitie/kor-travel-common/actions/runs/52642955045/job/162910504773)은 1,212초였다. 공용 분할 도구 9개가 앱 PR에 포함되는지, Map을 포함한 전체 시험 집합이 동일한지, 단계 6 후 저장소별 시간이 목표에 드는지 확인한다. 유지자의 필수 검사 전환은 별도로 진행한다.

## 2026-12-30 병합된 소비 앱의 실제 CI

**진행 중.** 병합 PR의 최종 head에서 `policy / check`와 `gate`가 모두 성공했다. 각 커밋에서 정책 파일과 workflow를 추출해 Common의 `tools/policy.py --root <앱> --gate-only`도 8곳 모두 통과했다. Geo를 뺀 7곳의 `scripts/_common/ci_changed_paths.py`와 Forest·Transport의 `scripts/_common/shard_tests.py`는 **9개 모두 커밋에 포함**됐고 Common `ed28d2e` 원본과 바이트가 같다.

| 병합 PR | PR head | 집계 실행 | 첫 시도 묶음(초) |
|---|---|---|---:|
| Map #1746 | `681e5b3f` | [CI](https://github.com/digitie/kor-travel-map/actions/runs/52657074584) | 1,392 |
| Transport #491 | `9ac8e259` | [CI](https://github.com/digitie/kor-travel-transport/actions/runs/52661366475) | 932 |
| Weather #440 | `8c41e169` | [CI](https://github.com/digitie/kor-travel-weather/actions/runs/52654867727) | 949 |
| Pinvi #1003 | `caa02947` | [집계](https://github.com/digitie/pinvi/actions/runs/52657983614) | 932 |
| Forest #63 | `f4b2fa32` | [CI](https://github.com/digitie/kor-travel-forest/actions/runs/52654867288) | 659 |
| Geo #745 | `f5eed326` | [CI](https://github.com/digitie/kor-travel-geo/actions/runs/52654866477) | 501 |
| Concierge #381 | `4386f1a2` | [CI](https://github.com/digitie/kor-travel-concierge/actions/runs/52654869878) | 544 |
| Manager #795 | `e133993b` | [CI](https://github.com/digitie/kor-travel-docker-manager/actions/runs/52654867331) | 447 |

`tools/ci_timing.py report`로 같은 head의 PR 실행을 생성 간격 120초로 묶었다. 앱당 1건, 합계 8건의 중앙값 13.3분, p90 18.0분이다. Forest는 CI 하나의 592초와 병렬 workflow까지 포함한 659초를 구분한다. 표본이 작아 단계별 효과나 저장소별 장기 목표 달성으로 해석하지 않는다. 7일 관측은 후속이다.

### 분할 전 목록과 조각 검증

- Map·Forest·Transport에서 GitHub artifact 12개의 SHA-256을 대조하고 수집 목록과 실행 기록을 다시 읽었다. 각 조각의 전체 수집 목록이 순서까지 같았고, 조각별 `record.json`의 `executed`를 합친 시험 ID별 횟수가 원본과 같았다. 누락·중복·추가 각 0건이다. setup에 들어간 생략 시험도 기록된다.
- Map [API](https://github.com/digitie/kor-travel-map/actions/runs/52657074584/job/162959118106)는 921 + 1,222 = 2,143건, [통합](https://github.com/digitie/kor-travel-map/actions/runs/52657074584/job/162966045890)은 632 + 1,663 = 2,295건이다. [단위·Dagster](https://github.com/digitie/kor-travel-map/actions/runs/52657074584/job/162956145004)는 각각 5,230 통과·7 생략, 1,388 통과·1 생략이다.
- [Forest](https://github.com/digitie/kor-travel-forest/actions/runs/52654867288/job/162952995012)는 4조각 1,837건, [Transport](https://github.com/digitie/kor-travel-transport/actions/runs/52661366475/job/162977214720)는 runner 4개에 worker 3개씩 5,184건이다. Transport의 worker 실행 시간은 240~584초로 가장 긴 조각이 평균의 1.40배다.
- [Weather](https://github.com/digitie/kor-travel-weather/actions/runs/52654867727/job/162948782001)는 수집과 세 조각 합이 3,999건이고 실제 통과 수도 1,681 + 1,065 + 1,253건이다. 수집 시각이 들어간 매개변수 ID를 빼고 이름별 횟수와 파일 순서를 비교한다.
- [Pinvi API 통합](https://github.com/digitie/pinvi/actions/runs/52657983614/job/162960165371)은 4조각 1,512 통과·4 생략이다. 같은 head의 `apps/api`와 `contracts`로 로컬에서 전체와 각 조각을 `pytest --collect-only`로 수집했다. CI와 같은 `least_duration`으로 나눈 368 + 387 + 386 + 375건의 ID별 횟수가 전체 1,516건과 일치했다. 실제 실행 기록을 ID 단위로 대조한 범위는 위 세 앱이다.

### 수정한 판정과 남은 일

- 로컬 정책 검사가 `skippable`의 같은 job을 두 번 적으면 마지막 값으로 덮어썼다. 이제 중복, changes 자체의 생략 허용, 집계가 기다리지 않는 job이나 changes를 참조하는 규칙을 미리 거부한다. 시간 집계에서도 취소·실패·진행 중과 별도로 `neutral`, `action_required`, `stale` 등은 성공 표본에서 뺀다.
- Map 통합 두 조각은 487초와 903초였다. [직전 main의 파일별 시간](https://github.com/digitie/kor-travel-map/actions/runs/52555643565)으로 기존 `ordered_plan`을 다시 계산하면 262개 파일의 순서를 보존하며 경계가 78번째에서 120번째로 옮겨진다. #1746의 실측 파일 시간으로 합산한 최대/평균은 1.30 → 1.03, [병합 main](https://github.com/digitie/kor-travel-map/actions/runs/52660314991)은 1.40 → 1.03이다. 파일별 시간 갱신은 앱 패치 제안이며 새 경계에서의 DB 통합 시험과 실제 단축 시간은 미검증이다.
- Transport #491은 다른 PR 위에 쌓인 PR도 첫 부모와만 비교한다. 기본 브랜치와 일치할 때만 범위를 줄이는 수정안을 별도로 검증했다. 분기 7개와 도구 시험 24건이 통과했다. 앱 반영과 공용 정책의 범위 판정 검사는 남아 있다. 정책 검사 중복 제거, 캐시 저장 조건, 변경 이전 커밋과의 전체 시험 집합 비교, 필수 검사 설정 전환도 완료로 세지 않는다.

Ubuntu-26.04에서 Python 3.14.6으로 `python -B -m unittest tests.test_gate tests.test_policy tests.test_shard_tests tests.test_ci_changes tests.test_ci_timing`을 실행해 66건이 통과했다.

[직전 패키지 검사](https://github.com/digitie/kor-travel-common/actions/runs/52665947193/job/162986508765)는 약 30분 걸렸다. 이번 패치에서 설치 패키지의 브라우저 검사를 두 작업자로 나눴다. 파일 내부 실행 순서와 세 엔진의 검사 목록은 유지한다. 실제 창을 쓰는 파일은 back-button 하나다. 전체 CI 시간의 개선 여부는 같은 조건에서 다시 잰다.

## 2026-12-30 채택 PR 실측

캐시 복원과 저장을 분리해 PR에서는 복원하고 main에서만 저장한다. 쌓은 PR은 정책 검사에 --stacked를 전달해 origin/main과도 비교한다. 범위 축소는 앱별 시험과 공용 gate에서 함께 제한한다. gate는 기본 브랜치와 다른 base 또는 base 누락 시 변경 경로에 따른 생략을 거부한다. 수동 실행 전용으로 선언된 검사는 별도다. 사용자가 수동으로 실행한 워크플로와 PR 검사를 구분한다. 모의 실행과 실 DB, 설치 산출물처럼 검증 범위가 다른 검사는 유지했다.

분할 전 목록과 조각의 합을 시험 ID 및 등장 횟수로 대조했다. Forest 1,845건, Transport 5,192건, Pinvi API 통합 1,516건, Weather 4,006건 모두 누락과 중복이 없었다. 이는 같은 버전 소스에서 수집한 목록 대조다. 이후 추가한 시험 수는 별도 기록한다.

### PR 소요 시간 비교

tools/ci_timing.py로 측정했다. 단위는 분이다. 앞 표본과 12월 30일 표본의 관측일이 일부 겹치고, 저장소별 표본 수와 작업 대기열이 달라 독립된 실험으로 볼 수 없다. 마지막 열은 이번 채택 PR의 최종 커밋에서 첫 워크플로 생성부터 마지막 완료까지 걸린 시간이다.

| 저장소 | 이전 표본 수 | 중앙값 | p90 | 12월 30일 표본 수 | 중앙값 | p90 | 채택 PR |
|---|---:|---:|---:|---:|---:|---:|---:|
| common | 30 | 18.7 | 24.7 | 12 | 21.7 | 24.6 | — |
| 전체 | 132 | 11.0 | 19.8 | 38 | 15.7 | 24.2 | — |
| map | 11 | 14.6 | 19.5 | 3 | 19.6 | 22.5 | 19.6 |
| pinvi | 38 | 9.6 | 14.2 | 5 | 13.2 | 16.2 | 16.7 |
| manager | 14 | 4.1 | 5.4 | 3 | 5.5 | 7.1 | 5.5 |
| geo | 7 | 4.7 | 8.6 | 4 | 6.6 | 8.4 | 8.4 |
| transport | 11 | 13.4 | 15.5 | 3 | 23.4 | 23.9 | 23.4 |
| weather | 12 | 9.3 | 15.0 | 2 | 14.4 | 15.5 | 12.9 |
| concierge | 6 | 9.6 | 12.3 | 4 | 10.0 | 12.5 | 10.9 |
| forest | 3 | 9.8 | 10.7 | 2 | 9.3 | 10.7 | 7.7 |

12월 30일 전체는 중앙값 10분과 p90 20분 목표를 모두 넘었다. Manager, Geo, Forest는 두 기준을 모두 충족했다. Concierge의 중앙값은 표의 소수점 한 자리 기준으로 10.0분이다. 앱별 채택 PR은 모두 통과했다. 가장 긴 Transport의 23.4분 중 가장 오래 실행된 개별 백엔드 조각은 11.4분이었다. Map은 전체 19.6분 중 PostGIS 1번 조각이 14.3분이었다. 병렬 조각 외에 큐 대기와 선후 관계가 포함되므로 전체 시간을 조각 실행 시간으로 해석하지 않는다. 실제 병렬 실행 전 단계마다 따로 저장하지 않은 표본은 복원하지 않았다.

## 2026-12-30 공용 CI 후속 반영

[PR #385](https://github.com/digitie/kor-travel-common/pull/385)를 `3a5df85f`로 병합했다. 공용 Node 설정은 복원과 저장을 구분하고, 있는 그대로 설치한 패키지와 최종 후보의 바이트를 대조한다. 쌓인 PR은 [정책 검사](../../tools/policy.py)가 main까지 포함한다. [집계 검사](../../tools/gate.py)가 변경 경로에 따른 생략을 거절한다. [회귀 시험](../../tests/test_gate.py)에서 수동으로만 도는 검사의 예외와 PR에서 생략할 수 없는 경우를 나눴다.

| 비교 구간 | 전체 경과 | 패키지 완료까지 | 작업 대기 p90 | 러너 시간 합 |
|---|---:|---:|---:|---:|
| PostgreSQL 검사도 실행한 기존 8회 중앙값 | 1,208.5초 | 1,193.5초 | 13.9초 | 3,630초 |
| [브라우저 네 조각·두 DB 조합](https://github.com/digitie/kor-travel-common/actions/runs/52708780451) | 611초 | 551초 | 21.5초 | 4,024초 |
| [캐시와 시험본 일치 검사](https://github.com/digitie/kor-travel-common/actions/runs/52710330060) | 562초 | 531초 | 31.5초 | 3,926초 |
| [집계·분할 회귀 추가](https://github.com/digitie/kor-travel-common/actions/runs/52711950057) | 605초 | 592초 | 105.5초 | 3,915초 |

각 변경 후 표본은 첫 시도 한 건이다. 작업 대기 p90은 한 실행 안의 작업별 큐 시간에서 구했다. 여러 PR의 전체 소요 시간 p90과는 다르다. 마지막 실행의 검사 36개가 성공했고 시험용 1개를 생략했다. 브라우저는 1,048건 통과, 13건 생략이다. PostgreSQL 18에서 두 의존성 조합으로 각각 349건이 통과했다. 분할 누락과 집계 오류에 해당하는 변형 18개가 모두 거부됐다.

비교군 대비 총 경과는 약 50% 줄고 러너 시간 합은 7.9% 늘었다. 마지막 표본은 10분 목표보다 5초 길었다. 앞단의 작업 대기가 늘어 분할을 더 늘리지 않았다. 저장소 전체의 장기 목표를 달성한 것으로 판정하지 않는다.

## 2026-12-30 최종 대조

[최종 변경의 CI](https://github.com/digitie/kor-travel-common/actions/runs/52711950057)와 별도로 병합 트리에서 정책, 집계, 시험 분할, 변경 경로, 소요 시간, 워크플로 회귀 78건이 통과했다. 1차 검토에서 발견한 캐시 쓰기 경계, 설치본과 후보의 일치 검사, 조각과 집계 검사 누락을 보완했다. 마지막 두 시험은 잘못된 구성 18건을 거절했다. 추가한 회귀 시험은 전후 목록 비교에서 뺀 시험이 아니다.

이 작업의 승인 기준인 검사 보존·실패 집계·단계별 측정·목표 비교를 마쳤다. 전체 저장소의 중앙값 10분과 p90 20분은 12월 30일 표본에서 **미달성**이다. 장기 변화는 이번 릴리스 판정에서 제외된 후속 관측이며, 저장소 보호 규칙·요금제는 바꾸지 않았다.
