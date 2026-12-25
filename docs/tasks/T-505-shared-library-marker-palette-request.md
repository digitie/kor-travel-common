# T-505 마커 색(P-01~P-16)의 정본

- 상태: READY
- 우선순위: P3
- Gate: 소유자 결정, 전후 화면 비교
- 선행: 없음

## 목표

지도 마커의 색 코드 `P-01`~`P-16`이 앱마다 다른 색으로 보인다. 어느 색을 정본으로 할지, 그 값을 어디에 둘지 소유자가 정한다. 정하기 전에는 색을 바꾸지 않는다.

## 지금 상태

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

정한 뒤에 한다.

- `packages/tokens`에 색과 글자색을 두고 `tokens.ts`로 내보낸다.
- 앱은 사본을 지우고 공용 값을 쓴다. 저장소마다 PR 하나로 다른 채택과 함께 한다.

## 범위 밖

- 마커의 모양과 크기, 색 코드를 고르는 규칙, 저장된 자료

## 수용 기준

- [ ] 소유자의 결정이 날짜와 함께 적혀 있다.
- [ ] 색의 정의가 한 곳에만 있고, 앱의 시험이 공용 값과 같은지 본다.
- [ ] 바뀌는 화면의 전후를 견주고, 글자와 바탕의 대비를 잰다.

## 검증 명령

```bash
python -B -X utf8 tools/kt_contrast.py --help
python -B -X utf8 tools/validate_plan.py
```

## evidence

- 2026-12-25: 앱 main의 색 파일을 비교했다. 화면으로 견주는 일은 NOT_RUN(결정 전)

## rollback

앱의 채택 PR을 되돌린다. 자료는 바뀌지 않는다.
