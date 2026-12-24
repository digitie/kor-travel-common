# Python 1.14.0 후보 제작 기록

이 후보는 발행하지 않는다. 앱에서 찾은 것을 고친 UI 1.12.1과 Python 1.14.1로 대신한다.

제작 커밋은 `8fb7e957931e29d9c5170296eb411e240a078da8`이다. 설치 경로는 `packages/py/kor-travel-common`, 패키지 트리는 `2d860be82e4e1cfafbc7a346972567bbce1c7143`이다.

uv 0.14.0과 Python 3.12 컨테이너에서 `git archive <제작 커밋> packages/py/kor-travel-common`을 따로 풀어 다시 만들어도 wheel과 소스 배포본의 해시가 각각 같다. CI는 같은 커밋을 빌드하고 설치해 보지만 파일을 남기지 않아 CI 파일과는 대조하지 못했다. wheel은 Python 3.12에 설치된다.

| 파일 | 바이트 | SHA-256 |
| --- | ---: | --- |
| `kor_travel_common-1.14.0-py3-none-any.whl` | 854231 | `b389d1ae28c77ab8fa1cccfdf5d5fe87b2d43247e907348c88218c1cbb7c92d5` |
| `kor_travel_common-1.14.0.tar.gz` | 1333815 | `98fafadb9ac605b5a38b958613dcd976c68e9d1c983c78ed83aa980a5cf203ba` |

## 시험

- 제작 커밋의 [main CI](https://github.com/digitie/kor-travel-common/actions/runs/51615644932): 단위 시험 4,085개 통과. 실제 PostgreSQL에서 운영 DB 295개와 백업 110개 통과.
- 소비자 시험은 [UI 1.12.0 제작 기록](ops-console-ui-1.12.0-catalog.md#발행-전-시험)에 함께 적는다(NOT_RUN).

## 발행

태그 `py-v1.14.0`과 Release는 만들지 않았다(NOT_RUN).

## 소비자 적용

서비스는 제작 커밋에 Python 패키지를 고정하고, 카탈로그의 병합 커밋으로 CI 검사를 한다. 바뀐 점은 [변경 기록](../../../CHANGELOG.md)의 1.14.0 절을 따른다. `interval`이나 `none_reason`을 쓰는 앱은 되돌릴 때 핀만 내리지 않고 앱의 PR 전체를 되돌린다.
