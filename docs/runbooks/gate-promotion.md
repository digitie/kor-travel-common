# 앱의 검사 단계 올리기 (gate promotion)

앱의 의존성 검사를 `report`에서 `warn`, `fail`로 올리거나 되돌릴 때 읽는다. 단계의 뜻과 조건은 [versions 규칙 §3.5](../standards/versions.md)가 정본이다. 단계는 common PR에서만 바꾼다. 앱의 workflow나 정책 파일에 적지 않는다.

## 무엇이 바뀌나

`versions.json`의 `consumers.<저장소>.enforce`는 의존성 검사에만 쓰인다.

| 검사기 | 단계와 상관없이 막는 것 | 단계가 `fail`일 때만 막는 것 |
|---|---|---|
| 채택 검사(`consumer_adoption.py`) | npm 잠금의 위반, 고정하지 않은 참조, 기한이 지난 예외, 앱이 적은 글자색과 바탕색의 대비 미달, PR에서 새로 생긴 화면 규칙 위반 | Python 잠금의 위반 |
| `check_versions.py`를 바로 부르는 검사 | 없음 | 모든 의존성 위반 |
| `policy.py`의 Python 의존성(`--strict-python-application`) | 이 검사가 찾는 위반 모두 | 없음 |

- 색 대비와 새 화면 위반은 이미 막으므로 도구마다 단계를 따로 두지 않는다. 화면 규칙에서 전부터 있던 위반까지 막는 일은 [T-502](../tasks/T-502-gate-promotion-enforce-fail.md)에서 정한다.
- **채택 검사는 `report`와 `warn`에서 통과와 실패가 같다.** `warn`은 `fail`로 가기 전에 앱이 새 common 커밋으로 도는지 확인하는 단계다. 단계는 로그의 `mode=`로 본다.

## 1. 올려도 되는지 본다

조건은 [versions 규칙 §3.5](../standards/versions.md)를 따른다. `report`에서 `warn`으로 갈 때도, `warn`에서 `fail`로 갈 때도 지금 단계로 돈 CI 실행이 두 번 이어서 깨끗해야 한다. PR의 마지막 커밋과 그 병합 커밋은 내용이 같으면 한 번으로 센다(`git rev-parse <커밋>^{tree}`로 견준다).

채택 검사의 로그에는 잠금 파일마다 한 줄이 나온다. forest는 `Common adoption`의 `dependencies` job에 있다. `policy-check`를 부르는 앱은 `policy / check` job에서 접힌 묶음 "통과: 공통 적용"을 편다.

```text
backend/uv.lock backend mode=report {'OK': 9, 'BELOW_FLOOR': 0, 'ABOVE_MAX': 0, 'NOT_RECOMMENDED': 11, …}
```

`mode=`가 없으면 앱이 고정한 common 커밋이 이 출력보다 앞선 것이다. 그때는 그 커밋의 `versions.json`에서 단계를 본다.

아래가 모두 0이어야 한다.

| 볼 것 | 이름 |
|---|---|
| 기준보다 낮거나 높음 | `BELOW_FLOOR`, `ABOVE_MAX` |
| 막은 버전, 고정하지 않은 참조 | `BLOCKED`, `FLOATING_REF` |
| 기한이 지난 예외 | `EXEMPT_EXPIRED` |
| 읽지 못한 잠금이나 버전 | `NO_LOCK`, `NO_ENGINES` |

`NOT_RECOMMENDED`는 어느 단계에서도 막지 않으므로 보지 않는다. 그다음 CI가 돈 앱 커밋을 받아, 잠금 파일이 있는 폴더마다 `fail`로 돌려 본다. common 저장소의 루트에서 실행하고 앱은 고치지 않는다.

```bash
python -B -X utf8 tools/check_versions.py <앱 폴더> --repo <저장소> --mode fail --no-step-summary; echo "exit=$?"
```

## 2. common PR을 만든다

1. 앱 하나를 한 단계만 올린다. `report`에서 `fail`로 바로 가지 않는다.
2. `versions.json`은 그 앱의 `enforce`만 바꾼다. `clean_runs`가 있으면 지운다.
3. PR 본문과 T-502의 승격 기록에 앞뒤 단계, CI 실행 주소 둘, `fail`로 돌린 결과를 적는다.
4. 리뷰어 두 명이 보고, 결과를 [리뷰 보관소](../reviews/README.md)에 남긴다. [변경 기록](../../CHANGELOG.md)에 한 줄 적는다.

## 3. 앱에서 확인한다

앱은 자기 workflow에 적은 common 커밋의 `versions.json`을 읽는다. **common PR을 병합해도 앱이 그 커밋으로 올리기 전에는 아무것도 바뀌지 않는다.**

1. 앱의 다음 채택 PR에서 common 커밋을 올린다.
2. 그 커밋으로 돈 CI의 로그에서 Python 잠금 줄이 `mode=<새 단계>`인지 본다. 통과했다는 것만으로는 알 수 없다.
3. 실행 주소를 T-502의 승격 기록에 적는다. 다음 단계의 조건은 이 실행부터 센다.

## 되돌리기

올린 뒤 앱의 CI가 이 검사 때문에 막히면 다음 순서로 한다.

1. 먼저 위반을 고칠 수 있는지 본다. 고칠 수 있으면 단계를 내리지 않는다.
2. 급하면 앱에서 common 커밋을 올린 PR을 되돌린다. 같은 PR에서 올린 패키지도 함께 되돌아간다.
3. common PR로 한 단계 내린다. 리뷰는 올릴 때와 같다.
4. 앱이 그 common 커밋으로 올린다. 앞에서 되돌린 패키지도 이때 다시 올린다.

검사를 끄거나 잠금 파일을 지워 통과시킨 것을 찾으면 `report`로 내리고 journal에 적는다.
