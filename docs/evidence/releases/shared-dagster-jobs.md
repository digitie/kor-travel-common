# Dagster 작업 정의와 실행 정책의 공용화

Geo·Pinvi Admin의 ETL·Map·Weather·Transport·Concierge가 사용하는 작업을 비교한다. 작업 이름과 입력, 의존 순서, 실행기, 재시도, 복구, 스케줄 및 센서의 등록 결과를 유지한다. 프로젝트에는 도메인 작업과 정책 값만 둔다.

여섯 소비자의 Draft PR에서 공용 구현을 검증한 뒤 1.0.0을 확정한다.
