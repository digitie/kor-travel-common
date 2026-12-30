# Common 적용 현황

[제작본 #372](https://github.com/digitie/kor-travel-common/pull/372) `87faca4454f0f3561c6d56c869acbaf27477e60c`와 [정책·카탈로그 #376](https://github.com/digitie/kor-travel-common/pull/376) `27b878aba72911037e67d093e4f17a7f1b2ff7be`를 분리했다. 소비자별로 사용하는 패키지만 고정했다.

## 앱별 로컬 검증

| 프로젝트 | 변경 범위 | 프론트 단위 | 브라우저 | PR 상태 |
|---|---|---:|---:|---|
| [Map #1746](https://github.com/digitie/kor-travel-map/pull/1746) | 공개 장소 정보 수신과 지도 상세 | 658 | 60 | 병합 `b7085e10d5` |
| [PinVi #1003](https://github.com/digitie/pinvi/pull/1003) | 장소 정보 송신과 일정 삭제, 첨부·권한·충돌 | 2,296 | 357 | 병합 `f4253b9c48` |
| [Weather #440](https://github.com/digitie/kor-travel-weather/pull/440) | 기상특보 시각과 지도 마커 | 668 | 55 | 병합 `b76b303506` |
| [Transport #491](https://github.com/digitie/kor-travel-transport/pull/491) | 관리·EV·유가 지도·MCP 위젯 | 1,372 | 82 | 병합 `78a3908699` |
| [Geo #745](https://github.com/digitie/kor-travel-geo/pull/745) | 역할 오류와 지도 상세 | 579 | 74 | 병합 `ad55b10766` |
| [Forest #63](https://github.com/digitie/kor-travel-forest/pull/63) | 숲 지도와 채움률 | 444 | 125 | 병합 `02a3eaa0cc` |
| [Concierge #381](https://github.com/digitie/kor-travel-concierge/pull/381) | 장소 영업시간과 저장 용량 | 625 | 76 | 병합 `8bc45d52d5` |
| [Manager #795](https://github.com/digitie/kor-travel-docker-manager/pull/795) | 수집 센서 교체 사전 검사 | 138 | 32 | 병합 `635126d689` |
| 합계 | 8개 프로젝트 | 6,780 | 861 | |

Ubuntu-26.04 WSL2의 ext4에서 실행했다. 앱별 변경 범위에서 통과한 건수로, 재시도와 별도 장애 재현은 더하지 않았다. 브라우저 범위는 PR마다 다르며 실제 휴대전화의 시스템 손짓과 음성 안내는 포함하지 않았다.

## 공용 패키지와 확인 범위

- Common Python은 PostgreSQL 18을 포함해 4,668건을 통과했다. Weather 수집 결과 태그는 이전과 같은 순서로 전체 560건이 통과했다.
- 공용 브라우저 시험은 세 엔진에서 981건 통과, 43건 생략이다. 앱별 브라우저 시험과 구분했다.
- 로그인과 메뉴 색, 감지기 수집 두 화면을 소유자가 승인했다. 로그인·첫 비밀번호 등은 엔진별 240개 조건에서 가로 넘침이 없었다. 첫 비밀번호의 Manager 표본에는 공용 예제를 사용했다.
- 배포 환경에서 앱별 권한에 따른 메뉴 표시와 실행 중인 센서의 교체·복구를 실측해야 한다. Manager를 먼저 반영한 뒤 Transport를 교체한다. 원복도 이전 센서의 정지·실행 상태를 보존해야 한다.

## 배포 파일

[tokens-v1.18.0](https://github.com/digitie/kor-travel-common/releases/tag/tokens-v1.18.0) · [toast-v1.18.0](https://github.com/digitie/kor-travel-common/releases/tag/toast-v1.18.0) · [ui-v1.18.0](https://github.com/digitie/kor-travel-common/releases/tag/ui-v1.18.0) · [py-v1.19.0](https://github.com/digitie/kor-travel-common/releases/tag/py-v1.19.0)

## 통합 시험과 후속 수정

아래 수치는 앞 표와 일부 시험이 겹치므로 합계에 더하지 않았다.

- Map 관리자 화면은 브라우저 시험 377건을 통과했다.
- [Geo #747](https://github.com/digitie/kor-travel-geo/pull/747)에서 첫 로딩과 지도 이동 중 인증 오류가 해소되면 안내를 지운다. 단위 시험 584건, 브라우저 시험 53건을 통과했고 Chromium 전용 동작 1건은 Firefox에서 생략했다.
- Transport 관리·유가·EV 화면은 579건 중 576건을 통과했고 3건을 생략했다. 폐기된 SQLite 경로를 남기는 조건에서 Dagster 복구 시험의 실패를 재현했다. 두 후보의 저장소를 격리한 뒤 재현 시험과 관련 122건이 통과했다. 운영 수집 코드는 이 수정에서 바꾸지 않았다.
- Pinvi는 같은 장소를 여러 날에 넣었을 때 선택한 일정 항목만 지운다. 원본 POI와 다른 일정은 남는다. [계정 단추 후속 #1005](https://github.com/digitie/pinvi/pull/1005)는 관리자 화면의 글자 대비 보완이다.
- Common 관리 메뉴 검사에 상수 별칭과 조건 분기, 구조 분해를 추가했다. 실제 앱 8건과 잘못된 설정 8건을 구분했다. 최종 도구 시험은 Node 118건 통과, Python 828건 중 827건 통과와 Windows 8.3 경로 시험 1건 생략이다.

## 적용 뒤 확인

공용 묶음 발행과 소비 앱의 main 병합을 확인했다. 실제 단말에서의 iPhone 손짓과 화면 낭독, 운영 계정별 메뉴, 센서의 전환·원복, 운영 환경의 지연 시간은 별도 검증 대상이다. 수집 주기를 편집할 때 같은 CPU에 부하를 주면 30회 중 9회가 2초를 넘었다.
