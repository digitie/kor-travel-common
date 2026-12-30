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

앱이 새 이름을 읽는 버전으로 바뀔 때까지 Manager는 두 이름을 모두 넘긴다.

## 수용 기준

- [ ] 도메인으로 접속하면 모든 관리 화면이 열리고 로그인된다.
- [ ] 여섯 앱이 새 이름을 읽고, 옛 이름만 있을 때도 같은 값으로 동작한다.
- [ ] 접속 기록의 주소와 실패 제한을 서버마다 확인한다.

## 2026-12-30 통합 검증

6개 앱의 새 설정과 전달 주소 처리를 포함해 격리 시험을 했다. 원래 이름이 있는 5개 앱의 빈 값 대체와 0을 지정한 경우, 잘못된 값의 우선 처리와 Geo 정수 형식 검사를 확인했다. 도메인 경유 로그인과 실제 주소별 실패 제한을 운영 경로에서 확인해야 한다.
