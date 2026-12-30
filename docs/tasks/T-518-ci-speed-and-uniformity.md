# T-518 프로젝트별 CI 대기 시간 줄이기와 구성 통일

- 상태: IN_PROGRESS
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
- [ ] 2. 정책 검사를 job 하나로 묶기. 공용 부분(`policy-check.yml`)은 만들었다. 앱에는 Python 1.11.0 발행 뒤 의존성 기준을 맞추는 PR에서 켠다. common 자체 회귀는 소비자 쪽에서 돌리지 않는다.
- [ ] 3. 2와 같은 검사를 push 전에 돌리는 `tools/policy.py`. 앱 적용이 남았다.
- [ ] 4. 늘 끝나는 집계 `gate`. 판정과 시험을 만들고 common PR에 적용했다. 앱 적용과 pinvi workflow 통합이 남았다. 절차는 [CI policy와 gate](../runbooks/ci-gate.md)에 있다.
  - [x] 다른 PR 위에 쌓은 PR의 조각 검사와 앱 자체 검사를 PR의 base와 main 둘 다와 비교하기. 손으로 돌린 `gate`는 필수 검사로 쓰이지 않는 것을 확인했다.
  - [ ] 앱이 범위를 줄일 때 base가 기본 branch인지 가리는 것을 `policy`가 확인하기. 지금은 앱마다 시험으로 고정한다.
- [ ] 5. Map 통합·단위 시험 나누기
- [ ] 6. transport, weather, pinvi 백엔드 시험의 병렬 실행과 조각 균형
- [ ] 7. main에서만 캐시 저장
- [ ] 8. 남은 중복 제거
- [ ] 9. 공용 composite action과 빠진 검사 채우기. [T-401](T-401-reusable-workflows-quality.md), [T-403](T-403-consumer-ci-alignment.md)과 범위를 합칠지 먼저 정한다.

## 범위 밖

앱의 시험 내용 변경, 배포 자동화, 요금제 변경, 저장소 ruleset의 실제 변경(소유자 승인 뒤 따로 한다).

## 예상 변경 파일

- common: `.github/workflows/`의 재사용 workflow, `.github/actions/`, `tools/`, `docs/standards/ci-deploy.md`, `docs/runbooks/branch-protection.md`
- 앱: `.github/workflows/`, `.python-version`, 시험 병렬화에 필요한 `conftest.py`

## 수용 기준

- [ ] 변경 전후에 모은 시험 개수가 같다. 나눈 조각의 합이 전체 목록과 같다.
- [ ] `gate`가 앞 job의 실패, 취소, 예상하지 않은 건너뜀에서 실패하는 것을 시험으로 고정한다.
- [ ] 단계마다 `tools/ci_timing.py`로 다시 재고 표본 수와 함께 남긴다.
- [ ] 순서 1~5가 끝난 뒤 저장소별 중앙값과 p90을 다시 재고, 순서 6이 끝난 뒤 목표와 비교한다.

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
