# Python 1.11.0 제작 기록

제작 커밋은 `38e00854b93ba5364a1252a1c17eb8f506c4094c`이다. 설치 경로는 `packages/py/kor-travel-common`, 패키지 트리는 `79437fa94711fd627d2eb214e5d63e8f1682261b`이다.

uv 0.14.0과 Python 3.12 컨테이너에서 이 커밋을 두 폴더에 따로 풀어 만들었다. wheel과 소스 배포본이 각각 일치했다. wheel은 Python 3.12에 설치되고 3.11에서는 거절된다.

| 파일 | 바이트 | SHA-256 |
| --- | ---: | --- |
| `kor_travel_common-1.11.0-py3-none-any.whl` | 704055 | `1a85232f7da74b9178628a5caeb6a2efeef87eb66682b4e63ebab304361254bd` |
| `kor_travel_common-1.11.0.tar.gz` | 1122609 | `26a520e2fc70315b80cfff7bfcc08600f8ea4b2f125b6ac5594014575633dbef` |

## 시험

- Python 코드가 같은 main `b30fdb3c52651bf990a76cb7d6452e51c744a8b3`의 CI: 전체 3,306개 통과와 35개 건너뜀, 실제 PostgreSQL에서 백업 110개와 운영 DB 151개 통과.
- 소비자 시험은 [UI 1.9.0 제작 기록](ops-console-ui-1.9.0-catalog.md#발행-전-시험)에 함께 적었다.

## 발행

2026-12-23에 제작 커밋에 annotated tag [`py-v1.11.0`](https://github.com/digitie/kor-travel-common/releases/tag/py-v1.11.0)을 달고 위 두 파일을 그대로 올렸다. 공개한 뒤 빈 폴더에 다시 받은 두 파일이 표의 SHA-256, 바이트 수와 같다. 원격 태그가 가리키는 커밋도 같다.

## 소비자 적용

서비스는 제작 커밋에 Python 패키지를 고정하고, 정책 커밋 `f3b9e53da14be41145b34eaf7c8bf2f93b0ea8e1`로 CI 검사를 한다. 이관은 [변경 기록](../../../CHANGELOG.md)의 1.11.0 절을 따른다.
