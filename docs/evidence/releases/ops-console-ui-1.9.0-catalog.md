# UI·tokens·toast 1.9.0 제작 기록

[1.9.0 준비 #314](https://github.com/digitie/kor-travel-common/pull/314)의 병합본 `38e00854b93ba5364a1252a1c17eb8f506c4094c`에서 제작했다. 카탈로그 PR의 병합 커밋을 소비 앱의 정책 기준으로 쓴다. 같은 커밋에서 [Python 1.11.0](py-1.11.0.md)도 만들었다.

[제작본](https://github.com/digitie/kor-travel-common/actions/runs/51169214006/artifacts/17595565573) 커밋 38e00854b93ba5364a1252a1c17eb8f506c4094c · ZIP sha256:72968e0103b3edf674f5c161e391bd02cef1e96098217c691c4cd4d30932d3db

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.9.0.tgz` | 19567 | `2a0b436aac9c8d3660e88338ee3177e6f775d89b77dddd634997ff2dc4148613` |
| `kor-travel-tokens-1.9.0.tgz` | 36410 | `b2812061b95e4d08024b667d8a7cba13a78693d9ac9c443bb37cf7cba5ae2e26` |
| `kor-travel-ui-1.9.0.tgz` | 560411 | `b140886f066ade53a84884bdd34a9ecdd7ab07d1b8a4d6762f5b88e6f81f91c2` |

- UI와 tokens는 내용이 같은 PR 커밋 `11604609b6658e68a7ad915db1ae69eacb7375ba`을 별도 컨테이너에서 빌드한 파일과 바이트가 일치한다.
- toast는 따로 빌드하지 않고 내용을 대조했다. 든 파일 9개가 제작 커밋의 소스와 바이트까지 같고, 소스에만 있는 것은 시험 파일 하나다.
- 제작본의 `SHA256SUMS`와 카탈로그의 SRI가 맞는다.

## 발행 전 시험

[ADR-026](../../adr/026-breaking-changes-ship-as-minor-in-1x.md)에 따라 forest의 병합하지 않는 PR [forest #38](https://github.com/digitie/kor-travel-forest/pull/38)에서 이 제작본과 Python 1.11.0을 함께 시험했다. 대상은 `ed3779ff9dde1b2aa9994858f256243a2cf4570f`이며, 전체 시험은 로컬 컨테이너에서 했다.

- 화면: 단위 시험 384개와 브라우저 시험 73개 통과. 의존성 검사, react-doctor, lint, 타입 검사, 빌드도 통과했다.
- 이미지 검사기 시험: root로 돌린 첫 실행에서 권한 시험 2개가 실패했다. 일반 사용자로 다시 돌려 25개 모두 통과했다.
- 백엔드: 전체 실행에서 1,384개 통과, 20개 건너뜀, 6개 실패.
  - 1개는 새 FastAPI가 파일 올리기 요청에 `format: binary`를 붙여 `docs/openapi.json`이 달라진 것이다. 다시 만들어 커밋했다(`5ab35340923f28f83ea3f2aa4b4e14ffc3448d8b`).
  - 5개는 시험 컨테이너의 `/usr/bin`에 `python3`가 없어서 실패했다.
  - 둘을 고친 뒤 실패가 난 시험 파일 4개를 다시 돌려 70개 모두 통과했다. 전체를 다시 돌리지는 않았다.
- 공용 정책과 엄격한 버전 검사: 카탈로그가 이 버전을 담기 전이라 실패했다. 카탈로그를 병합한 뒤 다시 확인하고 나서 발행한다(NOT_RUN).

Dagster 1.13.35 공용 host와 실제로 붙인 동작은 확인하지 않았다(NOT_RUN).

## 발행

아직 태그와 Release를 만들지 않았다(NOT_RUN).

## 적용 전 확인

- UI·tokens·toast를 함께 올린다. 바뀐 점과 이관은 [변경 기록](../../../CHANGELOG.md)의 1.9.0 절을 따른다.
- 공용 Dagster host를 먼저 올린 뒤 앱의 code server를 올린다.
