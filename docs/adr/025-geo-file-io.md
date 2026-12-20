# ADR-025: 공간 파일은 WGS84 FeatureCollection으로 교환한다

- 상태: proposed
- 날짜: 2026-12-20
- 근거 문서: [#278 조사 계획](../plan/2026-12-20-future-geo-file-io-todo.md)

## 컨텍스트

KOMOUNT(`python-krmount-api@34b80db`, `src/krmount/gpx.py`)와 두루누비(`python-visitkorea-api@4223b02`, `src/visitkorea/durunubi.py`)가 트랙을 읽는다. Map(`0127060`, `provider_fetchers.py`의 `_gpx_segments`)은 구간 단위 좌표를 소비한다. KNPS(`7907370`, `geometry.py`·`place_shp.py`)와 산림청(`f3b53a1`, `spatial.py`)에는 압축 해제·한글 디코딩·투영 변환이 반복된다.

## 결정

`kortravelcommon.geoio`는 바이트와 경도·위도 순서의 GeoJSON dict를 교환한다. 오류는 `GeoIOError(ValueError)`로 변환하고 선택 패키지가 없으면 `ImportError`를 낸다. XML DTD·엔티티, 범위 밖 좌표, 불명확한 레이어·CRS를 거부한다. ZIP은 파일을 생성하지 않고 멤버 수와 누적 해제량을 제한한다. 요청·다운로드 한도, 여러 파일의 선택, 출처·ID·도메인 모델은 소비자가 소유한다.

## 대안 검토

단일 좌표열은 구간 사이에 가짜 연결을 만든다. GDAL을 기본 설치하면 GeoJSON만 사용하는 앱에도 네이티브 설치가 필요하다. 표준 라이브러리로 GeoJSON을 처리하고 XML 방어와 SHP 처리는 선택 extra로 격리한다.

## 결과

한 파일에 잘못된 지오메트리가 있으면 전체를 거부한다. 원본 보존이 필요한 서비스는 원본 바이트를 별도 관리한다. 이 계약은 XML 확장, 속성 스키마, 폴리곤 위상이나 측량 정확도를 보증하지 않는다.

## 후속·적용 위치

[Python 사용법과 이관 절차](../../packages/py/kor-travel-common/README.md#공간-파일-이관)를 따른다. 소비자 변경과 배포는 별도 검토한다.
