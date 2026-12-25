# `@kor-travel/tokens`

`kor-travel-common`의 공용 디자인 토큰 패키지다. 토큰 값의 정본은 `tokens.css`이며, `dist/`의 JSON·TypeScript·Tailwind preset은 `npm run build`로 생성한다.

Tailwind v4 앱은 다음 순서로 CSS를 가져온다.

```css
@import "tailwindcss";
@import "@kor-travel/tokens/theme.css";
@import "@kor-travel/tokens/shadcn.css";
@import "@kor-travel/tokens/base.css";
```

다크 모드는 앱이 `dark-class.css` 또는 `dark-media.css` 중 하나를 선택한다. 여러 표면을 한 앱에서 섞을 때는 `data-kt-surface`를 같은 요소에 두고 `shadcn.css`의 스코프 파생 alias가 프로필 semantic 값을 다시 참조하게 한다. `--chart-1..5`는 common이 선언하지 않는 앱 소유 슬롯이므로 shadcn을 사용하는 앱이 `:root`·`.dark` 또는 같은 `data-kt-surface` 스코프에서 직접 선언한다. 레거시 map·weather·geo 어휘가 필요한 이관 앱은 선택적으로 `@kor-travel/tokens/aliases/map-vocabulary.css`를 import한다. 이 파일은 shadcn 이름을 중복 선언하지 않고 패키지의 `shadcn.css`를 내부 import한다. weather 값 재현 예제와 앱 전용 `--space-*` 간격은 `examples/`에 있으며 npm 배포 대상이 아니다.

이 패키지는 GPL-3.0-or-later로 배포되며 폰트 파일이나 폰트 로더를 포함하지 않는다. 저작권·서드파티 고지는 동봉 문서를 따른다.

## 지도 마커

`tokens.css`의 `--kt-map-*` 치수를 생성하면 `tokens.map`의 각 `$value`에 숫자와 단위(`px`)가 들어간다. 지도에서는 같은 버전의 `@kor-travel/ui/map-markers`에서 `MAP_MARKERS`를 가져온다. 장소와 교통은 각각 `placeSize`·`placeIconSize`, `transportSize`·`transportIconSize`를 쓴다. 묶음은 `clusterSize` 지름의 원을 좌표 중앙에 두고 같은 거리인 `clusterRadius`와 `clusterMaxZoom`을 합침 설정에 넘긴다.

마커 색은 `--kt-marker-p-01`~`--kt-marker-p-16`이고, 그 위에 얹는 글자색은 뒤에 `-label`을 붙인다. 다크 모드에서도 같다. 코드에서는 같은 진입점의 `MARKER_PALETTE["P-01"]`에서 `hex`, `labelColor`, `name`을 읽는다. 저장하는 값은 색 번호뿐이다.

원 안에는 `clusterBubbleText(count, unit)`와 그 결과에 대한 `clusterBubbleFontSize(text)`를 쓰고, 접근성 이름에는 `clusterCountLabel(count, unit)`으로 정확한 수를 전한다. 단위 기본값은 ‘곳’이다. 서버 집계를 다시 합칠 때는 각 집계의 실제 개수를 합산한다. 클릭하면 `clusterFlyZoom(currentZoom, expansionZoom)`이 반환하는 줌으로 이동한다. 가격·색 번호를 고르는 규칙·집계 기준·지도 이동은 소비자가 관리한다.
