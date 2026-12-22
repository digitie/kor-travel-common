# T-227 뒤로 가기로 창 닫기와 지도 상세 틀

- 상태: IN_PROGRESS
- 우선순위: P1
- Gate: 공용 패키지 시험·2인 적대 리뷰·브라우저 검증·PinVi 채택
- 선행: 없음
- 외부 선행: 패키지 발행, PinVi의 시안 확인

## 배경

PinVi 지도에서 날씨나 장소 상세를 연 채 뒤로 가기를 누르면 창이 닫히지 않고 이전 페이지로 나간다. 창마다 따로 고치면 겹친 창의 순서와 방문 기록이 어긋난다. 운영 콘솔 로그 상세에는 이미 같은 목적의 처리가 따로 있었다.

## 결정

- 창 하나에 같은 주소의 방문 기록 하나를 두고, 지금 자리의 기록 수와 열린 창 수를 맞추는 처리 한 곳(`back-dismiss`)만 둔다. 로그 상세의 기존 처리(`ops-sheet-history`)는 지우고 이 훅으로 바꿨다.
- 기존 `Dialog` 사용처는 그대로 둔다. `backDismiss`를 켠 창만 기록을 더한다.
- Next App Router는 자기 것이 아닌 `popstate`에도 진행 중인 이동을 버린다. 그래서 창을 닫는 이동은 라우터에 전달하지 않고, 정리하는 동안 들어온 `pushState`는 뒤로 미룬다.
- 상세 틀은 Radix `Dialog`를 쓰지 않는다. 비모달로 열어도 패널 밖 입력칸의 Escape를 가로채 지도 검색과 부딪친다.
- 왼쪽 시작 위치와 폭은 CSS 변수로 받고 앱 이름이나 앱 패널의 폭은 두지 않는다. 차지하는 폭은 별도 콜백 없이 `ref`로 잰다.
- 상세 안의 위치 이동은 `useBackDismiss`를 한 번 더 불러 한 단계로 만든다. 상세 틀은 본문의 위치를 알지 않는다.
- 색과 여백은 정하지 않는다. PinVi 소유자가 시안을 확인하는 중이다.

## 1.8.0으로 올릴 때 고칠 곳

로그 상세의 방문 기록 표시가 `history.state.opsLogSheet`에서 `history.state.ktBack`으로 바뀌었다. 옛 표시를 읽는 시험은 실패하지 않고 늘 통과해 아무것도 확인하지 못한다.

| 앱 | 시험 | 바꿀 내용 |
|---|---|---|
| Weather | `e2e/ops-console.spec.ts`의 좁은 화면 로그 상세 | `Boolean(history.state?.opsLogSheet)`가 `false`인지 → `(history.state?.ktBack?.above ?? 0) === 0`인지 |
| Geo | `tests/e2e/ops-logs.spec.ts`의 모바일 상세 두 시험 | 위와 같다. 탭 이탈 시험은 `history.back` 대신 `history.go`를 가로채고, 한 프레임이 아니라 정리 시간(약 20ms)보다 오래 기다린다. |

앱 코드에서 달라지는 점은 다음과 같다. `useBackDismiss`를 쓰는 화면이 한 번이라도 열리면 적용된다.

- `history.pushState`와 `history.replaceState`를 감싼다. 정리하는 동안 부른 `pushState`는 정리가 끝난 뒤 실행된다.
- 창을 닫으면 약 20ms 뒤 `history.go`로 기록을 치운다. 닫은 직후 `history.state`나 뒤로 가기를 확인하는 시험은 위 조건을 기다린다.
- 창을 닫는 `popstate`는 앱과 라우터의 처리기에 가지 않는다.

## 수용 기준

- [x] 뒤로 가기는 마지막에 연 것만 닫고, 버튼·Escape·바깥 누르기로 닫아도 기록이 남지 않는다.
- [x] 앱이 닫기를 거절하면 창과 기록이 그대로다.
- [x] Next App Router와 Strict Mode에서 겹친 창, 링크 이동, 새 문서로의 이동, 새로 고침, 앞으로 가기를 시험한다.
- [x] 상세 틀의 높이, 끌기, 초점, Escape, 접근성 상태를 시험한다.
- [x] 왼쪽 시작 위치가 바뀌어도 상세의 스크롤·초점·입력이 유지되고, "상세 → 안쪽 위치" 두 단계가 X·Escape·뒤로 가기로 하나씩 닫힌다.
- [ ] 독립 적대 리뷰 두 건
- [ ] 실제 iPhone·Android 기기에서 가장자리 밀기와 끌기 확인
- [ ] 패키지 발행 후 PinVi 채택

## 검증

`npm test -w packages/ui`의 `back-dismiss`·`detail-sheet` 시험과, 배포 형태로 설치한 Next 앱에서 도는 `smoke/back-dismiss-browser.spec.ts`로 확인한다. 브라우저 시험은 Chromium 외에 `--browser=firefox`, `--browser=webkit`으로도 돌린다. Safari 계열은 스크롤 복원 시점, 새 문서로의 이동 시점, 버튼 초점이 달라 따로 확인할 가치가 있다. 글꼴에 따라 줄 폭이 달라지므로 CI와 같은 Playwright Linux 이미지에서도 돌린다. `goBack`은 절대 위치로 이동해 기록 정리와 겹치면 합쳐지므로, 정리가 끝난 뒤 부르거나 `history.back()`을 쓴다.

## 남은 한계

- 닫기를 거절해 기록을 되돌리는 동안 온 뒤로 가기는 브라우저가 버릴 수 있다. 느린 기기에서는 100ms를 넘는다. Firefox와 WebKit은 닫은 뒤 기록을 정리하는 이동이 끝나기 전에 온 뒤로 가기를 합쳐 한 번이 헛돌 수 있다. 부하가 큰 PC에서는 100ms 간격에서도 생겼다. Chromium은 0~100ms 간격을 시험한다.
- 새로 고친 직후나 새 문서에서 돌아온 직후, 스크립트가 준비되기 전에 누른 뒤로 가기 한 번은 화면이 바뀌지 않을 수 있다.
- 상세 틀에는 사라지는 효과가 없다. React Native 화면은 대상이 아니다.
- 고른 장소를 가려지지 않은 영역으로 옮기는 일은 지도를 가진 앱이 한다.
