# 운영 콘솔 1.2.0 제작 기록

대상 변경은 그룹 1 #200, 그룹 2 #201, 그룹 5 #202와 관리자 로그인 #204, 지도 #205, 주소와 검색 #206, 관리자 셸 #207, 실행별 보류 #208, AI 검색과 설정 #209, 지도 마커 동기화 #211이다. 미발행 후보 #210을 대체한다. Common #211 제작 커밋 `51691c4120f47f480f2f84f287ae6ef9236711a6`의 [main 제작본](https://github.com/digitie/kor-travel-common/actions/runs/49557593298/artifacts/16886184976)과 독립 제작 팩을 바이트 단위로 대조했다.
ZIP 해시는 `sha256:7edc031365bb9af3860dd9613b23d577e5d85eb65fd6f485fb3417808d1a06cb`이다. SOURCE_SHA, SHA256SUMS, SHA-512 SRI, GPL-3.0-or-later 라이선스와 고지 파일을 확인했다.
Python #211의 제작 커밋은 `51691c4120f47f480f2f84f287ae6ef9236711a6`, 패키지 트리는 `827889dfed7d19de6d2e53e9cdac8b772593bae7`이다.
Python 소스의 [main 검사](https://github.com/digitie/kor-travel-common/actions/runs/49557593298)와 별도로 두 제작 디렉터리의 wheel과 sdist 바이트, 배포 파일과 Git 트리를 대조했다. 이 기록은 후보 제작 증빙이며 공개 결과는 별도로 기록한다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.2.0.tgz` | 19520 | `c1779662eb85cec638d8ac253cf48facae49e6285a43b40fc70eef47813ba683` |
| `kor-travel-tokens-1.2.0.tgz` | 35581 | `018852912e4e7b5db2bd6cb2fca1132b233178e6a03b3466fc0464afa070e3d3` |
| `kor-travel-ui-1.2.0.tgz` | 334159 | `20e6b92d27b3f5fd0a510c8dce00977448ebc32a377aacfb20b3b96010809560` |
| `kor_travel_common-1.2.0-py3-none-any.whl` | 299689 | `7afb1140ac49937683331f0bad698257c2afbd6e58f2c3238480ba2b5a64e48e` |
| `kor_travel_common-1.2.0.tar.gz` | 597547 | `f4495b6842548b36e53bff24d128b5a95c29681a5868a15d2d6083e56fd678ac` |

[갱신 절차](frontend-artifact-update.md)에 따라 제작 커밋과 후속 카탈로그 커밋을 구분한다.
