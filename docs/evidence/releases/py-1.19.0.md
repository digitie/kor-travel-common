# Python 1.19.0 후보 제작 기록

[Common #372](https://github.com/digitie/kor-travel-common/pull/372)의 병합 커밋 `87faca4454f0f3561c6d56c869acbaf27477e60c`, 패키지 트리 `a03f282849445bee5f7ad823471798b9cc4c00e4`에서 만들었다. [UI 1.18.0](ops-console-ui-1.18.0-catalog.md)과 같은 변경 묶음이다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `.gitignore` | 1 | `684888c0ebb17f374298b65ee2807526c066094c701bcc7ebbe1c1095f494fc1` |
| `kor_travel_common-1.19.0-py3-none-any.whl` | 889,886 | `a7a90ae979a9f9963bc0d787a802824bca6da4abf57e1748b9f257e071db2dbb` |
| `kor_travel_common-1.19.0.tar.gz` | 1,392,914 | `68b0765d8c14152f994146e7ac55a4ef70261d2941bb4a996a1d4797c04d9c9e` |

`git archive`로 패키지 경로만 추출한 뒤 WSL Ubuntu 26.04 ext4에서 uv 0.14.0과 Python 3.12로 빌드했다. 소스 검토 커밋에서 빌드한 두 파일과 바이트가 같으며 별도 가상환경에서 wheel 설치와 버전 확인이 통과했다. 앱에서는 제작 커밋을 직접 참조한다. 이 문서는 정식 태그나 운영 반영을 증명하지 않는다.
