# UI·tokens·toast 1.18.2 제작 기록

[Common #395](https://github.com/digitie/kor-travel-common/pull/395)의 병합 커밋 `f7859f38624430f0a101bb69ff90ea9930060ec4`으로 [main 제작 작업](https://github.com/digitie/kor-travel-common/actions/runs/52777341307)을 실행했다. 세 파일의 제작 커밋, ZIP과 패키지 해시, 설치 무결성을 대조했다. WSL Ubuntu-26.04에서 만든 파일과 바이트가 같다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.18.2.tgz` | 15,381 | `24fbe17af52d0c576979e96c2f298f31e367f9599a897ace5f884073e14e9fd1` |
| `kor-travel-tokens-1.18.2.tgz` | 36,650 | `21960ef5599534ee3bd9e0007a6a5e9f8b9dc76d40c4ccddb0d966c8eb6f8f04` |
| `kor-travel-ui-1.18.2.tgz` | 703,123 | `b5a391553bedd8a60d85ed416679d54846feaaa8bbfa9fd9db8f6419a033dc11` |

## 적용 순서

1. [Python 1.19.3](py-1.19.3.md)과 프런트엔드 제작본의 원장, 잠금 파일과 CI 정책을 함께 고정한다.
2. 외부 읽기 키를 쓰는 앱은 관리자·내부 서비스와 사용자 로그인 경로를 별도로 확인한다. 기존 헤더 키의 호환성, 허용 사이트, 만료·폐기, 중복 전달 거절을 확인한다.
3. 배포 시 이전 앱 이미지와 그에 맞는 설정을 보관한다. 복귀 시 데이터베이스 버전 호환성과 기존 로그인 경로를 확인한다.
