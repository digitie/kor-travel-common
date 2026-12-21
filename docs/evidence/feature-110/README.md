# Feature 1.10.0 적용 기록

장소 분류 149개와 저장 식별자, 마커 표시 규칙을 한 패키지에서 관리한다. 좌표별 날씨는 Weather가, 교통 시설 상태는 Transport가 제공한다.

[공용 계약](../../architecture/feature-contract.md) · [제작 기록](../releases/py-1.10.0.md) · [이전 적용 보고서](../common-286/README.md) · [화면 비교 HTML](index.html)

합성 데이터로 만든 14쌍의 화면이다. 각 이미지를 열면 원본 크기로 볼 수 있다. 배포 여부와 실제 서비스 시험 결과는 이 표에 포함하지 않는다.

## 프로젝트별 변경 범위

| 프로젝트 | 변경 |
| --- | --- |
| [Map #1707](https://github.com/digitie/kor-travel-map/pull/1707) | 교통 적재 6종과 조회 중계를 종료하고 기존 저장 장소를 보존한다. |
| [Map #1708](https://github.com/digitie/kor-travel-map/pull/1708) | 기존 가져오기 경로와 저장 키를 유지하면서 모델과 분류를 Common에서 읽는다. |
| [Weather #416](https://github.com/digitie/kor-travel-weather/pull/416) | 저장된 좌표로 날씨를 일괄 조회하고 관측 지점의 식별자와 표시 필드를 공용 계약에서 읽는다. |
| [Transport #453](https://github.com/digitie/kor-travel-transport/pull/453) | 주유소·휴게소·돌발·공항 등의 상태를 직접 제공한다. Fuel과 EV는 전용 캐시를 사용한다. |
| [Pinvi #946](https://github.com/digitie/pinvi/pull/946) | 기본 날씨와 상세를 Weather에서 조회한다. 날씨 인증 오류가 여행 조회를 막지 않게 분리했다. |
| [Pinvi #947](https://github.com/digitie/pinvi/pull/947) | 교통 검색과 상태·상세를 Transport로 연결하고 저장된 장소 식별자를 보존한다. |
| [Concierge #362](https://github.com/digitie/kor-travel-concierge/pull/362) | 조사에 쓰는 분류 사본을 없앴다. 기존 마이그레이션은 보존한다. |
| [Manager #751](https://github.com/digitie/kor-travel-docker-manager/pull/751) | Transport API 전용 캐시와 Pinvi 조회 게이트웨이의 설정·복구 경로를 추가한다. |

## Transport 관리자

충전소 검색과 충전기별 상태

| 화면 | 변경 전 | 변경 후 |
| --- | --- | --- |
| 1440 px | [변경 전](screens/transport-ev-1440-before.png) | [변경 후](screens/transport-ev-1440-after.png) |
| 390 px | [변경 전](screens/transport-ev-390-before.png) | [변경 후](screens/transport-ev-390-after.png) |

## 공개 충전소 지도

가로 화면에서 충전소 상세와 검색 결과가 없을 때의 화면

| 화면 | 변경 전 | 변경 후 |
| --- | --- | --- |
| 667 × 375 px · 상세 | [변경 전](screens/transport-public-ev-667x375-detail-before.png) | [변경 후](screens/transport-public-ev-667x375-detail-after.png) |
| 667 × 375 px · 검색 결과 없음 | [변경 전](screens/transport-public-ev-667x375-empty-before.png) | [변경 후](screens/transport-public-ev-667x375-empty-after.png) |
| 334 × 188 px · 상세 | [변경 전](screens/transport-public-ev-334x188-detail-before.png) | [변경 후](screens/transport-public-ev-334x188-detail-after.png) |
| 334 × 188 px · 검색 결과 없음 | [변경 전](screens/transport-public-ev-334x188-empty-before.png) | [변경 후](screens/transport-public-ev-334x188-empty-after.png) |

## Pinvi 웹

지도 위에서 목록과 상세 사이를 이동하는 과정

| 화면 | 변경 전 | 변경 후 |
| --- | --- | --- |
| 1440 px · 목록 | [변경 전](screens/pinvi-mobility-web-1440-before.png) | [변경 후](screens/pinvi-mobility-web-1440-after.png) |
| 1440 px · 상세 | [변경 전](screens/pinvi-mobility-web-1440-detail-before.png) | [변경 후](screens/pinvi-mobility-web-1440-detail-after.png) |
| 390 px · 목록 | [변경 전](screens/pinvi-mobility-web-390-before.png) | [변경 후](screens/pinvi-mobility-web-390-after.png) |
| 390 px · 상세 | [변경 전](screens/pinvi-mobility-web-390-detail-before.png) | [변경 후](screens/pinvi-mobility-web-390-detail-after.png) |
| 320 px · 목록 | [변경 전](screens/pinvi-mobility-web-320-before.png) | [변경 후](screens/pinvi-mobility-web-320-after.png) |
| 320 px · 상세 | [변경 전](screens/pinvi-mobility-web-320-detail-before.png) | [변경 후](screens/pinvi-mobility-web-320-detail-after.png) |

## Pinvi 모바일

모바일 컴포넌트의 목록과 상세 예시

| 화면 | 변경 전 | 변경 후 |
| --- | --- | --- |
| 390 px · 목록 | [변경 전](screens/pinvi-mobility-mobile-390-before.png) | [변경 후](screens/pinvi-mobility-mobile-390-after.png) |
| 390 px · 상세 | [변경 전](screens/pinvi-mobility-mobile-390-detail-before.png) | [변경 후](screens/pinvi-mobility-mobile-390-detail-after.png) |
