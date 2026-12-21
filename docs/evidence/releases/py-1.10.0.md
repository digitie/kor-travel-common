# Python 1.10.0 제작 기록

[구현 #291](https://github.com/digitie/kor-travel-common/pull/291)의 [Feature 계약](../../architecture/feature-contract.md)을 적용한다.
구현 검토본 `2d139685855a73b424dad3c520ecd72fc4485504`와 병합본 `dae61aeb842829ba0107a42c097574122fa2cfeb`의 소스 트리가 일치한다.
설치 경로는 `packages/py/kor-travel-common`, 패키지 트리는 `c12279ef645847d2da117220698f60f7e0135835`이다.

Ubuntu 26.04 WSL2 ext4에서 각 커밋을 두 번 독립 추출하여 제작했다. wheel과 소스 배포본이 각각 일치했다.
Python 3.11 격리 환경에서 필수 의존성만으로 식별자와 분류를 확인하고 Pydantic을 설치한 뒤 설치본에 대해 126개 Feature 시험을 통과했다.
기존 UI·토큰·Toast 1.7.3의 제작 커밋과 카탈로그를 그대로 유지한다.

| 파일 | 바이트 | SHA-256 |
| --- | ---: | --- |
| `kor_travel_common-1.10.0-py3-none-any.whl` | 703880 | `ea21864e2b446c450a15e82f6165ab69993e0eef2c50d5b8636f4733f66a3631` |
| `kor_travel_common-1.10.0.tar.gz` | 1140445 | `ee5043d3d70d66a9668c8d30805d5bef10dfaf28e79b3c0ae7474c53717ac728` |

## 소비자 적용

서비스는 위의 병합 커밋에 Python 패키지를 고정하고 이 문서가 포함된 정책 커밋으로 CI 검사를 수행한다.
Map은 호환 경로, Weather와 Transport는 직접 조회 응답, Pinvi는 화면용 데이터 변환, Concierge는 카테고리 선택에 같은 패키지를 쓴다.
실제 서비스 전환은 각 PR의 병합과 병합본 로컬 통합 시험을 마친 뒤 진행한다.
