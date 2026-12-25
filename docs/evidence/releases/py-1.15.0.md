# Python 1.15.0 제작 기록

제작 커밋은 `7f6f163744504348d6eaf96652534814764de77f`이다. 설치 경로는 `packages/py/kor-travel-common`, 패키지 트리는 `3b24583158c76756eb7313c787703b402dccc1f7`이다.

uv 0.14.0과 Python 3.12 컨테이너에서 `git archive <제작 커밋> packages/py/kor-travel-common`을 따로 풀어 다시 만들어도 wheel과 소스 배포본의 해시가 각각 같다. CI는 같은 커밋을 빌드하고 설치해 보지만 파일을 남기지 않아 CI 파일과는 대조하지 못했다. wheel은 Python 3.12에 설치된다.

| 파일 | 바이트 | SHA-256 |
| --- | ---: | --- |
| `kor_travel_common-1.15.0-py3-none-any.whl` | 873843 | `fdd4b0c05cd63efe6bf9c113bbfd041b6fe8561c650f0fb302a0d79277dcecdc` |
| `kor_travel_common-1.15.0.tar.gz` | 1364730 | `625949f49304c3b6ba629b5d75646dec869c67665bb2cbc3333abd02c3cd1b2c` |

## 시험

- 제작 커밋의 [main CI](https://github.com/digitie/kor-travel-common/actions/runs/51690856004): 단위 시험 4,189개 통과. 실제 PostgreSQL에서 운영 DB 308개와 백업 110개 통과.
- 소비자 시험은 [UI 1.13.1 제작 기록](ops-console-ui-1.13.1-catalog.md#발행-전-시험)에 함께 적었다.

## 발행

2026-12-25에 제작 커밋에 annotated tag [`py-v1.15.0`](https://github.com/digitie/kor-travel-common/releases/tag/py-v1.15.0)을 달고 위 두 파일을 그대로 올렸다. 공개한 뒤 다시 받은 두 파일이 표의 SHA-256과 같다.

## 소비자 적용

서비스는 제작 커밋에 Python 패키지를 고정하고, 카탈로그의 병합 커밋으로 CI 검사를 한다. 바뀐 점은 [변경 기록](../../../CHANGELOG.md)의 1.15.0 절을 따른다. `loops`나 `actor_name`처럼 1.15.0에서 생긴 이름을 쓰는 앱은 되돌릴 때 핀만 내리지 않고 앱의 PR 전체를 되돌린다.
