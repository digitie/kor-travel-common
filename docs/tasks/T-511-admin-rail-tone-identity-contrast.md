# T-511 관리 메뉴의 서비스별 색과 대비 — 완료 (2026-12-30, PR #384)

- 상태: DONE
- 우선순위: P3
- Gate: 공용 패키지 시험·2인 적대 리뷰·소비자 빌드·브라우저 검증
- 선행: 없음
- 외부 선행: 소비자별 패키지 고정과 운영 검증

## 2026-12-20 통합 후보 #272

토큰과 AdminShell에서 7개 서비스 색을 별도로 정의했다. 데스크톱과 모바일 서랍에 같은 프로필을 쓰며, 마커와 범례는 의미 색을 보존한다. 7개 앱의 폭 390px·1440px 비교 화면을 확인했다.

[소비자별 조사와 적용 기준](../plan/admin-adoption-272.md)을 따른다. 검증은 루트에서 `npm run build`, `npm run lint`, `npm run doctor` 및 해당 패키지 시험으로 진행한다. 실배포와 계정별 검증 전에는 완료로 옮기지 않는다. 아래 초기 조사와 제안은 구현 전 기록이다.

## 배경

`AdminShell`의 `railTone="brand"`([공용 관리 설정](../architecture/shared-admin-settings.md), [AC-7](../standards/admin-console.md))는 앱이 `--kt-rail-*`를 비워 두면 `--kt-brand`의 **hue만** 가져와 어두운 rail을 만든다(`packages/ui/src/admin-shell.tsx`: `--kt-rail-bg` 기본 `oklch(from var(--kt-brand) 0.29 calc(c*0.6) h)`). rail 안 위험 색은 어두운 면 전제로 고정한다(`--kt-destructive: oklch(0.82 0.11 25)`).

## 원인(관측)

1. PinVi #916이 `railTone="brand"`를 켰다. PinVi는 `--kt-rail-*`를 비워 두어 cta(hue≈18.5)에서 rail이 파생됐다.
2. Manager Ember(hue≈41)도 같은 파생을 거친다. 밝기 0.29·채도 0.6배로 누르면 두 hue는 사실상 같은 **어두운 적갈색**이 된다 → 따뜻한 색 앱끼리 정체성을 잃는다.
3. PinVi #922는 `--kt-rail-*`를 d64c3fe1 시점 값(흰 면, cta 색 선택 표시)으로 명시해 고쳤다. 이 결과 PinVi rail은 AC-7의 "rail은 어두운 면" MUST와 어긋나는 **소유자 지시 예외**다.

## 문제 A — hue만 쓰는 파생이 따뜻한 hue를 하나로 접는다

제안(구현 PR에서 하나를 고르고 근거를 남긴다):

- **A1 파생 확장**: hue 외에 앱 채도·밝기 오프셋(예: `--kt-rail-l`·`--kt-rail-c-scale` 입력, 또는 `c` 비례 대신 원 채도를 일부 보존)을 쓴다.
- **A2 최소 지각 거리 검사**: 앱 팔레트 레지스트리(등록된 각 앱의 `--kt-brand`)에서 파생 rail 값을 계산해 모든 앱 쌍의 OKLCH ΔE(ΔEOK)가 임계값(초안 ≥0.08, 구현 PR에서 시각 확인으로 확정) 이상인지 시험한다. 미달 쌍은 명시 토큰을 요구한다.
- **A3 명시 토큰 요구**: `railTone="brand"`를 켜는 앱은 `--kt-rail-*` 전체를 명시한다(파생은 fallback·예제용으로만).

권고 초안: A2(검사) + 미달 시 A3. 파생 공식 변경(A1)은 기존 채택 앱 rail이 바뀌므로 CHANGELOG에 시각 변경으로 적는다.

## 문제 B — rail 위험 색이 어두운 면에 고정

흰 rail 위에서 고정 `--kt-destructive`(oklch 0.82) 대비는 **1.85:1**로 AA 실패다. 제안:

- 새 입력 `--kt-rail-destructive`, `--kt-rail-destructive-foreground`, `--kt-rail-destructive-hover`, `--kt-rail-destructive-active`(기본값은 현행 어두운 면 값 유지 → Breaking 없음).
- 시험: 각 rail tone·각 등록 앱 값에 대해 텍스트 ≥4.5:1, UI 요소(아이콘·테두리·포커스) ≥3:1.

## 문제 C — 밝은 rail과 AC-7 MUST의 충돌

AC-7은 "rail은 어두운 면"을 MUST로 둔다. PinVi 흰 rail은 소유자 지시 예외라 문서에 근거가 없다. 표준 문구 제안:

- 허용 tone: **어두운 면(기본)**. **밝은 면은** 앱이 `--kt-rail-*` 전체(+문제 B의 destructive 입력)를 명시하고 아래 대비 시험을 통과할 때만 허용.
- 예외 기록: 앱 저장소 ADR 또는 채택 PR에 "소유자 결정·날짜·근거"를 남기고 common [admin-console](../standards/admin-console.md) AC-7 예외 표에 한 줄 등록.
- 어느 tone이든 대비를 강제하는 시험(아래)을 둔다 — "어두운 면" 문구는 대비 요구로 바꾸는 것을 검토한다.

## 시험 계획

1. **대비 단위 시험**: 토큰 쌍별(`rail-bg`↔`rail-fg`·`muted`·`active-fg`·`destructive`·`focus`·`border`·`disabled`) WCAG 대비. 기존 대비 검사기(T-103) 재사용.
2. **시각 회귀/e2e 예**: 어두운 rail(Map 기본 파생), 밝은 rail(PinVi 명시 토큰), 따뜻한 hue 두 앱(PinVi·Manager) 나란히 스크린샷 예제.
3. **lint 검사**: `railTone="brand"`를 쓰는 앱은 (a) 파생에 의존하되 A2 거리 검사를 통과하는 hue 대역이거나 (b) 명시 토큰을 둔다. 소비자 매니페스트 validator(T-011) 또는 별도 도구에 붙인다.

## 앱별 적용(S)

| 앱 | 오늘 상태 | 작업 |
|---|---|---|
| PinVi | `railTone="brand"` + `--kt-rail-*` 명시(흰 면, #922 `0a35a2bd`) | 예외 등록 + destructive 입력 추가 — S |
| Manager | 감사 필요(Ember hue≈41, 파생이면 PinVi 이전 값과 충돌) | 감사 후 명시 또는 파생 확장 — S |
| Map | 감사 필요 | S |
| geo | 감사 필요 | S |
| weather | 감사 필요 | S |
| transport | 감사 필요 | S |
| concierge | 감사 필요(어두운 rail의 원형) | S |

"감사 필요"는 각 저장소 `origin/main`에서 `railTone`·`--kt-rail-` 사용을 읽어 채운다(이 문서 작성 시 미조사).

## 수용 기준

- [x] 문제 A의 방식 결정과 구현(+필요 시 CHANGELOG 시각 변경 기록)
- [x] `--kt-rail-destructive*` 입력과 대비 시험
- [x] AC-7 문구 갱신·예외 표(PinVi 첫 행)
- [x] lint 검사와 7개 앱 감사 결과
- [x] 두 리뷰어 리뷰(코드 PR)

## 2026-12-30 후속 근거

[소비 앱 검증](../evidence/releases/common-117-consumers.md)에서 여덟 앱의 메뉴와 서랍을 비교했다. Geo·Pinvi의 위험 색 연결과 공용 본문 버튼의 대비를 고쳤다. AC-7의 Forest와 Pinvi 채택 기록을 갱신했다. 수정된 앱의 최종 CI와 운영 확인은 별도다.

## 2026-12-30 화면 검토와 확인

8개 앱이 JSX에서 상수로 프로필을 넘긴다. 문자열만 받던 검사는 올바른 셸 8개를 모두 거부했다. 수정 뒤에는 모두 통과했고, 같은 파일에 다른 서비스 이름을 전달한 8건은 해당 줄에서 거부했다. [검사기와 회귀](https://github.com/digitie/kor-travel-common/pull/377)에서 상수를 판독한다. 28개 조합에서 서비스 색의 지각 거리 최솟값은 0.08141이다. 색과 경계, 위험 동작과 키보드 초점을 실제 CSS에서 대조했다. 최종 앱별 패키지 고정과 운영 계정별 확인은 별도다.

## 2026-12-30 검사기 재검토

두 독립 검토자가 [수정본](https://github.com/digitie/kor-travel-common/commit/a28cc506a9f5262a352321bd168b9a80dd20b93f)을 승인했다. 별칭으로 추가한 셸과 변경 가능한 프로필, 구조 분해와 선택식으로 참조한 셸을 회귀 시험에 넣었다. 도구 118건과 대비 시험 4건이 통과했다. 실제 앱의 올바른 프로필 8개를 모두 수용하고 잘못된 대조군 8개를 모두 거절했다. 검사 범위는 기록된 정적 표현이다. 실행 시점에 결정되는 임의의 자바스크립트 식을 분석하지 않는다. 운영 계정별 확인은 남아 있다.

## 2026-12-30 패치 전 회귀

[8개 앱의 패키지 채택과 병합](../evidence/releases/common-118-consumers.md)을 확인했다. 로그인·메뉴 색에 대한 소유자 승인은 유효하다. Ubuntu-26.04 WSL2 ext4의 `ed28d2e`에서 네트워크를 분리해 다음을 확인했다.

- `node tools/check_admin_rail.mjs <서비스> <셸.tsx>`로 Geo·Map·Weather·Transport·Forest·Concierge·Pinvi·Manager의 실제 셸 8개를 수용했다. 같은 파일의 임시 사본에서 서비스만 다른 유효한 이름으로 바꾼 8개는 해당 프로필 오류로 거절했다. `tests/consumer-checks.test.mjs` 17건과 `tests/test_admin_rail.py` 4건도 통과했다.
- 기존 3개 엔진 측정표의 대비 5,520행에서 최솟값과 미달 건수를 다시 계산했다. 글자 최저 4.7393:1, 비문자 최저 3.1775:1이며 기준 미달은 0행이다. 상태 단언 2,616개도 실패가 없다. 당시 입력 56개 중 Transport의 전역 CSS 1개가 달라졌다. T-530의 로그인 기본형 비교에는 변경된 CSS를 반영했다. 모든 대비 상태를 새로 측정한 범위는 아니다.
- `packages/ui/test/admin-menu-identity.test.tsx`에서 관리자 → 조회자 → 형식 오류 → 빈 역할 → 관리자 순으로 바꿨다. 열린 서랍과 데스크톱 메뉴가 같은 서비스 색을 유지하면서 권한 표시와 보안 링크를 갱신했다. 이 시험은 앱이 역할에 따라 링크를 공급하는 예제를 쓴다.

실배포 후 앱별 계정과 권한에 따른 표시 확인이 남아 있어 진행 중이다. iPhone은 범위에서 제외하고 7일 관측은 별도 후속으로 둔다.

## 2026-12-30 최종 대조

여덟 소비 앱의 셸 입력을 공용 메뉴 검사기로 확인했다. 위험 동작은 별도 색을 유지하고 Pinvi의 밝은 셸은 승인한 예외를 적용한다. 공용 메뉴·셸 단위 시험, Geo 셸 두 엔진과 Pinvi 관리자 버튼 상태 시험을 통과했다. 대비 수치는 앞선 검증 기록을 참조한다.
