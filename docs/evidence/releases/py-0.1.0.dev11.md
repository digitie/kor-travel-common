# Python Common 0.1.0.dev11 사전 릴리스 준비

[Common #134](https://github.com/digitie/kor-travel-common/pull/134) 병합 커밋 `7094ab8473282b5bb6443fde0a57171f3cb87ccc`과 Python 트리 `90e2c0599ed8cefc7ddfe56def01e897ab2128f8`을 사용한다. [소스 검사 기준 #136](https://github.com/digitie/kor-travel-common/pull/136)과 같은 패키지 트리다.

- 소비자는 [T-325](../../tasks/T-325-ops-failure-store.md)에 따라 마이그레이션 뒤 실패 관측 옵션을 켠다. [집계 순서 주의 사항](https://github.com/digitie/kor-travel-common/pull/138)을 따른다.
- WSL ext4에서 같은 소스를 두 번 빌드해 wheel과 sdist 바이트 일치, LICENSE·NOTICE 포함, 추가 의존성이 없는 환경에서 import와 가림 처리를 확인했다.
- 병합 커밋 CI가 진행 중이다. 태그·발행과 원격 자산 재검증은 아직 수행하지 않았다.
