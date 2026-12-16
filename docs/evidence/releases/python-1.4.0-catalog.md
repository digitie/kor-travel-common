# Python 1.4.0 제작 기록

[Common #218](https://github.com/digitie/kor-travel-common/pull/218)의 병합 커밋 `a38b6e9796e0255a26ef15ac2da2446b296f635c`와 패키지 트리 `71ba8d5e7de26eeb41dc9cbdb3bf40d8aee39db3`를 Python 소비자 정책에 고정한다. 기존 조사 본문 기능은 유지하고 [국내 웹 검색을 이용한 후보 선택](../ops-followup/search-choices.md)을 추가한다. 프런트엔드 패키지와 정책은 변경하지 않는다.

두 작업 디렉터리에서 uv 0.11.21로 제작한 wheel과 sdist를 바이트 단위로 비교했다. Python 3.11·3.13, PostgreSQL과 전체 검사 결과는 #218에 연결했다. 소비자는 이 제작 커밋을 Python 의존성으로 사용하고 정책 검사는 이 문서가 있는 후속 PR의 병합 커밋을 사용한다.

| 파일 | SHA-256 |
|---|---|
| kor_travel_common-1.4.0-py3-none-any.whl | 354d025caa913875cb8790ec54b4911647b60e1d1b418e87f2a2ada634eb82d9 |
| kor_travel_common-1.4.0.tar.gz | bba7d1cf8ff7ce3aff608ab3642fbe223f8cd533b572aea88046be0f979e1c26 |
