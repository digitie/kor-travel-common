# 운영 콘솔 프런트엔드 1.6.1 · Python 1.8.1 제작 기록

Common #263 제작 커밋 `ca529b50ebd9927924f54f7bb13b8f7bb27dd29f`을 고정한다. 이 커밋에는 #256(P3 후속·가림 오탐·메뉴 이름·cryptography `<51`·identity 역할 fail-closed), #261(백업 이력 표 열), #260(실패 원인 라벨·수집 정지 판정)이 들어 있다. #259는 #262로 되돌려 포함하지 않는다.
UI·토큰·토스트 1.6.1과 Python 1.8.1을 함께 고정한다. Python 패키지 트리는 `62f83c73d82c98de6a1453849ccbd615bc905471`이다.
[갱신 절차](frontend-artifact-update.md)에 따라 제작 커밋과 카탈로그 병합 커밋을 구분한다.

[제작본](https://github.com/digitie/kor-travel-common/actions/runs/50263401207/artifacts/17210849197) 커밋 ca529b50ebd9927924f54f7bb13b8f7bb27dd29f · ZIP sha256:d41bd01f49b5bd69005ae47be8d9da318b3cf9d40e31ce94d977f0bc4ea666b5

같은 main push `docs` run이 성공했고(`packages`·`tools (windows-2025)`·`docs`·`secret-scan`·`check-versions` 포함), `common frontend`·`python-package` run도 성공했다.
공식 제작본과 WSL에서 제작 커밋의 `git archive`로 독립 제작한 세 tarball이 바이트 단위로 일치했다. Python은 uv 0.11.21로 두 독립 디렉터리에서 제작한 wheel과 sdist가 일치했다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.6.1.tgz` | 19518 | `93b1f37c6ff845351bb01a29dd3c898ca6702263c75811187f3494780575f6ca` |
| `kor-travel-tokens-1.6.1.tgz` | 35581 | `ad155b20d974091f036c5cac8842058bf4841daa845a0f02765abacba9e04cf9` |
| `kor-travel-ui-1.6.1.tgz` | 505973 | `c672ba079b85f1580bef83c8f4006878c8b08b9fe2629623624f0c7be0dbb7c7` |
| `kor_travel_common-1.8.1-py3-none-any.whl` | 573263 | `439097879e3cf50e0f914165ada0b014703bc9a5fb1b7c2e009665cf0e7e9a3a` |
| `kor_travel_common-1.8.1.tar.gz` | 969690 | `dbf4b6b62a6c408459a0d11e5eef1419fff4ee2418490dc27b1a3000205ccc46` |

발행 태그 `tokens-v1.6.1`·`ui-v1.6.1`·`toast-v1.6.1`·`py-v1.8.1`은 이 카탈로그 PR 병합 뒤 제작 커밋에 만들고 공개 자산을 다시 받아 위 값과 대조한다.
