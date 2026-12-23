# Python 1.12.0 후보 제작 기록

제작 커밋은 `921bb02bf8ca8affde867f4aa4f0e4ead1f6c512`이다. 설치 경로는 `packages/py/kor-travel-common`, 패키지 트리는 `c7a74be236be8c7ee91ebd6186e8c930cbaadb4a`이다.

uv 0.14.0과 Python 3.12 컨테이너에서 이 커밋을 두 폴더에 따로 풀어 만들었다. wheel과 소스 배포본이 각각 일치했다. wheel은 Python 3.12에 설치된다.

| 파일 | 바이트 | SHA-256 |
| --- | ---: | --- |
| `kor_travel_common-1.12.0-py3-none-any.whl` | 836555 | `1054f8533cf92db56b059a6d3b130c799be6ee49ef2dcbdeb8bb1eec66fd883a` |
| `kor_travel_common-1.12.0.tar.gz` | 1301605 | `4a557b4e280b9fdc6dc75dc187e0ff93f2beb2c5845424fbcc08e8c87a0706e5` |

## 시험

- 제작 커밋의 [main CI](https://github.com/digitie/kor-travel-common/actions/runs/51338295947): 단위 시험 4,003개 통과. 실제 PostgreSQL에서 운영 DB 257개와 백업 110개 통과.
- 소비자 시험은 [UI 1.10.0 제작 기록](ops-console-ui-1.10.0-catalog.md#발행-전-시험)에 함께 적는다(NOT_RUN).

## 발행

아직 태그와 Release를 만들지 않았다(NOT_RUN).

## 소비자 적용

서비스는 제작 커밋에 Python 패키지를 고정하고, 이 문서가 든 정책 커밋으로 CI 검사를 한다. 이관은 [변경 기록](../../../CHANGELOG.md)의 1.12.0 절을 따른다.
