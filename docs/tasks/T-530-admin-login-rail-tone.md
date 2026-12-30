# T-530 관리자 로그인의 색을 메뉴 색과 맞추기 — 완료 (2026-12-30, PR #384)

- 상태: DONE
- 우선순위: P2
- Gate: 소유자의 화면 확인, 공용 시험, 독립 리뷰 두 건
- 선행: T-511
- 외부 선행: 앱 채택

## 목표

여덟 앱의 관리자 로그인 화면이 그 앱의 관리 메뉴와 같은 색조를 쓴다. 관리 메뉴의 홈 이름과 표준 항목의 아이콘도 앱마다 같게 한다. UI·tokens·toast 1.11.1 다음 버전에 넣는다.

소유자의 말(2026-12-24): "1. pinvi admin 메뉴명과 구성이 다른 프로젝트와 다름. 일치화. 필요 시 화면도 바꿀 것. 2. 관리자 로그인 화면 색상을 메뉴색상과 톤 일치화."

소유자가 2026-12-24에 로그인은 안 2(메뉴 자리와 단추), 첫 메뉴 이름은 모든 앱에서 "홈"으로 정했다. 1.11.1을 발행한 뒤 병합한다.

## 고정 결정

- 색 값은 지금처럼 [토큰 정본](../../packages/tokens/tokens.css)의 `[data-kt-surface="rail"][data-kt-service]` 한 곳에만 둔다. 로그인용 값을 따로 만들지 않는다.
- PinVi의 일반 사용자 로그인은 바꾸지 않는다. 그 화면은 `AdminLoginPage`를 쓰지 않는다.

## 설계

`admin-shell.tsx`에 있는 `ADMIN_RAIL_TONE_CLASS`, `AdminRailService`, rail 속성을 새 파일 `admin-rail-tone.ts`로 옮긴다. 메뉴와 로그인이 이 파일을 함께 쓴다. 기존 경로의 export는 그대로 둔다.

`AdminLoginPage`는 `AdminShell`과 같은 이름의 `railService`를 받는다. 앱은 메뉴에 넘기는 값을 로그인에도 넘긴다. 넘기지 않은 앱은 화면이 그대로다.

```tsx
<AdminLoginPage brand="Pinvi Admin" railService="pinvi-admin" />
```

로그인에 바로 이어지는 첫 비밀번호 화면(`AdminFirstPasswordPage`)도 `brand`와 `railService`를 받아 같은 자리와 단추에 같은 색을 쓴다.

메뉴 색을 쓰는 곳은 두 군데다.

- 메뉴 자리: 1024px부터는 왼쪽, 그보다 좁으면 위쪽 띠다. 로그인하면 같은 자리에 메뉴가 나타난다.
- 로그인 단추

입력 칸과 오류 문구는 다른 관리 화면과 같은 밝은 면에 둔다. 화면 전체를 메뉴 색으로 칠하는 안은 로그인 뒤 밝은 본문으로 크게 바뀌어 권하지 않았다.

메뉴 쪽은 다음을 더한다.

- 첫 메뉴를 만드는 `adminHomeItem()`과 이름 상수 `ADMIN_HOME_MENU_LABEL = "홈"`. AC-5의 예에서 `대시보드`를 `홈`으로 바꾼다. 지금은 `홈` 셋, `대시보드` 둘, `운영 홈`, `관리 홈`, `결과`가 하나씩이다.
- 이름이 정해진 항목의 기본 아이콘. 앱이 아이콘을 넘기지 않으면 이것을 쓰고, `null`을 넘기면 아이콘을 두지 않는다. 여덟 앱은 지금 모든 표준 항목에 아이콘을 넘기므로 버전만 올리면 아이콘이 그대로다.

| 항목 | 기본 아이콘 | 항목 | 기본 아이콘 |
|---|---|---|---|
| 홈 | `House` | 로그·요청 타임라인 | `ListTree` |
| 운영 개요 | `LayoutDashboard` | 시스템 상태 | `ServerCog` |
| Dagster 카탈로그 | `Workflow` | 파일 관리 | `Files` |
| 실패 알림 | `Bell` | 백업 | `Archive` |
| 스케줄·센서 | `CalendarClock` | 보존 정책 | `History` |
| 수집 일정 | `CalendarRange` | 설정 | `Settings` |
| 데이터셋 신선도 | `HeartPulse` | API 점검 | `Plug` |
| 자원·실시간 지표 | `ChartNoAxesCombined` | 로그인·관리자 감사 | `ScrollText` |
| API 호출 | `Network` | 비밀번호·키 | `KeyRound` |
| | | MCP 토큰 | `Bot` |

## 구현 범위

- `admin-rail-tone.ts`, `admin-login-rail.tsx`, `AdminLoginPage`와 `AdminFirstPasswordPage`의 `railService`
- `adminHomeItem()`, `ADMIN_HOME_MENU_LABEL`, 기본 아이콘
- 색 대비 시험에 로그인에서 새로 생기는 조합 추가
- `docs/standards/admin-console.md`의 AC-5와 AC-7, `docs/standards/ui-contract.md`의 로그인 항목

## 범위 밖

앱 저장소의 변경, 새 색 값, 로그인 절차와 문구

## 예상 변경 파일

- `packages/ui/src/`의 `admin-rail-tone.ts`, `admin-shell.tsx`, `admin-login-rail.tsx`, `login-form.tsx`, `settings-accounts.tsx`, `settings-management.tsx`, `admin-menu.ts`, `admin-menu-icons.tsx`, `ops-navigation.tsx`
- `packages/ui/smoke/`의 `admin-login-browser.spec.ts`와 예제 화면
- `docs/architecture/consumers.md`, `docs/architecture/admin-accounts.md`
- `packages/ui/test/`의 `settings-accounts.test.tsx`, `admin-login.test.tsx`, `admin-menu-identity.test.tsx`, `tests/test_admin_rail.py`
- `docs/standards/admin-console.md`, `docs/standards/ui-contract.md`, `CHANGELOG.md`

## 수용 기준

- [x] 소유자가 안 하나를 고른다(안 2, 2026-12-24).
- [x] 여덟 서비스에서 글자는 4.5:1, 입력 칸의 테두리와 초점은 3:1 이상이다.
- [x] `railService`가 없는 앱의 로그인 화면은 그대로다.
- [x] 320px부터 1440px까지, 글자 200%에서 가로로 넘치지 않고 단추 높이가 44px 이상이다.
- [x] PinVi가 채택하고 390px와 1440px에서 확인한다.

## 검증 명령

```bash
python -m unittest tests.test_admin_rail
npx vitest run test/admin-login.test.tsx test/admin-menu-identity.test.tsx
```

## evidence

2026-12-24 시안을 실제 부품으로 띄워 320, 390, 768, 1024, 1440px와 글자 200%에서 가로로 넘치지 않고 단추 높이가 44px 이상인 것을 확인했다. 토큰으로 계산한 가장 낮은 대비는 다음과 같다. PinVi 채택은 NOT_RUN(1.12.0 후보가 나온 뒤 한다).

| 조합 | 가장 낮은 값 | 서비스 |
|---|---|---|
| 메뉴 자리와 단추의 글자 / 메뉴 색(평소, 올림, 누름) | 6.6 | forest |

## rollback

PR을 되돌린다. 앱은 `railService`를 빼면 전과 같다.

## 2026-12-30 후속 근거

[소비 앱 검증](../evidence/releases/common-117-consumers.md)에서 8개 로그인 화면과 서비스 미지정 화면을 확인했다. Pinvi도 서비스 전용 색을 쓴다.

## 2026-12-30 검증 범위

로그인은 8개 앱의 실제 래퍼, 첫 비밀번호는 7개 앱 페이지와 Manager 공용 예제, 서비스 생략은 공용 기본형으로 검사했다. 240개 조합에서 가로 넘침이 없었다. 320·390·768·1024·1440px에서 보통 글자와 200%를 확인했고 제출 버튼 최소 높이는 44px다. T-511의 운영 확인은 별도다.

## 2026-12-30 화면 검토와 확인

2026년 12월 30일 소유자가 로그인과 메뉴 색을 승인했다. 세 엔진에서 각각 240개 조건을 확인했다. 총 720개 조합에서 가로 넘침이 없고 제출 버튼 높이는 최소 44px였다. 첫 비밀번호의 Manager 표본은 공용 예제를 썼다. 실제 계정과 모든 권한별 조합, OS 확대는 이 범위에서 제외했다.

두 독립 검토자가 [동일한 후보](https://github.com/digitie/kor-travel-common/commit/f745bf927a872527cd76d35722805c9ed1be1fbc)에서 기능 수용 기준에 동의했다. 서비스 미지정 비교는 고정한 CSS를 사용했다. 선행 작업 T-511의 최종 검증은 별도로 추적한다.

## 2026-12-30 기본형 호환성 재검증

- Pinvi `9fc122b8`의 UI 1.11.1과 UI 1.18.0에서 로그인 모듈만 달리한 기존 Chromium 비교 자료 80쌍의 양쪽 PNG와 SHA-256을 대조했다. 같은 입력 묶음으로 양쪽 모두 서비스 미지정 `AdminLoginPage`를 다시 렌더링했다. Transport는 현재 전역 CSS를 다시 생성했고 각 앱의 양쪽에는 같은 CSS를 적용했다. 8개 앱 × 320·390·768·1024·1440px × 기본·루트 글자 32px에서 80쌍 모두 바이트가 같았다. 가로 넘침과 서비스 띠가 없고 제출 버튼은 모두 44px 이상이다. 비교 대상은 기본형 컴포넌트다.
- `packages/ui/smoke/admin-login-browser.spec.ts`에 320px에서 모의 401을 받고 1280px로 바꿔 Enter로 다시 제출하는 시험을 추가했다. 아이디와 브랜드 유지, 암호 초기화와 초점 복귀, 오류 해제와 재표시, 서비스 띠 부재를 검증했다. Chromium·Firefox에서 각 9건 통과했다.

[앱 채택과 화면 승인](../evidence/releases/common-118-consumers.md), 기능 기준 5개, 기존 두 검토를 확인했다. [선행 T-511](T-511-admin-rail-tone-identity-contrast.md)의 운영 계정 검증이 끝날 때까지 진행 중으로 둔다.

## 2026-12-30 최종 대조

앞서 승인한 로그인 화면과 서비스별 식별색을 기준으로 여덟 앱의 설정을 대조했다. 공용 로그인·메뉴·셸·세션과 지도·모달을 포함한 UI 21개 파일 274건을 확인했다. 로그인 폭과 확대·대비는 이 문서의 기존 측정 기록을 사용했다. 실제 도메인 확인은 [접속 검증](T-517-admin-port-access.md)에 기록한다.
