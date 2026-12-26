# Python 1.16.0 제작 기록

제작 커밋은 `5c0c9b51655e06290fd283132fae2468b701a2de`이다. 설치 경로는 `packages/py/kor-travel-common`, 패키지 트리는 `7cf2e0e6acb870b4641fd7a0a0d61f9e4344d879`이다.

uv 0.14.0과 Python 3.12 컨테이너에서 `git archive <제작 커밋> packages/py/kor-travel-common`을 풀어 만들었다. wheel은 Python 3.12에 설치된다.

| 파일 | 바이트 | SHA-256 |
| --- | ---: | --- |
| `kor_travel_common-1.16.0-py3-none-any.whl` | 881506 | `45f165124e1593c5b748258c436abba3ac299984007f9f21d1a8370cba30e9e2` |
| `kor_travel_common-1.16.0.tar.gz` | 1379857 | `5ed3475a51b146c1f8183261c16bc73ff2b8d0994e37b795bf7f0ed509f7ed95` |

## 시험

- 제작 커밋의 [main CI](https://github.com/digitie/kor-travel-common/actions/runs/51786966985): 단위 시험 4,194개 통과(35개 건너뜀). 실제 PostgreSQL에서 운영 DB 331개와 백업 110개 통과.
- 소비자 시험은 [UI 1.14.0 제작 기록](ops-console-ui-1.14.0-catalog.md#발행-전-시험)에 함께 적었다.

## 발행

2026-12-26에 제작 커밋에 annotated tag [`py-v1.16.0`](https://github.com/digitie/kor-travel-common/releases/tag/py-v1.16.0)을 달고 위 두 파일을 그대로 올렸다. 공개한 뒤 다시 받은 두 파일이 표의 SHA-256과 같다.

## 소비자 적용

서비스는 제작 커밋에 Python 패키지를 고정하고, [카탈로그](ops-console-ui-1.14.0-catalog.md)의 정책 커밋으로 CI 검사를 한다. UI 1.14.0과 한 번에 올리고, 되돌릴 때도 둘을 함께 되돌린다. 바뀐 점은 [변경 기록](../../../CHANGELOG.md)의 1.16.0 절을 따른다.
