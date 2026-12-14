# kor-travel-common 파이썬 배포본의 서드파티 고지

이 배포본의 자체 소스에는 동봉한 LICENSE와 NOTICE가 적용된다.
저장소의 Geo 설정 템플릿과 프런트엔드 패키지는 파이썬 배포 범위에서 제외된다.

선택 의존성은 설치 시 별도 패키지로 받으며 wheel과 sdist에 그 원본을 포함하지 않는다.
런타임 선택 항목은 SQLAlchemy, httpx, python-vworld-api, Dagster, dagster-postgres,
dagster-webserver, dagster-graphql, prometheus-client, FastAPI, Pydantic, grpcio,
grpcio-health-checking, protobuf다. 개발·빌드에는 pytest, Ruff, asyncpg, Hatchling을 사용한다.
정확한 설치 조건은 배포 메타데이터와 pyproject.toml을 따른다.
이 의존성을 함께 재배포할 때는 각 설치본의 라이선스와 고지를 보존한다.

## Dagster 작업 등록·실행 판정·종료 관측

- dagster_active.py, dagster_jobs.py, dagster_monitoring.py에는 kor-travel-geo@bd558ad3의 GPL-3.0-only 조건을 유지한다. 종료 관측에는 kor-travel-transport@25415235의 Geo 기반 수정도 포함한다.
- dagster_jobs.py의 작업 태그와 해석 처리는 kor-travel-weather@49547bc3과 kor-travel-transport@25415235에서 가져왔다.
- dagster_deadline.py와 해당 시험은 kor-travel-map@9911f3a6, kor-travel-weather@49547bc3, kor-travel-transport@25415235의 실행 시간·복구 처리에서 공통 부분을 가져왔다.
- dagster_active.py, dagster_deadline.py 및 실행 시간 시험에 반영한 kor-travel-concierge@857a7704의 원문 고지는 다음과 같다.

MIT License

Copyright (c) 2026 kor-travel-concierge contributors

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
