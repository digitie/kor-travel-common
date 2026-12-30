# Python 1.19.1 후보 제작 기록

[Common #382](https://github.com/digitie/kor-travel-common/pull/382)의 병합 커밋 `dc906a64f1c22832e2639c882a563a2e117faf6c`, 패키지 트리 `152af0bf9bfaf179e6526f55018372544aa531d3`에서 만들었다. [UI 1.18.1](ops-console-ui-1.18.1-catalog.md)과 같은 변경 묶음이다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `.gitignore` | 1 | `684888c0ebb17f374298b65ee2807526c066094c701bcc7ebbe1c1095f494fc1` |
| `kor_travel_common-1.19.1-py3-none-any.whl` | 893,417 | `5c4aaf78dd34809b8181467dd2afa1485c8ca47fc485d73495bbc3bb84a7e23a` |
| `kor_travel_common-1.19.1.tar.gz` | 1,402,368 | `983a67f71849f955cee30742796ba96c3c30db01ffd9324b2637091f637666cc` |

`git archive`로 패키지 경로만 추출한 뒤 WSL Ubuntu 26.04 ext4에서 uv 0.14.0과 Python 3.12로 빌드했다. 소스 검토 커밋에서 빌드한 두 파일과 바이트가 같으며 별도 가상환경에서 wheel 설치와 버전 확인이 통과했다. 앱에서는 제작 커밋을 직접 참조한다. 이 문서는 정식 태그나 운영 반영을 증명하지 않는다.
