# [향후] GPX·SHP 등 공간 파일 입출력(I/O) 로직 공용화 검토 TODO

- **작성일**: 2026-12-20
- **상태**: Draft (향후 검토 백로그 — 사용 프로젝트 세부 조사는 착수 시 진행)

---

## 1. 배경 및 목적

여러 `python-*-api` 라이브러리와 서비스(`map`, `transport` 등)에서 트래킹 코스·등산로·경계·시설물 공간 데이터를 다루며 **GPX, SHP(ZIP 압축 포함), GeoJSON** 등의 파일 읽기/쓰기 및 검증 로직이 반복적으로 등장하고 있다.
향후 `kor-travel-common`의 공용 Python 패키지(`kortravelcommon`)에 표준 공간 파일 I/O 유틸리티를 두어 중복 구현과 보안·인코딩 편차를 줄일 수 있는지 검토한다.

---

## 2. 향후 검토할 공용화 범위 (후보)

- [ ] **GPX 읽기 / 쓰기**:
  - 트랙(`trk`/`trkseg`/`trkpt`), 루트(`rte`), 웨이포인트(`wpt`) 파싱 및 표준 좌표열/GeoJSON 변환
  - XML 보안 방어(XXE/`DOCTYPE`/`ENTITY` 차단), 고도·타임스탬프 결측 및 비정상 좌표(NaN/Inf/범위 초과) 처리
  - 필요 시 정규화된 GPX 내보내기(write)
- [ ] **SHP(Shapefile) 및 ZIP 아카이브 읽기 / 쓰기**:
  - `.shp` / `.dbf` / `.prj` / `.cpg` 세트 읽기, 한국어 인코딩(`.cpg` allowlist + CP949/EUC-KR/UTF-8 폴백) 처리
  - 좌표계(`.prj` EPSG:5179/5181/5186 등) → WGS84(`EPSG:4326`) 변환 및 변환 실패/원점`(0, 0)` 방어
  - ZIP 아카이브 안전 처리(ZIP bomb 스트리밍 바이트 상한·멤버 수 제한·경로 탐색 차단)
- [ ] **공통 출력 계약 및 의존성 경계**:
  - 공용 반환 타입(예: 경량 dataclass 또는 표준 GeoJSON Feature/LineString/Polygon/Point) 정의
  - 무거운 GIS 네이티브 의존성(`pyshp`, `pyproj`, `shapely`, `fiona`/`gdal` 등)을 기본 의존성에 강제하지 않고 **optional extra** (예: `kor-travel-common[geo]`)로 분리할지 여부 결정

---

## 3. 착수 시 진행할 단계 (이번 Draft에서는 미수행)

1. 실제 사용 중인 프로젝트(`python-*-api`, `kor-travel-map` 등)의 기존 GPX/SHP 구현 현황 및 중복 패턴 조사
2. 공통 인터페이스·에러 타입·보안 가드레일 ADR 작성
3. `kor-travel-common` 구현 및 단위 테스트(인코딩·좌표계·ZIP bomb·XXE 회귀 포함)
4. 소비 프로젝트 순차 마이그레이션
