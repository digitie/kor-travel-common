# Python 1.19.1 후보 제작 기록

[Common #378](https://github.com/digitie/kor-travel-common/pull/378)의 병합 커밋 `17529b833e11aad03f89ff1106f6f9a2638e4f06`, 패키지 트리 `a870335ce50e45f1f7d6493d14af6b9fa016251f`에서 만들었다. [UI 1.18.1](ops-console-ui-1.18.1-catalog.md)과 같은 변경 묶음이다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `.gitignore` | 1 | `684888c0ebb17f374298b65ee2807526c066094c701bcc7ebbe1c1095f494fc1` |
| `kor_travel_common-1.19.1-py3-none-any.whl` | 890,885 | `b4d77992d92ede147d73939cec2b4f102d3a15e6b58d9f0e42497be52bd352fd` |
| `kor_travel_common-1.19.1.tar.gz` | 1,395,815 | `19df801efebc399efd79579ee3e17362e51ed92c19b28270efbbf53c0b27adcd` |

`git archive`로 패키지 경로만 추출한 뒤 WSL Ubuntu 26.04 ext4에서 uv 0.14.0과 Python 3.12로 빌드했다. 소스 검토 커밋에서 빌드한 두 파일과 바이트가 같으며 별도 가상환경에서 wheel 설치와 버전 확인이 통과했다. 앱에서는 제작 커밋을 직접 참조한다. 이 문서는 정식 태그나 운영 반영을 증명하지 않는다.
