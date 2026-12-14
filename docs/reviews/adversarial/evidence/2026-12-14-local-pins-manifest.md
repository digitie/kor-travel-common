# 복사 설치 핀 갱신 검토 기준

- 기준 `18a18a579cf9dda765c8b6240d449da07584d244`, 대상 `1e89a18907c13dbefe1f05ab52d5d2509dc0eed2`
- 검토 범위는 tools/update_frontend_artifacts.py, tests/test_update_frontend_artifacts.py, docs/evidence/releases/frontend-artifact-update.md다.
- 로컬 복사본의 이전 버전이 남으면 쓰기 전에 중단한다. 선택한 원본과 lock 핀만 동기화한다. 카탈로그·산출물·소비자 저장소는 변경 범위에서 제외한다.
- 격리 방식은 Git 객체 읽기 전용이다. 두 검토자는 코드와 시험을 독립적으로 읽고 구현자가 오프라인 시험과 Transport 격리 사본 비교를 수행한다.
