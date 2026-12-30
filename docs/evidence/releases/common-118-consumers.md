# Common 1.18.0과 Python 1.19.0 적용 검증

[제작본](https://github.com/digitie/kor-travel-common/pull/372) 기준으로 [정책과 카탈로그](https://github.com/digitie/kor-travel-common/pull/376)를 검증 중이다. 적용 기준은 각 앱에 필요한 패키지와 공통 계약이다.

## 관리 메뉴 검사

[관리 메뉴 기준](../../tasks.md)의 T-511을 대조했다. 기존 검사기는 JSX 문자열만 읽는다. 8개 앱이 서비스 이름을 상수로 전달하므로 브라우저에서 올바르게 표시돼도 검사기는 거부한다. 상수 선언을 확인하고, 다른 서비스 이름 및 동적 입력은 계속 거부하는 시험이 필요하다.
