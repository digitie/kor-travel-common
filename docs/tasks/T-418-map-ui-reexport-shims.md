# T-418 map: ui 순수 재수출 shim을 공통 경로 직접 import로 — 완료 (2026-12-30, PR #377)

- 상태: DONE
- 우선순위: P3
- Gate: 소비자 lint·type-check·단위·build
- 선행: 없음
- 소유 저장소: kor-travel-map
- 병렬: 묶음 A. 릴리스가 필요 없다

출처는 [공통화 재조사·계획(2026-11-17)](../plan/commonization-plan-2026-11-17.md)의 §3.5(K-66)·§4.8이다. 근거 위치(file:line)와 차이 분석은 그 문서가 정본이며 여기서 반복하지 않는다.

## 목표

map 관리자 프론트의 `components/ui/*` 30개 가운데 13개(68줄)는 `export … from "@kor-travel/ui/…"`뿐인 shim이다. 호출부가 공통 경로를 직접 import하게 하고 shim을 지운다. 지금 벤더한 `@kor-travel/ui`로 되고 함대 비용이 0이다.

## 고정 결정

- 동작과 화면이 바뀌지 않는다. import 경로만 바뀐다.
- 로컬 클래스를 덧붙인 wrapper(`card`·`dialog`·`input`·`badge`·`alert` 등)와 `button.tsx`·`sonner.tsx`·폼은 대상이 아니다.
- map의 ESLint 설정이 `@/components/ui/*` 경로를 요구하는 규칙이 있으면(`verify:frontend-eslint`) 그 규칙을 함께 고친다.

## 구현 범위

1. 대상 13개: `tabs-variants`·`alert-dialog`·`breadcrumb`·`checkbox`·`data-table`·`native-select-option`·`popover`·`separator`·`skeleton`·`table`·`tabs`·`textarea`·`tooltip`. 호출부 import를 각 shim이 재수출하던 **원 경로와 원 이름**으로 바꾸고 파일을 지운다. 아홉 개는 `@kor-travel/ui/<같은 이름>`이다. 경로나 이름이 다른 넷: `tabs-variants` → `@kor-travel/ui/tabs`(`tabsListVariants`), `native-select-option` → `@kor-travel/ui/native-select`(`NativeSelectOption`), `data-table` → `@kor-travel/ui/virtual-table`(`DataTable` → `VirtualTable`, `DataTableClampCell` → `VirtualTableClampCell`. 타입 `DataTableProps`·`DataTableColumnMeta`·`DataTableEmptyState`는 이름이 같다), `alert-dialog`의 `AlertDialogClose` → `AlertDialogCancel`. `@kor-travel/ui`에는 `./tabs-variants`·`./native-select-option`·`./data-table` 하위 경로가 없다.
2. `lib/utils.ts`의 `cn`을 쓰는 호출부를 `@kor-travel/ui/utils`로 바꾸고 파일을 지운다.
3. 시험·mock의 경로 갱신.

## 범위 밖

wrapper·폼·부품 채택(T-415), 패키지 버전.

## 대상 저장소·브랜치·PR·되돌리기

- 저장소 `digitie/kor-travel-map`. 이 저장소(common)의 작업이 아니다. 그 저장소의 규칙·리뷰·CI를 따른다.
- 브랜치: `docs/…` 또는 `agent/<agent>-<task>` 형식의 작업 브랜치, `origin/main`에서 분기. PR 1개.
- 되돌리기: `git revert <merge-sha>` 1회.
- 그 저장소의 backlog에는 이 task를 가리키는 포인터 한 줄만 두고 수용 기준을 복제하지 않는다.

## 예상 변경 파일

예정 경로는 존재·실행 증거가 아니다.

```text
packages/kor-travel-map-admin/frontend/src/components/ui/{13개 shim}          # 삭제
packages/kor-travel-map-admin/frontend/src/lib/utils.ts                      # 삭제
packages/kor-travel-map-admin/frontend/src/**                               # import 경로
docs/journal.md, docs/resume.md, docs/tasks.md
```

## 수용 기준

- [x] 13개 shim과 `lib/utils.ts`가 없고 `@/components/ui/<그 이름>`·`@/lib/utils` import가 0개다(grep).
- [x] `@kor-travel/ui/tabs-variants`·`@kor-travel/ui/native-select-option`·`@kor-travel/ui/data-table` import가 0개다(없는 하위 경로). 이름을 바꾼 넷의 호출부가 type-check를 통과한다.
- [x] lint·type-check·단위·`next build`·`check:dependencies`가 통과한다.
- [x] `vendor/`·`common-artifacts.json`·lock은 재수출 제거에 필요하지 않다. 통합 PR의 변경은 별도 카탈로그 채택에 따른 것이다.

## 검증 명령

```bash
# kor-travel-map/packages/kor-travel-map-admin/frontend
npm run check:dependencies && npm run lint && npm run type-check && npm test && npm run build
```

## evidence

### 2026-12-30 · 로컬 이관

- 관리자 프론트에서 UI 재수출 파일 13개와 `lib/utils.ts`를 삭제했다. 시험을 포함한 46개 파일이 공통 경로에서 직접 가져온다. 스타일을 덧붙이는 래퍼는 유지했다.
- WSL의 TypeScript 구문 트리로 상대 경로와 별칭을 확인했다. 삭제한 경로와 존재하지 않는 하위 경로 참조는 0개다. 이관 대상 모듈과 관리자 입력에서 가져오는 이름 28개를 로컬 Common 선언 파일에 대조해 `tsc --noEmit`으로 확인했다.
- Common 의존성과 로컬 UI 산출물을 연결한 별도 Vitest 설정으로 관리자 `components/ui/*.test.tsx` 시험 41건이 통과했다.
- Map의 ESLint와 React Doctor에서 삭제한 파일의 예외를 없앴다. 검사 스크립트는 앱 전체에 예외 없는 규칙을 적용한다. React Doctor 설정 검사와 의존성 회귀 시험 6건이 통과했다. ESLint 설정 검사는 구문만 확인했다.
- `NOT_RUN` 대상은 앱 자체의 의존성 검사·전체 lint·type-check·전체 단위 시험·Next.js 빌드와 PR CI다. 공용 패키지 채택과 병행 중이며 이 작업에서는 버전·벤더·잠금 파일을 수정하지 않았다. 앱 통합 검증이 남아 있다.

## rollback·release 차단 조건

- `git revert` 1회.

## 종료 (2026-12-30)

[map #1746](https://github.com/digitie/kor-travel-map/pull/1746)의 `b7085e10d5ba6bb4567b712e076ab7ff693f1d3c`로 반영했다. 앞의 로컬 이관 시점에 남았던 의존성, 전체 lint, type-check, 단위 시험, 프로덕션 빌드와 앱 CI가 통과했다. 빌드에는 Webpack과 로컬 Geist 글꼴를 사용했다. 존재하지 않는 세 하위 경로의 참조는 0건이다. 재수출 제거와 별개로 같은 PR에 [카탈로그 #376](https://github.com/digitie/kor-travel-common/pull/376) 버전 적용을 묶어 vendor·원장·잠금 파일도 갱신했다.
