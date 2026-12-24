# T-530 관리자 로그인의 색을 메뉴 색과 맞추기

- 상태: IN_PROGRESS
- 우선순위: P2
- Gate: 소유자의 화면 확인, 공용 시험, 독립 리뷰 두 건
- 선행: T-511
- 외부 선행: 앱 채택

## 목표

여덟 앱의 관리자 로그인 화면이 그 앱의 관리 메뉴와 같은 색조를 쓴다. 관리 메뉴의 홈 이름과 표준 항목의 아이콘도 앱마다 같게 한다. UI·tokens·toast 1.11.1 다음 버전에 넣는다.

소유자의 말(2026-12-24): "1. pinvi admin 메뉴명과 구성이 다른 프로젝트와 다름. 일치화. 필요 시 화면도 바꿀 것. 2. 관리자 로그인 화면 색상을 메뉴색상과 톤 일치화."

지금은 시안 단계다. 소유자가 캡처를 보고 승인하기 전에는 코드를 넣지 않는다.

## 고정 결정

- 색 값은 지금처럼 [토큰 정본](../../packages/tokens/tokens.css)의 `[data-kt-surface="rail"][data-kt-service]` 한 곳에만 둔다. 로그인용 값을 따로 만들지 않는다.
- PinVi의 일반 사용자 로그인은 바꾸지 않는다. 그 화면은 `AdminLoginPage`를 쓰지 않는다.

## 설계

`admin-shell.tsx`에 있는 `ADMIN_RAIL_TONE_CLASS`, `AdminRailService`, rail 속성을 새 파일 `admin-rail-tone.ts`로 옮긴다. 메뉴와 로그인이 이 파일을 함께 쓴다. 기존 경로의 export는 그대로 둔다.

`AdminLoginPage`는 `AdminShell`과 같은 이름의 `railService`를 받는다. 앱은 메뉴에 넘기는 값을 로그인에도 넘긴다. 넘기지 않은 앱은 화면이 그대로다.

```tsx
<AdminLoginPage brand="Pinvi Admin" railService="pinvi-admin" />
```

| 안 | 모양 | 좋은 점 | 걸리는 점 |
|---|---|---|---|
| 1 | 화면 전체가 메뉴 색이고 단추는 선택된 메뉴 항목과 같은 밝은 색 | 가장 강하게 구별된다 | PC에서 넓은 어두운 면이 로그인 뒤 밝은 본문으로 바뀐다 |
| 2(추천) | PC는 왼쪽 메뉴 자리, 휴대폰은 위쪽 띠가 메뉴 색이고 단추도 메뉴 색 | 로그인 뒤 같은 자리에 메뉴가 나타난다. 입력 칸은 다른 관리 화면과 같다 | 안 1보다 색이 차지하는 면이 작다 |

승인된 안 하나만 넣는다. 고르는 속성은 만들지 않는다.

메뉴 쪽은 다음을 더한다.

- 홈 이름 상수 `ADMIN_HOME_MENU_LABEL = "홈"`. AC-5의 예에서 `대시보드`를 `홈`으로 바꾼다. 지금은 `홈` 셋, `대시보드` 둘, `운영 홈`, `관리 홈`, `결과`가 하나씩이다.
- 이름이 정해진 항목의 기본 아이콘. 앱이 아이콘을 넘기지 않으면 이것을 쓴다.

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

- `admin-rail-tone.ts`, `AdminLoginPage`의 `railService`
- `ADMIN_HOME_MENU_LABEL`과 기본 아이콘
- 색 대비 시험에 로그인에서 새로 생기는 조합 추가
- `docs/standards/admin-console.md`의 AC-5와 AC-7, `docs/standards/ui-contract.md`의 로그인 항목

## 범위 밖

앱 저장소의 변경, 새 색 값, 로그인 절차와 문구

## 예상 변경 파일

- `packages/ui/src/`의 `admin-rail-tone.ts`, `admin-shell.tsx`, `login-form.tsx`, `admin-menu.ts`, `ops-navigation.tsx`
- `packages/ui/test/`의 `admin-login.test.tsx`, `admin-menu-identity.test.tsx`, `tests/test_admin_rail.py`
- `docs/standards/admin-console.md`, `docs/standards/ui-contract.md`, `CHANGELOG.md`

## 수용 기준

- [ ] 소유자가 안 하나를 고른다.
- [ ] 여덟 서비스에서 글자는 4.5:1, 입력 칸의 테두리와 초점은 3:1 이상이다.
- [ ] `railService`가 없는 앱의 로그인 화면은 그대로다.
- [ ] 320px부터 1440px까지, 글자 200%에서 가로로 넘치지 않고 단추 높이가 44px 이상이다.
- [ ] PinVi가 채택하고 390px와 1440px에서 확인한다.

## 검증 명령

```bash
python -m unittest tests.test_admin_rail
npx vitest run test/admin-login.test.tsx test/admin-menu-identity.test.tsx
```

## evidence

2026-12-24 시안을 실제 부품으로 띄워 확인했다. 두 안 모두 320, 390, 768, 1024, 1440px와 글자 200%에서 가로로 넘치지 않았고 단추 높이는 44px 이상이었다. 토큰으로 계산한 가장 낮은 대비는 다음과 같다. 공용 시험은 NOT_RUN(코드를 아직 넣지 않았다).

| 조합 | 쓰는 안 | 가장 낮은 값 | 서비스 |
|---|---|---|---|
| 메뉴 글자 / 메뉴 색(평소, 올림, 누름) | 1, 2 | 6.6 | forest |
| 단추 글자 / 단추 | 1 | 8.0 | forest, pinvi-admin |
| 단추 글자 / 단추(올림) | 1 | 7.1 | forest |
| 오류 문구 / 메뉴 색 | 1 | 5.0 | forest |
| 초점 테두리 / 메뉴 색 | 1 | 7.8 | forest |

## rollback

PR을 되돌린다. 앱은 `railService`를 빼면 전과 같다.
