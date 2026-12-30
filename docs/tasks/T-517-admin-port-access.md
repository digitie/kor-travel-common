# T-517 관리 화면의 접속자 주소 설정과 로그인 실패 제한 통일

- 상태: IN_PROGRESS
- 우선순위: P2
- Gate: 앱 로그인 시험
- 선행: 없음
- 외부 선행: 앱별 공용 로그인 적용 PR

소유자가 2026-12-23에 시작을 승인했다. 공용 부분은 [T-224](T-224-ui-admin-server-session.md)와 함께 냈고, 앱은 다음 공용 UI 버전을 적용하는 PR에서 바꾼다.

## 배경

관리 화면은 리버스 프록시 뒤에서 도메인으로 제공한다. 로그인 실패를 접속자별로 세려면 프록시가 전달한 주소를 읽는 규칙이 앱마다 같아야 한다.

## 원칙

- 접속자 주소는 `@kor-travel/ui/admin-request`의 `parseTrustedProxyHops`와 `trustedClientIp`로만 정한다. 앱에서 `X-Forwarded-For`를 직접 읽지 않는다.
- 프록시를 거치는 단 수를 모르면 0으로 둔다.
- 코드 PR에서는 단 수의 값을 바꾸지 않는다. 값은 서버마다 확인한 뒤 배포 설정에서 정한다.

## 범위

대상은 Map, Concierge, Geo, Transport, Weather, Forest, PinVi의 관리 화면이다. Manager는 서버 코드를 그대로 두고 [관리자 표준 §4](../standards/admin-console.md#4-로그인)의 규칙만 맞춘다.

1. **설정 통일:** 앱의 설정 이름을 아래 표의 정수 단 수 하나로 맞춘다. 새 이름이 비었을 때만 옛 이름을 읽는다(`trustedProxyHopsSetting`). 옛 참·거짓 값은 `parseTrustedProxyHops`가 읽는다.
2. **표준:** 정한 규칙은 [관리자 표준 §4](../standards/admin-console.md#4-로그인)에 있다. 새 앱 템플릿의 기본값은 0으로 둔다.
3. **서버 설정:** 서버마다 확인할 항목과 결과는 Manager 운영 담당이 관리한다. 운영 상태는 이 공개 저장소에 적지 않는다.

| 앱 | 새 이름 | 새 이름이 비었을 때 읽는 옛 이름 |
|---|---|---|
| Map | `KOR_TRAVEL_MAP_UI_TRUSTED_PROXY_HOPS` | `KOR_TRAVEL_MAP_UI_TRUST_PROXY_HEADERS` |
| Concierge | `KTC_UI_TRUSTED_PROXY_HOPS` | `KTC_UI_TRUST_FORWARDED_IPS` |
| Geo | `KTG_UI_TRUSTED_PROXY_HOPS` | 없음 |
| Transport | `TRANSPORT_UI_TRUSTED_PROXY_HOPS` | `TRANSPORT_UI_TRUST_PROXY` |
| Weather | `WEATHER_UI_TRUSTED_PROXY_HOPS` | `WEATHER_UI_TRUST_PROXY` |
| Forest | `FOREST_UI_TRUSTED_PROXY_HOPS` | `FOREST_UI_TRUST_PROXY` |
| PinVi | `PINVI_ADMIN_UI_TRUSTED_PROXY_HOPS` | 없음 |

앱이 새 이름을 읽는 버전으로 바뀔 때까지 Manager는 두 이름을 모두 넘긴다.

## 수용 기준

- [ ] 도메인으로 접속하면 모든 관리 화면이 열리고 로그인된다.
- [x] 여섯 앱이 새 이름을 읽고, 옛 이름만 있을 때도 같은 값으로 동작한다.
- [ ] 접속 기록의 주소와 실패 제한을 서버마다 확인한다.

## 2026-12-30 통합 검증

공용 UI 후보를 빌드해 네트워크를 분리한 임시 환경에서 55건을 통과했다.

- 설정 전환 대상 6개 앱에서 각각 8건을 확인했다. 옛 이름이 있는 5개 앱은 새 이름이 비어야 옛 값을 읽었다. 새 값 0과 잘못된 값은 옛 참 값보다 우선해 전달 헤더를 무시했다. Geo는 정수만 받았다. PinVi는 옛 이름이 없는 별도 설정을 쓴다.
- 표의 7개 앱에서 각각 임시 SQLite 계정으로 2단 전달 경로를 시험했다. 맨 앞 주소만 바꿔도 기록은 오른쪽 두 번째 주소로 같았다. 다섯 번의 401 뒤 같은 주소의 올바른 로그인은 429와 양수 `Retry-After`를 받았고 쿠키가 없었다. 다른 주소에서는 200과 세션 쿠키를 받았다.
- 앞 여섯 앱은 앱의 설정 함수와 제한 저장소를 공용 처리기에 연결했다. 출처와 세션은 시험용이고 감사 이벤트를 메모리에서 받았다. Weather는 개발용 메모리 경로다. PinVi는 앱 로그인 처리기와 내부 API 대역이 받은 감사 본문까지 확인했다.
- 공용 `admin-auth.test.ts`에서 시계를 고정했다. 주소별 제한의 재시도 값이 600초에서 1초가 되고 600초에 풀렸다. 0단, 전달 경로 부족, 잘못된 주소는 감사 주소가 모두 비고 같은 한도에 합산됐다. 여러 계정 모드에서 성공을 섞어도 20회 실패 뒤 429가 됐고 60초에 풀렸다. 주소 불명 시 거절하도록 설정한 앱에는 공유 한도를 적용하지 않는다.

실제 도메인 로그인과 서버별 프록시 단 수, 감사 주소, 실패 제한은 운영 담당 확인 전까지 열어 둔다. 이 시험은 운영 서버에 접속하지 않았다.
