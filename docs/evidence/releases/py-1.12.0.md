# Python 1.12.0 후보 제작 기록

제작 커밋은 `077057c7506e095b49091d49b3c1cdd9e2ba721b`이다. 설치 경로는 `packages/py/kor-travel-common`, 패키지 트리는 `a45e389c53fdd99bcc32a021eb80f249f1f918f1`이다.

uv 0.14.0과 Python 3.12 컨테이너에서 이 커밋을 두 폴더에 따로 풀어 만들었다. wheel과 소스 배포본이 각각 일치했다. wheel은 Python 3.12에 설치된다.

| 파일 | 바이트 | SHA-256 |
| --- | ---: | --- |
| `kor_travel_common-1.12.0-py3-none-any.whl` | 825114 | `721695e98c3e94bb350b050c00a63c93397a68e9970cf5f8d7c4d940583879ad` |
| `kor_travel_common-1.12.0.tar.gz` | 1277275 | `2f0471f23c15b9ef646deb4801166990094d9a3cecd37dfd7af4e8ae9bb727c9` |

## 시험

- 제작 커밋의 [main CI](https://github.com/digitie/kor-travel-common/actions/runs/51303964896): 단위 시험 3,697개 통과. 실제 PostgreSQL에서 운영 DB 244개와 백업 110개 통과.
- 소비자 시험은 [UI 1.10.0 제작 기록](ops-console-ui-1.10.0-catalog.md#발행-전-시험)에 함께 적는다(NOT_RUN).

## 발행

아직 태그와 Release를 만들지 않았다(NOT_RUN).

## 소비자 적용

서비스는 제작 커밋에 Python 패키지를 고정하고, 이 문서가 든 정책 커밋으로 CI 검사를 한다. 이관은 [변경 기록](../../../CHANGELOG.md)의 1.12.0 절을 따른다.
