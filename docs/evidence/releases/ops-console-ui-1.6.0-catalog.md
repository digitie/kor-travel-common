# 운영 콘솔 프런트엔드 1.6.0 · Python 1.8.0 제작 기록

Common #257 제작 커밋 `06e972e5e481a891bf3e7450c5125e0b36160d57`을 고정한다. 이 커밋에는 #251(provider 비밀값 암호화·UUID 가림 수정), #252(UI 2차 후속), #253(Python 2차 후속), #254(비밀값 읽기 실패 상태·`store_patch_downgrade_sql`), #255(지도 표시 불가 오버레이)와 지도 라이브러리 정책 핀 `vworld-map-*` 1.1.0이 들어 있다.
UI·토큰·토스트 1.6.0과 Python 1.8.0을 함께 고정한다. Python 패키지 트리는 `648186c311800a8995996a943512ec912221aa91`이다.
[갱신 절차](frontend-artifact-update.md)에 따라 제작 커밋과 카탈로그 병합 커밋을 구분한다.

[제작본](https://github.com/digitie/kor-travel-common/actions/runs/50218641088/artifacts/17192103440) 커밋 06e972e5e481a891bf3e7450c5125e0b36160d57 · ZIP sha256:04f080812c60e6c90374836e4196b33348ede261b02f23f52a35a55330fc47c9

같은 main push `docs` run이 성공했고(`packages`·`tools (windows-2025)`·`docs`·`secret-scan`·`check-versions` 포함), `common frontend`·`python-package` run도 성공했다.
공식 제작본과 WSL에서 제작 커밋의 `git archive`로 독립 제작한 세 tarball이 바이트 단위로 일치했다. Python은 uv 0.11.21로 세 독립 디렉터리(Windows·WSL `git archive` 두 원천)에서 제작한 wheel과 sdist가 일치했다.
지도 라이브러리 세 tarball은 maplibre-vworld-react Release `vworld-map-web@1.1.0`(커밋 `34b6b8be140d0256253eb7a631480c52b4ac6de2`) 자산을 받아 SHA-512 SRI를 계산해 카탈로그 값과 대조했다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.6.0.tgz` | 19517 | `16e174696b1a4d5d320613b69df3701d46d4dc26309b773338dea02cf005aa7b` |
| `kor-travel-tokens-1.6.0.tgz` | 35579 | `1c90705cb11ab4f3b8e5e7c4178760ad52554b05d497236e25eba7446e74c313` |
| `kor-travel-ui-1.6.0.tgz` | 488598 | `45ae1a75344fdecb3012ae79d8ece7ef1fdcdc107daf44bdbe56d327f54b270c` |
| `kor_travel_common-1.8.0-py3-none-any.whl` | 553517 | `eba72422b7767cd626da76c63157ee4bf5fbb1cf4c3c8cfa4a5fac8c137ad298` |
| `kor_travel_common-1.8.0.tar.gz` | 929365 | `45b529a472bb309ab2a97e6f54e6fcb5ae4150c73c7360ca4399b1401517aeb3` |

발행 태그 `tokens-v1.6.0`·`ui-v1.6.0`·`toast-v1.6.0`·`py-v1.8.0`은 이 카탈로그 PR 병합 뒤 제작 커밋에 만들고 공개 자산을 다시 받아 위 값과 대조한다.
