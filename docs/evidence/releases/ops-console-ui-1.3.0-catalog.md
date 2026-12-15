# 운영 콘솔 1.3.0 제작 기록

운영시간과 AI 구조화 응답, 지도와 관리자 화면, 서버 인증 공통 함수가 대상이다. Common #213 제작 커밋 `52fab28e32f3caa629ef3532165cb8e02c93fe7b`의 [main 제작본](https://github.com/digitie/kor-travel-common/actions/runs/49670968909/artifacts/16942670833)과 독립 제작 팩을 바이트 단위로 대조했다.
ZIP 해시는 `sha256:cb6cdb2eb4c3cc7b0245b138764a7aca1a4388e36b75248ce0bac4eee2edf6ab`이다. SOURCE_SHA, SHA256SUMS, SHA-512 SRI, GPL-3.0-or-later 라이선스와 고지 파일을 확인했다.
Python #213의 제작 커밋은 `52fab28e32f3caa629ef3532165cb8e02c93fe7b`, 패키지 트리는 `7d46dceeaecf5c24d5b018672b8a76545219015b`이다.
Python 소스의 [main 검사](https://github.com/digitie/kor-travel-common/actions/runs/49670968909)와 별도로 두 제작 디렉터리의 wheel과 sdist 바이트, 배포 파일과 Git 트리를 대조했다. 이 기록은 후보 제작 증빙이며 공개 결과는 별도로 기록한다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.3.0.tgz` | 19520 | `bd650964fe76ad3c555a60f6aca36aac6a746880e483fc4d4a0f2e539faea52e` |
| `kor-travel-tokens-1.3.0.tgz` | 35581 | `fb25be0f5edcd0c3a4d7d8b53d768dd27451f5b3fa719e9519f1888e8ad015dd` |
| `kor-travel-ui-1.3.0.tgz` | 343817 | `2c5277925bda6747991f4d59ab4455ec8ddd23339e7d794a269486731e799f4e` |
| `kor_travel_common-1.3.0-py3-none-any.whl` | 307636 | `fc3538f61bbf9da010fb8fd92a533448da85fe4e37c4f3e2ee120f562f921800` |
| `kor_travel_common-1.3.0.tar.gz` | 608354 | `ebbe7c97c09df079c2fac858e29102d889c3d61e7287d9b83b647e4ad18ce57b` |

[갱신 절차](frontend-artifact-update.md)에 따라 제작 커밋과 후속 카탈로그 커밋을 구분한다.
