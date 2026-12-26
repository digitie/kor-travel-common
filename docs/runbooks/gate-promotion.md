# 앱의 검사 단계 올리기 (gate promotion)

앱의 의존성 검사를 `report`에서 `warn`, `fail`로 올리거나 되돌릴 때 읽는다. 단계의 뜻과 조건은 [versions 규칙 §3.5](../standards/versions.md)가 정본이다. 단계는 common PR에서만 바꾼다. 앱의 workflow나 정책 파일에 적지 않는다.

## 무엇이 바뀌나

`versions.json`의 `consumers.<저장소>.enforce`는 의존성 검사(`check_versions`)에만 쓰인다.

| 검사 | 단계와 상관없이 막는 것 | 단계로 정하는 것 |
|---|---|---|
| 의존성 | npm 잠금의 위반(채택 검사), 고정하지 않은 참조, 기한이 지난 예외 | Python 잠금의 위반과 `check_versions`를 바로 부르는 검사 |
| 색 대비 | 앱이 적은 글자색과 바탕색의 미달 | 없음 |
| 화면 규칙 | PR에서 새로 생긴 위반 | 없음 |

그래서 도구마다 단계를 따로 두지 않는다. 화면 규칙에서 전부터 있던 위반까지 막는 일은 [T-502](../tasks/T-502-gate-promotion-enforce-fail.md)에서 정한다.

## 1. 올려도 되는지 본다

서로 다른 커밋의 CI 실행 두 개를 고른다. 같은 커밋을 다시 돌린 것은 한 번으로 센다. 두 실행의 로그에서 아래가 모두 0이어야 한다.

| 볼 것 | 이름 |
|---|---|
| 기준보다 낮거나 높음 | `BELOW_FLOOR`, `ABOVE_MAX` |
| 막은 버전, 고정하지 않은 참조 | `BLOCKED`, `FLOATING_REF` |
| 기한이 지난 예외 | `EXEMPT_EXPIRED` |
| 읽지 못한 잠금이나 버전 | `NO_LOCK`, `NO_ENGINES` |

`NOT_RECOMMENDED`는 어느 단계에서도 막지 않으므로 보지 않는다. 앱의 잠금 파일마다 `fail`로도 돌려 본다. 앱을 고치지 않고 읽기만 한다.

```bash
python -B -X utf8 tools/check_versions.py <앱 폴더> --repo <저장소> --mode fail --no-step-summary; echo "exit=$?"
```

## 2. common PR을 만든다

- 한 단계씩, 앱 하나만 올린다. `report`에서 `fail`로 바로 가지 않는다.
- `versions.json`은 그 앱의 `enforce`와 `clean_runs`만 바꾼다.
- PR 본문에 앱, 앞뒤 단계, CI 실행 주소 둘, `fail`로 돌린 결과를 적는다.
- 리뷰어 두 명이 본다. [변경 기록](../../CHANGELOG.md)에 한 줄 적는다.

## 3. 앱에서 확인한다

앱은 자기 workflow에 적은 common 커밋의 `versions.json`을 읽는다. **common PR을 병합해도 앱이 그 커밋으로 올리기 전에는 아무것도 바뀌지 않는다.** 앱의 다음 채택 PR에서 커밋을 올리고, 새 단계로 돈 CI가 통과하는지 본다. 그 실행을 T-502에 적은 뒤 다음 단계로 간다.

## 되돌리기

올린 뒤 앱의 CI가 이 검사 때문에 막히면 common PR로 한 단계 내리고, 앱은 앞의 common 커밋으로 되돌린다. 검사를 끄거나 잠금 파일을 지워 통과시킨 것을 찾으면 `report`로 내리고 journal에 적는다.
