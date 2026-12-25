# T-534 UI 1.14와 Python 1.16 다음 버전

- 상태: READY
- 우선순위: P2
- Gate: 공용 시험, 전체 브라우저 시험, 독립 리뷰 두 건
- 선행: 없음
- 외부 선행: UI 1.14.0과 Python 1.16.0의 앱 채택

## 목표

1.14.0과 1.16.0을 채택하면서 나온 할 일을 모아 다음 버전으로 낸다. 버전 번호는 만들 때 정한다. 채택을 막는 문제가 오면 그것부터 고친다.

## 고정 결정

- 이미 만든 1.14.0과 1.16.0 묶음은 다시 만들지 않는다. 고칠 것은 이 버전에 넣는다.

## 구현 범위

### 요청 번호

- [ ] `settings.tsx`: `SecretSettingsForm`과 `SettingsBoundary`의 `errorMessage`를 `ErrorText`로 그린다. 지금은 요청 번호가 문구 끝에 글로만 붙어 단추로 복사할 수 없다.
- [ ] `request-id-note.tsx`: 복사 결과의 `role="status"`가 `role="alert"` 안에 있을 때 화면 읽기 프로그램이 오류 전체를 다시 읽는지 직접 듣고 확인한다. 다시 읽으면 결과를 알리는 자리를 옮긴다. 아직 추측이다.

### 동작 이력

- [ ] 좁은 칸에서 "결과 확인 처리" 단추를 옆으로 밀지 않고 누르게 한다. 시안이 승인되면 넣는다([T-533](T-533-next-ui-py.md)에서 넘어옴).

## 범위 밖

- 앱의 코드와 배포
- T-533에 남은 배포 뒤 측정

## 예상 변경 파일

- `packages/ui/src/`: `settings.tsx`, `request-id-note.tsx`, `ops-action-history.tsx`

## 수용 기준

- [ ] 공용 설정 화면의 오류에서 요청 번호를 단추로 복사할 수 있다.
- [ ] 복사했을 때 화면 읽기 프로그램이 읽는 내용을 적는다.
- [ ] 320px과 390px에서 동작 이력의 단추가 옆으로 밀지 않아도 보이고 눌린다.

## 검증 명령

```bash
npm test --workspace packages/ui
python -B -X utf8 tools/validate_plan.py
```

## evidence

- 구현: NOT_RUN

## rollback

PR을 되돌린다.
