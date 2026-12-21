# T-514 Feature와 장소 분류 공용화

- 상태: IN_PROGRESS
- 우선순위: P1
- Gate: 저장된 참조 호환성, 파이썬 배포본 검증, 독립 리뷰 두 건, CI
- 선행: 없음

## 수용 기준

[공용 계약](../architecture/feature-contract.md)에 따라 Python 1.10.0에서 기존 참조와 149개 장소 분류를 유지한다.
Map·Pinvi·Weather·Transport의 직접 호출과 Concierge의 분류 제안을 대조한다.
각 소비자에 채택한 커밋과 검증 결과를 별도로 기록한다.

[소비자별 변경 범위와 교통 화면 비교](../evidence/feature-110/README.md)
