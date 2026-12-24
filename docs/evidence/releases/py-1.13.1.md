# Python 1.13.1 제작 기록

제작 커밋은 `153f356090ccaa007522b6a9bad5e9a7db41123d`이다. 설치 경로는 `packages/py/kor-travel-common`, 패키지 트리는 `38a0827ce20e8582a3d33886aa3e3929c5209484`이다. 앞의 [1.13.0 후보](py-1.13.0.md)를 대신하며 1.13.0은 발행하지 않는다.

uv 0.14.0과 Python 3.12 컨테이너에서 `git archive <제작 커밋> packages/py/kor-travel-common`을 따로 풀어 다시 만들어도 wheel과 소스 배포본의 해시가 각각 같다. CI는 같은 커밋을 빌드하고 설치해 보지만 파일을 남기지 않아 CI 파일과는 대조하지 못했다. wheel은 Python 3.12에 설치된다.

| 파일 | 바이트 | SHA-256 |
| --- | ---: | --- |
| `kor_travel_common-1.13.1-py3-none-any.whl` | 852304 | `59db8f6650ae17d257fae3db3f52baa0099abbd326eed90f4f85815acb3228c3` |
| `kor_travel_common-1.13.1.tar.gz` | 1330000 | `759ccfe76a86cd95ecfba5fae4ee9ad3f8da90ca6cc6c707f31af1d50c8a2915` |

## 시험

- 제작 커밋의 [main CI](https://github.com/digitie/kor-travel-common/actions/runs/51550509105): 단위 시험 4,061개 통과. 실제 PostgreSQL에서 운영 DB 285개와 백업 110개 통과.
- 소비자 시험은 [UI 1.11.1 제작 기록](ops-console-ui-1.11.1-catalog.md#발행-전-시험)에 함께 적었다.

## 발행

2026-12-24에 제작 커밋에 annotated tag [`py-v1.13.1`](https://github.com/digitie/kor-travel-common/releases/tag/py-v1.13.1)을 달고 위 두 파일을 그대로 올렸다. 공개한 뒤 빈 폴더에 다시 받은 두 파일이 표의 SHA-256과 같고 올린 파일과 바이트까지 같다.

## 소비자 적용

서비스는 제작 커밋에 Python 패키지를 고정하고, 정책 커밋 `efa7d358a5e47fcb07ef0084a467116482d49d75`로 CI 검사를 한다. 바뀐 점은 [변경 기록](../../../CHANGELOG.md)의 1.13.1 절과 1.13.0 절을 따른다. 1.13.1에만 있는 함수를 부르는 앱은 되돌릴 때 핀만 내리지 않고 앱의 PR 전체를 되돌린다.
