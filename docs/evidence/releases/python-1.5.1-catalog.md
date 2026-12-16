# Python 1.5.1 제작 기록

[Common #222](https://github.com/digitie/kor-travel-common/pull/222)의 병합 커밋 `7fc1f206e020d193db0d95c86df8609cf464ba7d`와 패키지 트리 `6defb006809abf65dcb5953a10255cc83a574196`를 고정한다. [특수문자가 있는 후보 목록](../ops-followup/search-choices.md)에 요청 안에서만 고유 ID를 부여하고 원래 이름으로 복원한다. 단일 선택 API와 기존 조사 본문 계약을 유지한다. 프런트엔드 패키지 정책은 변경하지 않는다.

uv 0.11.21로 별도의 두 작업 디렉터리에서 제작한 파일이 일치했다. 소비자는 위 커밋을 Python 의존성으로 사용하고 정책 검사에는 이 문서를 포함하는 검증된 정책 커밋을 사용한다.

| 파일 | SHA-256 |
|---|---|
| .gitignore | 684888c0ebb17f374298b65ee2807526c066094c701bcc7ebbe1c1095f494fc1 |
| kor_travel_common-1.5.1-py3-none-any.whl | 45815812bbc825fbd5da3a9d779598442d2cfbc1b031ff86b929d6ad25a733e7 |
| kor_travel_common-1.5.1.tar.gz | 735019d8139a0a973988c218633722975cf46079642f061af7c73f489e74ddd9 |
