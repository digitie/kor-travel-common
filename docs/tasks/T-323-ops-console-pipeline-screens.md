# T-323 운영 콘솔 화면 — 개요·Dagster 카탈로그·job·실행·실패 알림·스케줄·데이터셋 (2026-12-14, PR #178)

- 상태: DONE
- 우선순위: P1
- Gate: UI type-check·lint·react-doctor·vitest, 2인 리뷰
- 선행: T-320
- 외부 선행: 없음
- 소유 저장소: kor-travel-common
- 병렬: T-324(로그·API 호출·요청 타임라인 화면)와 파일이 겹치지 않는다(공유 파일은 barrel·CHANGELOG·원장 추가만)

설계 정본은 [공용 운영 콘솔 설계](../architecture/ops-console.md) §2.2·§2.3·§3·§4.2~§4.9·§12다. 이 파일은 §12 화면 부품 중 파이프라인 쪽 일곱 화면의 실행 범위와 수용 기준만 둔다.

## 목표

map·pinvi(P1)와 geo·transport·weather(P2)가 같은 화면을 데이터 주입만으로 채택하도록 `@kor-travel/ui/ops`에 화면 부품을 둔다.

## 고정 결정

- 조회·동작은 앱이 주입한다(스냅샷 props + `OpsActionHandlers` + href 빌더). 앱 URL·앱 이름을 넣지 않는다. href 빌더가 준 주소도 상대 경로·http(s)만 링크로 쓴다.
- 상태 라벨·tone은 `ops-status.ts` 레지스트리만 쓴다. 레지스트리에 domain이 없는 값(코드 위치 로드 상태·Dagster tick 상태)은 같은 의미의 기존 domain을 빌리고 새 domain을 만들지 않는다.
- 동작은 서버 `allowed_actions`만 그린다(tier·`disabled_reason` 그대로). `params`는 멱등 키 하나당 처음 보낸 값으로 고정한다.
- 원천 상태는 `meta.sources`로 카드·화면 단위로 내린다. 값이 없으면 "확인 불가"이고 가짜 0을 그리지 않는다.
- payload 타입은 `ops-contract-pipeline.ts`(설계 JSON의 snake_case 그대로). Python `ops.models` 정본화와 생성 파일 이전은 후속이다.

## 구현 범위

`OpsOverview`, `DagsterCatalog`(+`RunStrip`), `JobDetail`, `RunDetail`(+`StepGantt`·`FailureChain`), `FailureInbox`, `ScheduleBoard`, `DatasetFreshness`, 공용 부품(`OpsScreenAction`·`OpsActionBar`·`rollupSources`·`OpsSourceNotice`·`OpsMeter`·`OpsLink`·`opsSafeHref` 등).

## 범위 밖

자원·실시간 지표 화면(`ResourceBoard`), job op 그래프, 실시간 topic 연결(앱이 `useOpsLiveQuery`로 스냅샷을 다시 읽는다), Python 모델, 릴리스.

## 수용 기준

- [x] 화면별 vitest: 원천 확인 불가 카드만 숨김, 최근 실행 띠 순서·tone, 간트 시도 칸, 원인 사슬 순서·message 없음, 경과 1초 갱신, 이벤트 로그 오류만·step 묶음, ack memo·mute hours 매개변수, override·overdue·hold, dry-run 갱신, 안전하지 않은 href 차단.
- [x] `tsc`·eslint·react-doctor(blocking warning) 통과.
- [x] 2인 적대 리뷰와 disposition.

## 검증 명령

```bash
npx tsc -p packages/ui/tsconfig.json --noEmit
npx eslint packages/ui/src
npm run doctor --workspace packages/ui
(cd packages/ui && npx vitest run test/ops-screens-pipeline.test.tsx)
```

## evidence

PR 본문과 [journal](../journal.md).

## rollback·release 차단 조건

- 추가만 하는 변경. `git revert` 1회.
- 설계 미정 모양(개요·job 상세·실행 이벤트)은 Python 모델 정본화 때 바뀔 수 있다 — 소비자 채택 전 확정한다.

## 1.0.0 전환 확인

[공용 시험과 소비자별 적용 근거](../evidence/releases/ops-console-1.0-verification.md)에서 시험 범위와 독립 검토 결과를 확인한다.
