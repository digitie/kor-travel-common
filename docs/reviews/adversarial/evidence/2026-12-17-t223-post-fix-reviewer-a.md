# 2026-12-17 T-223 post-fix Reviewer A 원본

- 관찰 commit `0353cf4da0cadde12a10d88fa178fc41c2b4d4b7`(delta `0528d9e..0353cf4`), commit object-only, reviewer-b evidence 미열람. `rail-contrast.md` 스크립트를 scratch에서 재실행해 표와 일치 확인. 전체 vitest·브라우저 실측·oxide 추출·Python은 미실행.
- Verdict: **PASS**

## 이전 finding

A-P1-01 FIXED(기본 `surface`, `### Breaking 없음`, §4.9·AC-7 등록, 시험 갱신). A-P2-01 FIXED(`data-kt-surface=rail`, `--kt-surface-page`·`--kt-control-line` 재정의로 shadcn alias 재계산, drawer 시험). A-P2-02 FIXED(`labelPlaceholder`, Map e2e 변경점 문서화). A-P2-03 FIXED(계산 기록·두 방식·NOT_RUN 표기·주석 경로). A-P2-04 FIXED(ui-contract §4.9). A-P3-01~05 FIXED. A-P3-06 FIXED(일부: 브라우저 computed style·설정 Next 스모크는 T-223 gate 미체크로 추적).

## 새 finding

- **A-P3-07** brand rail 대비가 `shadcn.css` 로드를 전제로 한다(명시 `--foreground` 등 재정의 제거). AC-7·설계 문서에 전제를 한 줄 적을 것.
- **A-P3-08** 폐기 포커스 이동이 확인창 닫힘 포커스 복귀와 경합한다(exit 애니메이션이 있으면 rAF 뒤 Radix가 트리거로 되돌리고 트리거가 사라지면 소실). `onCloseAutoFocus` 처리 또는 직렬화 권고.
- **A-P3-09** 오류 상태에서 `settings-notice` slot이 2개다. 이관 노트에 role로 좁혀 찾으라고 적거나 slot 분리.

## 회귀 없음 확인

Enter 이중 저장 없음(preventDefault·busy ref), 저장 버튼 `type=submit form`, `useId` form id, 읽기 전용 분기 hook 순서·비밀 입력 DOM 없음, notice `tabIndex=-1`, `base.scoped.css` 상호작용, 새 임의 속성 클래스, Map `랜덤 생성` 유지.

## 마무리 확인(`0353cf4..b5386b3`, 관찰 `b5386b3`)

Verdict **PASS**. A-P3-07 FIXED(AC-7·설계 문서에 shadcn.css 전제), A-P3-09 FIXED(§4.9 role로 좁혀 찾기), A-P3-08 FIXED — 성공 effect에서 즉시 포커스, 300ms 뒤 body면 재포커스, 사용자가 옮긴 포커스는 빼앗지 않음, cleanup. 남은 작은 경합: 앱이 목록을 300ms보다 늦게 갱신하면 Radix가 트리거로 돌린 뒤 트리거가 사라져 body에 남는다(결과는 status로 낭독, 비차단). 회귀 없음(effect는 client 전용, hook 순서 동일, 문서는 추가만).

## main 병합 뒤 재확인(관찰 `eada5b4`)

Verdict **PASS**. `settings.tsx` 리팩터는 마크업·`data-slot`·문구·접근성·상태 판정을 보존한다(`listState` 순서 동등, `useId` 위치만 이동). **A-P3-10**: 값이 `""`인 scope 선택지가 제출되지 않게 바뀜(비차단). vitest·react-doctor는 재실행하지 않음(작성자 보고값).
