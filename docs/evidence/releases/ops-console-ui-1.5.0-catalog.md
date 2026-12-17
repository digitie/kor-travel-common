# 운영 콘솔 프런트엔드 1.5.0 · Python 1.7.0 제작 기록

Common #248 제작 커밋 `ddee2322418d5e71678e5dc9947d2cf1d15fc7d3`의 공용 설정 구역·관리자 메뉴·기준 역할([T-223](../../tasks/T-223-shared-settings-sections.md))과 같은 커밋에 들어간 main 변경(#228 작은 프리미티브·가림 규칙 보강, #247 CI 개선)을 고정한다.
UI·토큰·토스트 1.5.0과 Python 1.7.0을 함께 고정한다. Python 패키지 트리는 `34d67f576052e6ab3c2203a9c46e8448070e2191`이다.
[갱신 절차](frontend-artifact-update.md)에 따라 제작 커밋과 카탈로그 병합 커밋을 구분한다.

[제작본](https://github.com/digitie/kor-travel-common/actions/runs/50096754889/artifacts/17138100975) 커밋 ddee2322418d5e71678e5dc9947d2cf1d15fc7d3 · ZIP sha256:c4c0ffca821dca4beefe6184aab86881c3967eaf71998b4618e549e0b42237a8

같은 main push `docs` run에서 `packages`와 `tools (windows-2025)`, `docs`, `secret-scan`, `check-versions`가 모두 성공했다. `common frontend`, `python-package`, `workflows selftest` run도 성공했다.
공식 제작본과 WSL ext4에서 제작 커밋의 `git archive`로 독립 제작한 세 tarball이 바이트 단위로 일치했다. Python은 uv 0.11.21로 두 독립 디렉터리에서 제작한 wheel과 sdist가 일치했다.
제작 커밋과 SHA-256, SHA-512 SRI, GPL-3.0-or-later 라이선스 및 고지를 확인했다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.5.0.tgz` | 19521 | `ed98c94e0d534331c136ceaff1071a0f33bf95b4f58ac0cc94d2440fae799002` |
| `kor-travel-tokens-1.5.0.tgz` | 35582 | `fe5d6cbf7f5b1fb4ccad89a72afd712df8051a917a083e49013f53ccc1e2d53e` |
| `kor-travel-ui-1.5.0.tgz` | 410722 | `800bae176e978b4eeaa7e266d882ae448999d79c2b1f1b78999ffed230a87d63` |
| `kor_travel_common-1.7.0-py3-none-any.whl` | 405073 | `d27aafa496010b0c3e6e12ad8896566107efa98f2bb5b80a0e0f23595659c217` |
| `kor_travel_common-1.7.0.tar.gz` | 731507 | `c2e3b980e0851c85a9d160d74dfec068618f07bfdc9eb14c1599a0bffd7dbb70` |

발행 태그 `tokens-v1.5.0`·`ui-v1.5.0`·`toast-v1.5.0`·`py-v1.7.0`은 이 카탈로그 PR 병합 뒤 제작 커밋에 만들고 공개 자산을 다시 받아 위 값과 대조한다.
