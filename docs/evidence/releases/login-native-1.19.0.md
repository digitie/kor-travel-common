# Android 로그인 모듈과 모바일 정책

[PinVi #1020](https://github.com/digitie/pinvi/pull/1020)에서 UI 1.19.0의 로그인 클라이언트를 쓰면 모바일 런타임 경로에 웹 UI와 Radix가 포함됐다. 직접 참조를 추가해도 모바일 정책이 웹 UI를 거부한다. [Transport #500](https://github.com/digitie/kor-travel-transport/pull/500)의 Fuel에도 같은 위험이 있다.

## 적용 기준

- 카탈로그의 파일 이름과 SHA-512를 확인한 UI 배포본만 입력으로 쓴다.
- 로그인 클라이언트와 형식 선언, Expo 설정, Android 원본, 라이선스만 가져온다. 웹 런타임과 Radix 의존성은 가져오지 않는다.
- 앱에서 사용 중인 파일과 배포본을 바이트 단위로 대조한다. 웹 전용 패키지 금지와 잠금 검사는 유지한다.
- 병합 전에 두 앱의 Expo 연결에서 로그인 모듈이 한 번만 잡히는지 확인한다.
