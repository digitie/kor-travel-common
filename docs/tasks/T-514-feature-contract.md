# T-514 Feature와 장소 분류 공용화 (2026-12-22, PR #294)

- 상태: DONE
- 우선순위: P1
- Gate: 저장된 참조 호환성, 파이썬 배포본 검증, 독립 리뷰 두 건, CI
- 선행: 없음

## 수용 기준

[공용 계약](../architecture/feature-contract.md)에 따라 Python 1.10.0에서 기존 참조와 149개 장소 분류를 유지한다.
Map·Pinvi·Weather·Transport의 직접 호출과 Concierge의 분류 제안을 대조한다.
각 소비자에 채택한 커밋과 검증 결과를 별도로 기록한다.

[소비자별 변경 범위와 교통 화면 비교](../evidence/feature-110/README.md)

## 적용 검증

- [x] 각 서비스의 병합 커밋을 확정하고 로컬 서버에서 직접 호출과 접근 거부, 캐시 장애 복구를 시험한다.
- [x] 배포 후 서비스별 API·화면·예약 작업과 저장된 장소 조회 경로를 대조한다.
- [x] 검증 결과와 남은 제약을 적용 기록에 반영한다.

## 결과와 적용 범위

Python 1.10.0 배포 파일을 검증했다. Map·Pinvi·Weather·Transport와 Concierge의 분류를 대조하고 Pinvi에서 저장 여행과 교통 상세를 확인했다. [검증 기록](../evidence/feature-110/README.md)에서 로컬 시험과 실제 호출, 공개 여부와 미실행 항목을 구분했다.

소비자별 후속 과제는 [교통 첫 조회 지연](https://github.com/digitie/kor-travel-transport/pull/454), [비밀번호 변경 준비 상태](https://github.com/digitie/kor-travel-docker-manager/pull/752), [공식 명단 갱신 오류](https://github.com/digitie/kor-travel-map/pull/1709)에 남겼다. 양조장 수집은 중단했고 같은 명단 갱신 경로를 사용하는 코스의 첫 수집은 NOT_RUN(권한 오류가 예상돼 보류)이다.
