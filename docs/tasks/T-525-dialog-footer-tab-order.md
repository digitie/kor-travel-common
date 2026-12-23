# T-525 휴대전화 창 아래 버튼의 화면 순서와 키보드 순서 맞추기

- 상태: READY
- 우선순위: P3
- Gate: UI 단위 시험, 브라우저 시험, 화면 캡처 확인
- 선행: 없음

## 배경

`DialogFooter`와 `AlertDialogFooter`는 좁은 화면에서 버튼을 거꾸로 쌓는다(`flex-col-reverse`). "저장"이 위에 보이지만 Tab은 "취소"로 먼저 간다. 넓은 화면은 두 순서가 같다.

## 범위

- `packages/ui/src/dialog.tsx`와 `packages/ui/src/alert-dialog.tsx`에서 고친다. 창마다 따로 고치지 않는다.
- 두 부품을 쓰는 공용 창과 앱의 창이 함께 바뀐다. 버튼이 셋 이상인 창과 `showCloseButton`을 쓰는 창도 확인한다.
- 좁은 화면에서 어느 버튼을 위에 둘지는 바꾸기 전후의 캡처로 소유자에게 확인한다.

## 수용 기준

- [ ] 320px, 390px, 1280px에서 보이는 순서와 Tab 순서가 같다.
- [ ] 창을 열 때의 첫 초점과 닫을 때의 초점 복귀가 그대로다.
- [ ] 앱에서 고칠 시험이 있으면 CHANGELOG에 적는다.
