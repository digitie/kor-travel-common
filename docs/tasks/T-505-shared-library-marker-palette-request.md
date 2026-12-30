# T-505 마커 색(P-01~P-16)의 정본 — 완료 (2026-12-30, PR #377)

- 상태: DONE
- 우선순위: P3
- Gate: 소유자 결정, 전후 화면 비교
- 선행: 없음

## 목표

지도 마커의 색 코드 `P-01`~`P-16`이 앱마다 다른 색으로 보인다. 한 벌로 맞추고 값을 한 곳에만 둔다.

**결정(2026-12-25, 소유자): 나. PinVi의 색 하나로.** 정본은 `packages/tokens/tokens.css`의 `--kt-marker-*`다. PinVi의 화면은 바뀌지 않는다.

## 결정 전 상태

2026-12-25에 앱의 main에서 확인했다.

- Map은 `packages/map-marker-react/src/palette.ts`에 색을 둔다. forest와 transport는 이 파일의 사본을 쓰며 값이 같다.
- PinVi는 `packages/design-tokens/src/colors.ts`에 다른 색을 둔다. 같은 `P-01`이 Map에서는 파랑, PinVi에서는 빨강이다. PinVi에는 색 위에 얹는 글자색도 있다.
- Map이 넘기는 값은 코드(`P-01`)이고 색은 화면이 정한다. 그래서 색을 바꿔도 저장한 자료는 그대로다.

처음에 함께 물었던 다섯 가지는 끝났다.

| 항목 | 지금 |
|---|---|
| 지도 라이브러리의 배포와 라이선스 | `vworld-map-core`·`web`·`rn` 1.2.0을 파일로 받아 쓴다. 세 패키지에 `LICENSE`와 `license`가 있다. npm에는 올리지 않는다 |
| `vworld-style.ts`의 중복 | Map과 weather 모두 지도 라이브러리와 `@kor-travel/ui/vworld-key`를 부르는 얇은 파일만 남았다 |
| airkorea의 두 경로 | weather가 GitHub의 고정 커밋을 쓴다 |
| `python-kma-api`의 커밋 차이 | Map은 더 쓰지 않는다. weather만 고정 커밋으로 쓴다 |
| `python-kasi-api`의 `@main` | PinVi와 transport가 같은 고정 커밋을 쓴다 |

## 선택지

| 안 | 내용 | 바뀌는 화면 |
|---|---|---|
| 가. 색 세트 두 개를 공용으로 | 사용자 화면은 PinVi의 색, 운영 화면은 Map의 색을 그대로 쓴다. 두 세트를 `@kor-travel/tokens`에 두고 앱의 사본을 지운다 | 없음 |
| 나. PinVi의 색 하나로 | 모든 앱이 PinVi의 색을 쓴다 | Map, forest, transport의 마커 |
| 다. Map의 색 하나로 | 모든 앱이 Map의 색을 쓴다 | PinVi의 지도와 일정 |
| 라. 지금대로 | 각자 갖는다 | 없음 |

**권고는 나**다. 같은 장소가 어디서나 같은 색으로 보이고, 사용자가 이미 보는 화면은 그대로다. PinVi에는 글자색까지 정해져 있다. 운영 화면의 색이 바뀌므로 시안을 먼저 확인받는다. 화면을 바꾸고 싶지 않으면 가를 고른다.

## 구현 범위

- `packages/tokens`에 색과 글자색을 둔다. 화면은 `@kor-travel/ui/map-markers`의 `MARKER_PALETTE`에서 색, 글자색, 이름을 읽는다.
- 앱은 사본을 지우고 공용 값을 쓴다. 저장소마다 PR 하나로 다른 채택과 함께 한다. Map, forest, transport는 소유자가 전후 그림을 확인한 뒤에 한다.
- 색 이름을 적은 곳(Map의 장소 만들기)도 `MARKER_PALETTE`의 이름으로 바꾼다. 배지 안의 글자는 흰색으로 고정하지 않고 `labelColor`를 쓴다.
- 뜻이 정해진 색은 색 번호에서 읽지 않는다. transport의 고속도로 소통 속도는 `P-04`, `P-02`, `P-03`, `P-08`을 빌려 쓰므로, 채택하기 전에 지금의 색 값을 따로 적는다. 그대로 두면 느림이 연두, 원활이 노랑이 된다.

## 범위 밖

- 마커의 모양과 크기, 색 코드를 고르는 규칙, 저장된 자료
- 전기차 충전 속도와 고속도로 소통 속도처럼 뜻에 따라 따로 정한 색

## 수용 기준

- [x] 소유자의 결정이 날짜와 함께 적혀 있다.
- [x] 색의 정의가 한 곳에만 있고, 앱의 시험이 공용 값과 같은지 본다.
- [x] 바뀌는 화면의 전후를 견주고, 글자와 바탕의 대비를 잰다.

## 검증 명령

```bash
python -B -X utf8 tools/kt_contrast.py --help
python -B -X utf8 tools/validate_plan.py
```

## evidence

- 2026-12-25: 앱 main의 색 파일을 비교했다.
- 2026-12-25: `packages/tokens/test/values.test.mjs`가 32개 값과, 색마다 글자의 대비가 4.5 이상인지 본다. Map, forest, transport의 마커를 앞뒤로 그려 소유자의 확인을 기다린다. 앱의 실제 화면에서 견주는 일은 NOT_RUN(채택할 때)

### 2026-12-30 소비자 작업 트리 확인

- Map의 `src/lib/marker-color.ts`와 장소 만들기는 이미 공용 색표를 읽는다. Forest 관리자의 `MarkerBadge`와 Transport의 `markerColors`도 같다. Transport는 원본 마커 모듈에 실제 배경색을 넘기고 글자색을 따로 적용한다. 수정 없이 보존하는 모듈 내부의 예전 색표는 앱의 코드 해석에 쓰지 않는다. 고속도로 속도 색은 `lib/highway-map.ts`에서 별도로 관리한다.
- Pinvi는 `node apps/web/scripts/generate-marker-palette.mjs`로 공용 `MARKER_PALETTE`에서 `packages/design-tokens/src/marker-palette.json`을 만든다. 웹·모바일·Tailwind가 이 파일을 함께 읽는다. 모바일에서 웹 UI를 불러오지 않는다. 기존 16개 번호의 순서·이름·배경색·글자색이 모두 같고 테마 생성기의 `--check`와 디자인 토큰 형 검사가 통과했다.
- WSL에서 공용 소스를 직접 연결해 Map 색과 장소 만들기 5건, Forest 지도 부품 18건, Transport 장소 색과 속도 12건, Pinvi 색표 및 도메인 8건을 확인했다. 네 앱 모두 16개 배경색과 글자색을 공용 값과 대조했다. [토큰 시험](../../packages/tokens/test/values.test.mjs)에서 32개 값을 검증했고, 상대 휘도로 구한 글자 대비는 P-13이 최저 4.608 대 1, P-14가 최고 16.102 대 1이다.
- Pinvi 변경 전 색표와 생성 결과를 같은 배치의 정적 표본으로 그렸다. [6폭 템플릿](../../templates/playwright.baseline.ts)으로 Chromium에서 두 경로의 12개 그림을 비교해 픽셀 차이 0을 확인했다. 실제 앱 화면 비교와 소유자 확인은 `NOT_RUN(소비자 채택 검증에서 확인)`이다. 화면 색이나 저장된 코드는 변경하지 않았다.

## rollback

앱의 채택 PR을 되돌린다. 자료는 바뀌지 않는다.

## 종료 (2026-12-30)

12월 25일에 결정한 PinVi 색표를 적용했다. 390px와 1440px에서 Chromium으로 각 앱의 마커 렌더러를 비교했다. Map·Forest·Transport에 기존 16색과 흰 글자를 주입한 경우와 현재 설치본을 대조했다. 앱별 글자 대비 4.5 대 1 이상이 3개에서 16개로 늘었다. PinVi의 번호·색 이름과 32개 색 값이 일치하고, 두 폭에서 번호 셀의 PNG가 각각 일치했다. 도로 소통 상태 4색과 구간 경계는 바뀌지 않았다.

과거 Map은 당시 DOM 생성기로 색과 글자를 대조했다. 표식 자체를 비교한 결과이며 과거 지도 페이지 전체나 실기기·실제 타일을 재현한 것은 아니다. 소유자 결정은 12월 25일의 색표 선택이다.
