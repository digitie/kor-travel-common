# 통합 지도

생성물 — 수기 편집 금지. `python3 tools/collect_manifests.py --input templates/manifests --write`로 생성한다. 입력 커밋은 `consumers.pins.json`의 핀 SHA 열에 표시한다. 오프라인 예시의 선언값이다. 실제 채택 여부는 소비자 체크아웃에서 확인한다.

버전과 기준선의 빈 값은 —로 표시한다. 강제 수준은 `versions.json`에서 읽는다.

[프론트 전환 안내](standards/frontend-libraries.md) · 2026-12-30 공지한 1.18.0부터는 앱에서 내장 검사와 고정한 중앙 검사를 함께 실행한다.

| 저장소 | 앱 | tokens | ui | py | 토큰 재정의 | 잠금 파일(범위) | 대비 기준선 | UX 기준선 | 예외 일반 / OpenAPI | enforce | 핀 SHA |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `kor-travel-airport` | `backend` | — | — | — | — | `uv backend/uv.lock (backend)` | — | — | 0 / 0 | report | `2bb1111fc322843de40a35276613feb4d67bac5b` |
| `kor-travel-airport` | `frontend` | — | — | — | — | `npm frontend/package-lock.json (root)` | — | — | 0 / 0 | report | `2bb1111fc322843de40a35276613feb4d67bac5b` |
| `kor-travel-concierge` | `frontend` | — | — | — | — | `npm frontend/package-lock.json (root)`<br>`requirements backend/requirements.txt (backend)`<br>`requirements etl/requirements.txt (etl)`<br>`requirements mcp/requirements.txt (mcp)`<br>`requirements scheduler/requirements.txt (scheduler)` | — | — | 0 / 0 | report | 미등록 |
| `kor-travel-docker-manager` | `frontend` | — | — | — | — | `npm frontend/package-lock.json (root)`<br>`poetry backend/poetry.lock (backend)` | — | — | 0 / 0 | report | 미등록 |
| `kor-travel-geo` | `ui` | — | — | — | — | `npm kor-travel-geo-ui/package-lock.json (root)` | — | — | 0 / 0 | report | 미등록 |
| `kor-travel-map` | `admin` | — | — | — | — | `npm package-lock.json (packages/kor-travel-map-admin/frontend)` | — | — | 0 / 0 | report | `b7085e10d5ba6bb4567b712e076ab7ff693f1d3c`, `c494e227e010565be295de3f9670b2f7c8c20944` |
| `kor-travel-weather` | `admin` | — | — | — | — | `npm packages/kor-travel-weather-admin/frontend/package-lock.json (root)`<br>`uv uv.lock (root)` | — | — | 0 / 0 | report | `6003da995fa4b35799f9dadc406c6ba2878bfbae` |
| `pinvi` | `apps/api` | — | — | — | — | `uv apps/api/uv.lock (apps/api)` | — | — | 0 / 0 | report | 미등록 |
| `pinvi` | `apps/etl` | — | — | — | — | — | — | — | 0 / 0 | report | 미등록 |
| `pinvi` | `apps/web` | — | — | — | — | `npm package-lock.json (apps/web)` | — | — | 0 / 0 | report | 미등록 |
