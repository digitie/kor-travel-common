# UI 패키지 외부 코드 고지

공용 UI는 GPL-3.0-or-later로 제공하며 shadcn/ui Radix 레지스트리에서 가져온 MIT 컴포넌트를 포함한다. MIT 저작권과 전문은 SHADCN_LICENSE에 보존한다. 각 소스의 Origin/Modified와 루트 shadcn-sources.json에 URL·원문 SHA256을 기록한다. 설치 의존성은 각 배포물의 고지도 적용된다.

VirtualTable의 Map 원천 커밋과 경로는 소스 Derived-From 및 PROVENANCE.md를 따른다. 지도 엔진·provider 코드는 포함하지 않는다.

## 오류 복구

`map-presentation.tsx`는 [Geo의 타일 오류 처리](https://github.com/digitie/kor-travel-geo/blob/b2d3adbf9a1ea64d66388bf097452943aabe07a2/kor-travel-geo-ui/components/vworld/CoordinateMap.tsx)를 지도 엔진과 분리했다(2026-12-16). Copyright (C) 2026 Youn-sok Choi (digitie). 이 파일은 `GPL-3.0-or-later AND GPL-3.0-only` 조건을 따른다. 전문은 [LICENSE](LICENSE)에 있다.

`map-engine.tsx`의 `isMapUsable`은 [Geo의 지도 상태 확인](https://github.com/digitie/kor-travel-geo/blob/fa8f1e7b3bed32cb0712266b2ccbb2f51b10a2f4/kor-travel-geo-ui/components/vworld/map-utils.ts)을 옮겼다(2026-12-17). Copyright (C) 2026 Youn-sok Choi (digitie). 이 파일은 `GPL-3.0-or-later AND GPL-3.0-only` 조건을 따른다. 전문은 [LICENSE](LICENSE)에 있다.

`error-recovery`는 [kor-travel-geo의 런타임 오류 분류](https://github.com/digitie/kor-travel-geo/blob/bd558ad35dc35cad87ed1a0698711fdcc19e3a98/kor-travel-geo-ui/lib/error-recovery.ts)를 바탕으로 2026-12-14에 앱별 재시도 정책과 페이지 이탈·복귀 처리를 통합했다. Copyright (C) 2026 Youn-sok Choi (digitie). 이 모듈은 원천의 `GPL-3.0-only` 조건을 유지한다. 전문은 동봉한 [LICENSE](LICENSE)에 있다.

`admin-session`·`admin-login-limit`·`admin-request`·`admin-bff`는 [kor-travel-geo의 관리 UI 인증](https://github.com/digitie/kor-travel-geo/tree/fa8f1e7b/kor-travel-geo-ui/lib)(`auth.ts`·`request-ip.ts`·`proxy.ts`)과 Map·Weather·Transport·Concierge의 같은 계보 코드를 바탕으로 2026-12-17에 주입형 서버 모듈로 통합했다. Copyright (C) 2026 Youn-sok Choi (digitie). Geo 유래 부분은 원천의 `GPL-3.0-only` 조건을 유지하며 SPDX 식별자는 `GPL-3.0-or-later AND GPL-3.0-only`다. 전문은 동봉한 [LICENSE](LICENSE)에 있다.
## 관리 부품과 UI 지표

`refresh-button`, `wizard-steps`, `issue-list`, `typed-confirm-field`, `admin-metrics`(역할 형식 오류 처리기 포함), `web-vitals-beacon`은 [kor-travel-geo UI](https://github.com/digitie/kor-travel-geo/tree/fa8f1e7b3bed32cb0712266b2ccbb2f51b10a2f4/kor-travel-geo-ui)의 관리 부품과 지표 모듈을 2026-12-17에 공용 토큰·주입형 설정으로 옮겼다. Copyright (C) 2026 Youn-sok Choi (digitie). 이 모듈들은 원천의 `GPL-3.0-only` 조건을 유지한다. 전문은 동봉한 [LICENSE](LICENSE)에 있다. `admin-roles-issue-report`는 [kor-travel-geo@dc034937](https://github.com/digitie/kor-travel-geo/tree/dc034937113e815aa71221b37afa71d4d53a3af4/kor-travel-geo-ui)의 보고기를 2026-12-18에 옮겼고 PinVi의 같은 설계(GPL-3.0-or-later)를 함께 참고해 `GPL-3.0-or-later AND GPL-3.0-only`로 배포한다.

## 공용 폼·페이지 이동·검색·차트

- `shared-fields`, `pagination-bar`, `filter-combobox`는 [kor-travel-map의 관리자 컴포넌트](https://github.com/digitie/kor-travel-map/tree/9911f3a670854cbab08d71cc58947b42dc7a4759/packages/kor-travel-map-admin/frontend/src/components)에서 이식했다. Copyright (C) 2026 digitie. `GPL-3.0-or-later` 전문은 동봉한 [LICENSE](LICENSE)에 있다.
- `chart-runtime`은 [kor-travel-weather의 차트 컴포넌트](https://github.com/digitie/kor-travel-weather/tree/49547bc36a2c96dc034d8664dc54f65c3c661e25/packages/kor-travel-weather-admin/frontend/components/evilcharts)를 바탕으로 렌더러와 이벤트·자원 관리를 분리했다. SPDX 식별자는 `GPL-3.0-or-later AND MIT`다. [EvilCharts](https://github.com/legions-developer/evilcharts)에서 유래한 부분에 대해 아래 [원문](https://github.com/digitie/kor-travel-weather/blob/49547bc36a2c96dc034d8664dc54f65c3c661e25/packages/kor-travel-weather-admin/frontend/vendor/evilcharts-LICENSE)을 보존한다.

```text
MIT License

Copyright (c) 2026 Gurbinder

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
