# kor-travel-common 파이썬 배포본의 서드파티 고지

이 배포본의 자체 소스에는 동봉한 LICENSE와 NOTICE가 적용된다.
저장소의 Geo 설정 템플릿과 프런트엔드 패키지는 파이썬 배포 범위에서 제외된다.

선택 의존성은 설치 시 별도 패키지로 받으며 wheel과 sdist에 그 원본을 포함하지 않는다.
런타임 선택 항목은 SQLAlchemy, httpx, python-vworld-api, Dagster, dagster-postgres,
dagster-webserver, dagster-graphql, prometheus-client, FastAPI, Pydantic, grpcio,
grpcio-health-checking, protobuf다. 개발·빌드에는 pytest, Ruff, asyncpg, Hatchling을 사용한다.
정확한 설치 조건은 배포 메타데이터와 pyproject.toml을 따른다.
이 의존성을 함께 재배포할 때는 각 설치본의 라이선스와 고지를 보존한다.
