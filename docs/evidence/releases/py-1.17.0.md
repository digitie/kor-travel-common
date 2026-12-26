# Python 1.17.0 후보 제작 기록

제작 커밋은 `0f6a57c7c04ab7e2afd30380aafa5a2bf91f8ddf`이다. 설치 경로는 `packages/py/kor-travel-common`, 패키지 트리는 `a067c688cee2631096d41f9e396b449926145433`이다.

uv 0.14.0과 Python 3.12 컨테이너에서 `git archive <제작 커밋> packages/py/kor-travel-common`을 풀어 만들었다. wheel은 Python 3.12에 설치된다.

| 파일 | 바이트 | SHA-256 |
| --- | ---: | --- |
| `kor_travel_common-1.17.0-py3-none-any.whl` | 881641 | `6e0971298daa3b50cc81b641be25303fddbb2b1ef77bde3addf853333db87720` |
| `kor_travel_common-1.17.0.tar.gz` | 1380771 | `deea54d77ecaba2488a87604695463548613436cc4123a89a18e28f5bb5ff440` |

## 시험

- 제작 커밋의 [main CI](https://github.com/digitie/kor-travel-common/actions/runs/51894641701): 단위 시험 4,195개 통과(35개 건너뜀). 실제 PostgreSQL에서 운영 DB 331개와 백업 110개 통과.
- 1.15.0은 발행하지 않으므로 소비자 시험은 UI 1.15.1과 함께 마쳤다. 결과는 [제작 기록](ops-console-ui-1.15.1-catalog.md#발행-전-시험)에 적었다.

## 발행

2026-12-26에 제작 커밋에 annotated tag [`py-v1.17.0`](https://github.com/digitie/kor-travel-common/releases/tag/py-v1.17.0)을 달고 위 두 파일을 그대로 올렸다. 공개한 뒤 다시 받은 두 파일이 표의 SHA-256과 같다.

## 소비자 적용

서비스는 제작 커밋에 Python 패키지를 고정하고, 카탈로그의 병합 커밋으로 CI 검사를 한다. UI 1.15.1과 한 번에 올리고, 되돌릴 때도 둘을 함께 되돌린다. 바뀐 점은 [변경 기록](../../../CHANGELOG.md)의 1.17.0 절을 따른다.
