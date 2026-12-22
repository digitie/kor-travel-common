# ADR-027: 필수 검사는 버전 없는 이름 gate 하나로 한다

- 상태: accepted(소유자 2026-12-22)
- 날짜: 2026-12-22
- 근거 문서: [CI 조사](../reports/2026-12-22-ci-survey.md) §5·§7, [T-518](../tasks/T-518-ci-speed-and-uniformity.md)

## 컨텍스트

GitHub의 필수 검사는 이름으로 건다. 지금은 저장소마다 방식이 다르다. Python 버전을 바꾸거나 시험을 나누면 저장소 설정도 함께 바꿔야 하고, 순서가 어긋나면 열린 PR이 모두 막힌다. 경로에 따라 돌지 않는 workflow는 검사가 생기지 않아 필수로 걸 수도 없다. 건너뛴 필수 검사는 GitHub가 성공으로 친다.

## 결정

1. 모든 저장소의 필수 검사는 `gate` 하나다. 이름에 언어, 데이터베이스, 조각 번호를 넣지 않는다.
2. PR 검사는 `ci.yml` 하나에 모은다. `gate`는 그 안의 다른 job을 모두 `needs`로 기다리고 `if: ${{ !cancelled() }}`로 돈다. 앞 job이 실패하거나 건너뛰어져도 돌고, 실행 전체가 취소됐을 때만 돌지 않는다.
3. `gate`는 앞 job이 모두 성공했을 때만 성공한다. 건너뛴 job은 범위 판정 job `changes`가 성공했고 그 job이 필요 없다고 답했을 때만 인정한다. 실패, 취소, 이유 없는 건너뜀, 읽을 수 없는 답은 모두 실패다.
4. 배포한 뒤 손으로 돌리는 운영 시험처럼 PR과 관계없는 job만 `gate` 밖에 둔다. 무엇을 뺐는지 설정 파일에 적는다.

## `always()`를 쓰지 않는 이유

`always()`를 쓰면 새 push가 옛 실행을 취소해도 옛 `gate`가 runner를 기다린다. 새 실행은 옛 실행이 완전히 끝나야 시작하므로 그만큼 늦어진다. `!cancelled()`가 실패를 감추지 않는 것은 실제 실행으로 확인했다(2026-12-22).

| 상황 | `!cancelled()`인 gate | `always()`인 gate |
|---|---|---|
| 실행 전체가 취소됨([실행](https://github.com/digitie/kor-travel-common/actions/runs/51178547354)) | runner를 쓰지 않고 `cancelled`로 남는다 | runner를 기다렸다가 돈다 |
| `needs` 하나만 시간 초과로 취소됨([실행](https://github.com/digitie/kor-travel-common/actions/runs/51178547002)) | 돌고 실패한다 | – |
| `needs` 하나만 같은 group의 다른 job에 밀려 취소됨(같은 실행) | 돌고 실패한다 | – |

`cancelled`는 `skipped`와 달라 필수 검사를 통과시키지 않는다. Map의 집계 job도 취소된 실행 70개에서 모두 `cancelled`로 남았다.

## 대안 검토

- **job마다 필수로 걸기**: 어떤 검사가 막는지 설정에서 보이지만 job을 나누거나 이름을 바꿀 때마다 설정을 고쳐야 한다.
- **다른 workflow를 기다리는 집계**: workflow를 합치지 않아도 되지만 기다리는 동안 runner를 잡고, 기다릴 이름과 경로 목록을 두 곳에 적어야 한다.
- **GitHub의 workflow 필수 지정**: 조직 단위 기능이라 개인 계정 저장소에서 쓸 수 있는지 확인하지 못했다.

## 결과

- 시험을 나누거나 Python을 올려도 저장소 설정은 그대로다.
- `gate`의 판정이 틀리면 실패가 통과로 보인다. 그래서 판정은 common의 스크립트 하나로 하고 모든 경우를 시험으로 고정한다. `needs`에서 빠진 job이 있으면 정책 검사가 실패한다.
- 이름을 되돌리려면 모든 저장소의 설정과 열린 PR을 다시 맞춰야 한다.

## 후속·적용 위치

[CI 규약](../standards/ci-deploy.md) §4.2, [branch protection](../runbooks/branch-protection.md). 옮기는 순서와 되돌리는 순서는 [CI 조사 §6](../reports/2026-12-22-ci-survey.md#필수-검사를-gate로-바꾸는-순서)에 있다. 저장소 설정은 유지자가 바꾼다.
