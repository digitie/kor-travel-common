# Python 1.13.0 후보 제작 기록

이 후보는 발행하지 않는다. 앱에서 찾은 고칠 점을 넣은 1.11.1과 1.13.1로 넘어갔다([#332](https://github.com/digitie/kor-travel-common/pull/332)).

제작 커밋은 `b2622fb854e8d83f53b0412ce0914349169054fe`이다. 설치 경로는 `packages/py/kor-travel-common`, 패키지 트리는 `ab3c66c865a8321b49cfe3a5d980bf9217078e62`이다.

uv 0.14.0과 Python 3.12 컨테이너에서 `git archive <제작 커밋> packages/py/kor-travel-common`을 따로 풀어 다시 만들어도 wheel과 소스 배포본의 해시가 각각 같다. CI는 같은 커밋을 빌드하고 설치해 보지만 파일을 남기지 않아 CI 파일과는 대조하지 못했다. wheel은 Python 3.12에 설치된다.

| 파일 | 바이트 | SHA-256 |
| --- | ---: | --- |
| `kor_travel_common-1.13.0-py3-none-any.whl` | 850902 | `bbeecff22c39c07b6406fe60e6dcfd3e5c22424f096e894bb0f6adbbfeede544` |
| `kor_travel_common-1.13.0.tar.gz` | 1325421 | `4859d45830c0e83d772211142babc0b2e948632efd8017827da780de4430f667` |

## 시험

- 제작 커밋의 [main CI](https://github.com/digitie/kor-travel-common/actions/runs/51532669994): 단위 시험 4,057개 통과. 실제 PostgreSQL에서 운영 DB 279개와 백업 110개 통과.
- 소비자 시험은 [UI 1.11.0 제작 기록](ops-console-ui-1.11.0-catalog.md#발행-전-시험)에 함께 적는다(NOT_RUN).

## 발행

태그 `py-v1.13.0`과 Release는 만들지 않았다(NOT_RUN).

## 소비자 적용

서비스는 제작 커밋에 Python 패키지를 고정하고, 카탈로그의 병합 커밋으로 CI 검사를 한다. 바뀐 점은 [변경 기록](../../../CHANGELOG.md)의 1.13.0 절을 따른다.
