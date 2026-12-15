# 운영 콘솔 1.2.0 제작 기록

대상 변경은 그룹 1 #200, 그룹 2 #201, 그룹 5 #202와 관리자 로그인 #204, 지도 #205, 주소와 검색 #206, 관리자 셸 #207, 실행별 보류 #208, AI 검색과 설정 #209이다. Common #203 제작 커밋 `786849af9df78b69ff38a9521f3c4a03e09f177d`의 [main 제작본](https://github.com/digitie/kor-travel-common/actions/runs/49548808141/artifacts/16884491170)과 독립 제작 팩을 바이트 단위로 대조했다.
ZIP 해시는 `sha256:db73b550b81c903cb8a515239aa37118a9a9b82f1dc04eec5a9cc67229a3e979`이다. SOURCE_SHA, SHA256SUMS, SHA-512 SRI, GPL-3.0-or-later 라이선스와 고지 파일을 확인했다.
Python #203의 제작 커밋은 `786849af9df78b69ff38a9521f3c4a03e09f177d`, 패키지 트리는 `827889dfed7d19de6d2e53e9cdac8b772593bae7`이다.
Python 소스의 [main 검사](https://github.com/digitie/kor-travel-common/actions/runs/49548808141)와 별도로 두 제작 디렉터리의 wheel과 sdist 바이트, 배포 파일과 Git 트리를 대조했다. 이 기록은 후보 제작 증빙이며 공개 결과는 별도로 기록한다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.2.0.tgz` | 19520 | `c1779662eb85cec638d8ac253cf48facae49e6285a43b40fc70eef47813ba683` |
| `kor-travel-tokens-1.2.0.tgz` | 35542 | `05adbb66c2de37c2cb43ebadbe9f488d9cc4a27ecdb44be1fb06c49c2431249f` |
| `kor-travel-ui-1.2.0.tgz` | 334152 | `559a0ad0c94d49bebf90541da878ac95196699e5cf5fac232202c5c4f26fe879` |
| `kor_travel_common-1.2.0-py3-none-any.whl` | 299689 | `475430fef3f45c47b341be7723f94fc6f74b6fcfc5eb35ebe9b9926f8e0fc0b9` |
| `kor_travel_common-1.2.0.tar.gz` | 597570 | `b914dc3e45f847809d23e04e0faa051bf4d4d7dc0b0215493f8a82523f970e0d` |

[갱신 절차](frontend-artifact-update.md)에 따라 제작 커밋과 후속 카탈로그 커밋을 구분한다.
