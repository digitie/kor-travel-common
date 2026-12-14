# UI 패키지 외부 코드 고지

공용 UI는 GPL-3.0-or-later로 제공하며 shadcn/ui Radix 레지스트리에서 가져온 MIT 컴포넌트를 포함한다. MIT 저작권과 전문은 SHADCN_LICENSE에 보존한다. 각 소스의 Origin/Modified와 루트 shadcn-sources.json에 URL·원문 SHA256을 기록한다. 설치 의존성은 각 배포물의 고지도 적용된다.

VirtualTable의 Map 원천 커밋과 경로는 소스 Derived-From 및 PROVENANCE.md를 따른다. 지도 엔진·provider 코드는 포함하지 않는다.

## 오류 복구

`error-recovery`는 [kor-travel-geo의 런타임 오류 분류](https://github.com/digitie/kor-travel-geo/blob/bd558ad35dc35cad87ed1a0698711fdcc19e3a98/kor-travel-geo-ui/lib/error-recovery.ts)를 바탕으로 2026-12-14에 앱별 재시도 정책과 페이지 이탈·복귀 처리를 통합했다. Copyright (C) 2026 Youn-sok Choi (digitie). 이 모듈은 원천의 `GPL-3.0-only` 조건을 유지한다. 전문은 동봉한 [LICENSE](LICENSE)에 있다.
