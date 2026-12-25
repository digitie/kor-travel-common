# Python 1.14.1 제작 기록

제작 커밋은 `2580ed42f08d5945f4e1ebc45ff9ff69bedc0b29`이다. 설치 경로는 `packages/py/kor-travel-common`, 패키지 트리는 `1db1173aa9c298d6ce007b205490f7f70012be2f`이다. 앞의 1.14.0 후보를 대신하며 1.14.0은 발행하지 않는다.

uv 0.14.0과 Python 3.12 컨테이너에서 `git archive <제작 커밋> packages/py/kor-travel-common`을 따로 풀어 다시 만들어도 wheel과 소스 배포본의 해시가 각각 같다. CI는 같은 커밋을 빌드하고 설치해 보지만 파일을 남기지 않아 CI 파일과는 대조하지 못했다. wheel은 Python 3.12에 설치된다.

| 파일 | 바이트 | SHA-256 |
| --- | ---: | --- |
| `kor_travel_common-1.14.1-py3-none-any.whl` | 860493 | `46ad3f46a59306c92be936f1cdb69c0c3dd1913892c9b38d604ca11d3385aaa3` |
| `kor_travel_common-1.14.1.tar.gz` | 1343346 | `fc776a2f34f68492daf7d46a79956624db4d7309312c2760649183afb1afb311` |

## 시험

- 제작 커밋의 [main CI](https://github.com/digitie/kor-travel-common/actions/runs/51637355796): 단위 시험 4,095개 통과. 실제 PostgreSQL에서 운영 DB 296개와 백업 110개 통과.
- 소비자 시험은 [UI 1.12.1 제작 기록](ops-console-ui-1.12.1-catalog.md#발행-전-시험)에 함께 적었다.

## 발행

2026-12-25에 제작 커밋에 annotated tag [`py-v1.14.1`](https://github.com/digitie/kor-travel-common/releases/tag/py-v1.14.1)을 달고 위 두 파일을 그대로 올렸다. 공개한 뒤 다시 받은 두 파일이 표의 SHA-256과 같고 올린 파일과 바이트까지 같다.

## 소비자 적용

서비스는 제작 커밋에 Python 패키지를 고정하고, 정책 커밋 `84829748eb41b48bca812483b7ec5d844f4f567c`로 CI 검사를 한다. 바뀐 점은 [변경 기록](../../../CHANGELOG.md)의 1.14.1 절과 1.14.0 절을 따른다. `interval`이나 `none_reason`을 쓰는 앱은 되돌릴 때 핀만 내리지 않고 앱의 PR 전체를 되돌린다.
