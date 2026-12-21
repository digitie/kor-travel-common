# Feature 1.10.0 적용 기록

장소 분류 149개와 저장 식별자, 마커 표시 규칙을 한 패키지에서 관리한다. 좌표별 날씨는 Weather가, 교통 시설 상태는 Transport가 제공한다.

[공용 계약](../../architecture/feature-contract.md) · [제작 기록](../releases/py-1.10.0.md) · [이전 적용 보고서](../common-286/README.md) · [화면 비교 HTML](index.html)

## 병합 후 로컬 검증

2026년 12월 21일에 병합본을 고정하고 Ubuntu 26.04 WSL에서 시험했다. 항목별 선별 결과이며 전체 프로젝트 시험의 합계로 계산하지 않았다.

| 프로젝트 | 병합 커밋 | 확인한 범위 |
|---|---|---|
| Common | [dae61aeb84](https://github.com/digitie/kor-travel-common/commit/dae61aeb842829ba0107a42c097574122fa2cfeb) | Python 1.10.0 배포 파일을 다시 빌드해 해시를 대조했다. 설치한 패키지로 126건을 통과했다. |
| Weather | [5944422b1e](https://github.com/digitie/kor-travel-weather/commit/5944422b1ec64668cddb6601e46cc8dec32a9979) | 날씨 상세, 위치 해석, 서비스 상태 등 56건을 통과했다. |
| Transport | [bc721730a8](https://github.com/digitie/kor-travel-transport/commit/bc721730a8fed32053fe32f21ac202d7f5503222) | 시설 조회와 캐시 등 160건, 충전소 화면 단위 시험 58건과 브라우저 시험 15건을 통과했다. |
| Map | [d2e269f3e1](https://github.com/digitie/kor-travel-map/commit/d2e269f3e13b37d306bff9ac3eb52669a7f8d942) | 선별 시험 299건과 DB 통합 시험 54건을 통과했다. 기존 저장 키가 유지되고 대기 중이거나 실행 중인 교통 작업이 있으면 482 이관을 차단하는 동작을 확인했다. |
| Pinvi | [a8b78799ac](https://github.com/digitie/pinvi/commit/a8b78799ac6b2ea78c7acba18e115a93624d4268) | 단위 시험 1,245건과 DB 통합 시험 182건, 브라우저 시험 22건과 지도 캔버스 시험 90건을 통과했다. |
| Concierge | [44405f8087](https://github.com/digitie/kor-travel-concierge/commit/44405f8087a0c2f01f67ba84a8c20b1dcd25eebe) | 분류 제안과 장소 수집 등 28건을 통과했다. |
| Manager | [fe935c41a5](https://github.com/digitie/kor-travel-docker-manager/commit/fe935c41a573f7ec8304743b874be35c7a53f60a) | 후보 검증, 동시 실행 차단, Transport 설정 등 319건을 통과했다. |

Common 패키지의 제작 기준은 dae61aeb84, 로컬 연동 시험 기준은 078f5837fd다. 두 커밋의 Python 패키지 소스 트리는 같다.

합성 자료로 Pinvi에서 Transport 12개 경로와 Weather 4개 경로를 호출했다. 이 시험에서 Map 중계 요청은 0건이었다. Weather에는 PostgreSQL, Transport에는 SQLite와 메모리 캐시 대역을 사용했다.

별도 로컬 서버 시험에서 잘못된 인증 거부와 캐시 없이 DB로 처리하는 경로를 대조했다. 실제 Valkey에서 공간 인덱스를 지운 뒤 DB 대체 조회와 캐시 복구를 확인했다.

처음에는 합성 휴게소에 연결 주유소 코드와 시설 목록이 빠져 영역 조회에 실패했다. 두 값을 보완해 재시험하고 각각을 다시 뺐을 때 실패하는지도 확인했다. 브라우저 시험에는 합성 여행과 모의 응답을 사용했다.

화면 비교에는 합성 자료를 썼다. Pinvi의 이전 화면에서는 목록과 상세가 함께 보여 같은 비교 이미지를 두 곳에 사용했다.


## 운영 확인

2026년 12월 22일 08시 32분 KST 기준이다. Manager는 두 호스트, Concierge·Map·Pinvi는 N150, Weather·Transport는 Odroid에 배포했다. Map #1708과 Pinvi #947을 유지한다.

- **Concierge** N150에서 새 컨테이너 4개를 확인했다. 교체 대상 센서 3개의 활성 상태를 확인했다. PC와 모바일에서 관리자 설정과 바탕지도 전환을 확인했다.
- **Weather** Odroid에서 세 컨테이너를 확인했다. 인증 거부와 날씨 조회, 내부와 외부 웹 자산 14개의 일치, PC와 모바일의 행정구역 경계를 확인했다.
- **Transport** Odroid에서 운영 API 12개 경로와 관리자 충전소 검색 및 충전기 상세를 확인했다. PC와 모바일에서 Fuel 지역 경계와 가격 순위, EV 목록과 상세, 마커 선택, 지도 범위 재검색을 확인했다.
- **EV 웹** 정적 자원 디렉터리 권한을 복구하고 동일 커밋에서 웹 이미지를 캐시 없이 다시 빌드했다. ARM64 에뮬레이션에서 HTTP 시험만 768MiB로 실행했다. 운영은 512MiB를 유지했고 두 차례 관측에서 재시작과 메모리 부족 종료가 없었다. 시험 도구가 지도 타일을 차단하자 오류 안내가 마커를 가렸다. 실제 VWorld 타일로 재시험해 PC와 모바일 모두 통과했다.
- **확인한 제약** 세 서비스의 비밀번호 변경 기능은 저장소 미구성으로 HTTP 503을 반환했다. 로그인과 조회는 통과했다. EV 검색은 운영에서 약 20초 걸린 사례가 있었다. Fuel 행정구역 경계는 첫 응답이 비었고 재시험에서 확인했다.
- **Manager** Odroid와 N150에 #751을 설치했다. 두 호스트에서 백엔드 교체와 프론트엔드 프로세스 유지, 다른 앱의 컨테이너와 버전이 유지됐음을 확인했다. 기존 컨테이너가 참조하는 이전 릴리스 파일을 보존했다. N150에서 Map·Pinvi 컨테이너 6개와 DB, 스케줄과 센서 85개를 교체 전후에 대조했다.
- **전용 캐시** Odroid에서 Transport 백엔드, 게이트웨이를 차례로 교체했다. 인증 없이 캐시에 접근하면 거부됐고 내부 API 12개 경로 시험이 통과했다. Fuel과 EV의 목록 및 상세를 두 번 조회했을 때 응답이 같았다. 두 번째 조회 구간의 적중 증가량은 각각 4회와 5회, 미스와 추가 쓰기 증가량은 0회였다. 전용 인스턴스 집계이므로 개별 요청별 적중률을 의미하지 않는다.
- **사전 적재** 캐시 요청당 최대 64개 키로 나눠 Fuel 11,924곳을 확인했다. EV는 첫 시도에서 240초 제한에 걸렸고 다음 시도는 90,112곳에서 정기 저장과 겹쳐 중단됐다. 정기 저장 후 900초 한도로 다시 실행해 101,392곳을 끝까지 순회하고 각 묶음의 적재를 확인했다. 충전소 수는 운영 DB 집계와 일치했고 충전기는 530,259개였다. 캐시 유효 기간은 600초다. 순회 건수에는 이미 적재된 값도 포함되며 동시에 상주한 건수와 다르다. 재시작, 메모리 부족 종료, 퇴거는 없었다. EV와 Fuel 모두 PC와 모바일에서 지도와 상세를 다시 확인했다.
- **N150** Pinvi가 이미 사용하던 교통 조회 설정을 새 이름으로 분리했다. 무인증과 잘못된 인증은 404, 정상 인증은 200을 확인했다. 상태 조회가 한 차례 12.1초 걸렸다. 별도 시험에서 6종의 최신 상태와 요청 18건, 잘못된 접근 거부 6건을 확인했다. Pinvi의 실제 요청 대기 한도 10초를 넘는 첫 조회는 지연될 수 있다.
- **Weather 관측 검증** 04시 06분에 현재값 집계의 원천 수집 시각은 약 22시간 35분 전이었다. 3시간 기준을 넘어 지연 표시가 유지됐다. 캐시 작성기는 약 23분 전에 같은 세대를 확인했다. 서울 시험 지점의 기온은 약 2시간 6분 전 시점의 값이며 약 45분 전에 알려졌다. 마커 20개 모두 숫자 기온이 있었다. 가장 오래된 기온의 대상 시각은 약 5시간 6분 전이었다.
- **직결 사전 시험** N150에서 Weather 조회 3건, 최근 3시간 내 기온을 확인한 마커 7개, Transport 조회 18건과 두 서비스의 접근 거부 8건을 확인했다. 캐시 갱신 근거가 없는 DB 대체 응답만으로는 이번 시험을 통과할 수 없다. Map도 정상 인증 200과 두 가지 거부 401을 확인했다. 리다이렉트는 없었다.
- **Map·Pinvi 후보** Ubuntu 26.04 WSL2의 ext4에서 amd64 이미지 7개를 빌드하고 격리 환경에서 Dagster 스케줄과 센서 정의 66개를 확인했다. 후보의 DB 버전은 Map 482와 Pinvi 0117이다. N150에서 기존 태그와 분리해 7개를 등록하고 빌드한 이미지 ID, 전송 파일의 해시와 양쪽 검증 기록을 대조했다. 운영 컨테이너 6개의 ID와 재시작 횟수는 교체 전과 같았다.
- **스케줄과 센서** 교체 전 N150은 전체 85개 중 71개가 활성 상태였다. 활성 스케줄 54개와 센서 17개를 합친 수로 Map 60개, Pinvi 8개, Concierge 3개다. Odroid는 전체 65개 중 60개가 활성 상태였다. 활성 스케줄 50개와 센서 10개를 합친 수로 Weather 27개, Transport 30개, Geo 3개다. 교체 전 비활성 항목은 각각 14개와 5개였다. 개별 작업의 실행 성공 여부는 별도로 확인해야 한다.
- **전송 복구** 처음에는 호스트 간 시각 차이로 사전 검사가 거부돼 양쪽에서 유효한 시각까지 기다렸다. 첫 이미지 수신 중 디스크 부하 대기 한도를 넘었다. 후보 이미지가 하나도 등록되지 않았음을 확인하고 별도 기록을 남겨 다시 전송했다. 임시 파일을 8MiB마다 디스크에 기록하고 부하가 잦아들면 진행했다. 수신 재개 시험 21건과 별도 전환 도구 시험 15건을 통과했다. 마지막 관측에서 N150의 디스크 사용률은 약 89.6%였다.
- **기존 서비스 확인** Map의 기존 C7 실행 설정을 유지했다. Pinvi 자료의 읽기 전용 연결과 파일 두 개를 대조하고 기존 API에서 문서 73,587건, 미디어 71,418건과 상세 카드 2건을 확인했다. 상태 확인 3건과 양쪽 로그인 화면 응답은 모두 HTTP 200이었다.
- **N150 동시 교체** 기존 유효 세션의 만료를 기다리지 않고 쓰기 상태를 확인한 뒤 진행했다. Manager가 Map과 Pinvi를 교체했고 경고 없이 완료했다. 컨테이너 6개가 정상이다. 별도 검증기가 완료 기록을 남기지 않았다. 원래 시각과 관리자 변경 전 원본 표본은 복원할 수 없었다. 07시 05분에 여행, 여행일, 여행지 테이블의 누적 쓰기 횟수가 교체 전과 같았고 7초 간격의 두 표본에서 쓰기 중인 연결이 없었다. 이는 전체 데이터 대조 결과와 구분한다.
- **검증 중단과 복구** 기존 확인 도구가 Map API와 Dagster의 이미지 버전, API의 DB 버전 변경을 설정 차이로 판정했다. 새 이미지와 482를 직접 확인하고 이 두 항목만 이전 값으로 환산하자 기존 보호 항목과 모두 일치했다. 배포와 DB 변경을 다시 실행하지 않았다. 버전 고정 및 호환성 검사, Manager 점검용 로그인과 로그아웃의 감사 순서, 사용자·여행 테이블의 누적 쓰기 횟수를 확인했다. 운영 상태를 두 번 더 대조해 별도의 복구 기록을 남겼다. 최초 검증 실패 기록을 보존했다.
- **신규 월간 자료** 07시 19분에는 월간 6종의 자료 번호 12개 모두 적재 이력이 없었다. 이후 산림복지 16건, 지질명소 243건, 강문화관 5건을 저장했다. 공간 검색 조건을 충족한 건수는 각각 15건, 242건, 2건으로 총 259건이다. 나머지 5건은 좌표가 없었다. 산림복지 2건은 충돌 표시도 있어 별도로 본다.
- **Pinvi 자료와 직결 확인** 읽기 전용 자료를 연결해 Pinvi API 하나만 교체하고 다른 5개 컨테이너가 유지됐음을 확인했다. 문서 73,587건, 미디어 71,418건과 상세 카드 2건을 확인했다. 공개·내부 웹 파일 24개와 CORS를 대조했다. 교통 상태 첫 조회는 8.34초였다. Weather 조회 3건, 기온 마커 18개, Transport 조회 18건 및 접근 거부 8건을 확인했다.
- **날씨 마커 설정** 첫 브라우저 시험이 탐색 지도의 날씨 마커에서 멈췄다. Pinvi 운영 환경에서 해당 스위치가 설정되지 않아 기본값인 꺼짐이 적용된다. 비활성 계약은 빈 목록이다. Pinvi 내부에서 운영 Weather를 조회해 20개 마커로 변환했으며 화면에 표시된 건수와 구분한다.
- **PC·모바일 실측** 운영 웹에서 저장 여행의 날씨 시각과 지연 표시, 주유소 근접·지도 영역 조회, 마커 선택과 상세를 확인했다. 별도 관측기에서 대조용 호출 6건과 마지막 분류 조회의 200 응답을 확인했다. 관측 구간에 Map을 거친 날씨·교통 조회는 0건이었다. 첫 관측 결과는 터미널에서 손실돼 폐기했다. 다음 관측에서는 터미널 줄바꿈에 따른 공백과 중복 글자를 제거하고 원래 지문과 검증값을 대조했다.
- **첫 조회 지연** 색인을 새로 만들 때 교통 상태 조회가 3.024초, 모바일 지도 영역 조회가 3.017초에 도달해 Pinvi가 레이어를 표시하지 못했다. 앞서 기록한 10초는 내부 HTTP 읽기 한도다. 상태와 경계 조회에는 별도로 3초 제한이 적용된다. 예열 뒤 6종의 신선도와 화면 시험을 통과했다. 색인이 만료되거나 원본이 갱신되면 지연이 다시 발생할 수 있다.
- **정기 작업 재개** N150의 스케줄·센서 66개 중 53개를 복원했다. 첫 관리자 로그인 응답 검사에서 중단한 시도는 수집을 요청하지 않았다. 이후 새 로그인으로 요청한 산림복지, 지질명소, 강문화관은 각각 1회 성공했다.
- **중단한 수집** 찾아가는 양조장은 명단 갱신 권한 오류로 한 실행에서 최초 시도와 재시도 3회가 모두 실패했다. 수집 자료와 명단 항목은 0건이다. 재전송하지 않고 월간 실행을 중단 상태로 유지했다. 100대 명산이 포함된 코스 6종도 같은 명단 갱신 경로를 사용하므로 실행하지 않았다. Map #1709에 오류와 수정 후보를 남겼다. 후보에서 로컬 시험 96건과 독립 리뷰 2건을 통과했지만 병합하거나 배포하지 않았다.
- **개선용 Draft PR** Transport #454에 교통 레이어 첫 조회 지연을, Manager #752에 Concierge·Weather·Transport의 비밀번호 변경 준비 상태를 기록했다. 운영 계정이나 설정은 변경하지 않았다.

아래 화면 14쌍은 합성 데이터로 만들었다. 이미지를 열면 원본 크기로 볼 수 있다.

## 프로젝트별 변경 범위

| 프로젝트 | 변경 |
| --- | --- |
| [Map #1707](https://github.com/digitie/kor-travel-map/pull/1707) | 교통 적재 6종과 조회 중계를 종료하고 기존 저장 장소를 보존한다. |
| [Map #1708](https://github.com/digitie/kor-travel-map/pull/1708) | 기존 가져오기 경로와 저장 키를 유지하면서 모델과 분류를 Common에서 읽는다. |
| [Weather #416](https://github.com/digitie/kor-travel-weather/pull/416) | 저장된 좌표로 날씨를 일괄 조회하고 관측 지점의 식별자와 표시 필드를 공용 계약에서 읽는다. |
| [Transport #453](https://github.com/digitie/kor-travel-transport/pull/453) | 주유소·휴게소·돌발·공항 등의 상태를 직접 제공한다. Fuel과 EV는 전용 캐시를 사용한다. |
| [Pinvi #946](https://github.com/digitie/pinvi/pull/946) | 기본 날씨와 상세를 Weather에서 조회한다. 날씨 인증 오류가 여행 조회를 막지 않게 분리했다. |
| [Pinvi #947](https://github.com/digitie/pinvi/pull/947) | 교통 검색과 상태·상세를 Transport로 연결하고 저장된 장소 식별자를 보존한다. |
| [Concierge #362](https://github.com/digitie/kor-travel-concierge/pull/362) | 조사에 쓰는 분류 사본을 없앴다. 기존 마이그레이션은 보존한다. |
| [Manager #751](https://github.com/digitie/kor-travel-docker-manager/pull/751) | Transport API 전용 캐시와 Pinvi 조회 게이트웨이의 설정·복구 경로를 추가한다. |

## Transport 관리자

충전소 검색과 충전기별 상태

| 화면 | 변경 전 | 변경 후 |
| --- | --- | --- |
| 1440 px | [변경 전](screens/transport-ev-1440-before.png) | [변경 후](screens/transport-ev-1440-after.png) |
| 390 px | [변경 전](screens/transport-ev-390-before.png) | [변경 후](screens/transport-ev-390-after.png) |

## 공개 충전소 지도

가로 화면에서 충전소 상세와 검색 결과가 없을 때의 화면

| 화면 | 변경 전 | 변경 후 |
| --- | --- | --- |
| 667 × 375 px · 상세 | [변경 전](screens/transport-public-ev-667x375-detail-before.png) | [변경 후](screens/transport-public-ev-667x375-detail-after.png) |
| 667 × 375 px · 검색 결과 없음 | [변경 전](screens/transport-public-ev-667x375-empty-before.png) | [변경 후](screens/transport-public-ev-667x375-empty-after.png) |
| 334 × 188 px · 상세 | [변경 전](screens/transport-public-ev-334x188-detail-before.png) | [변경 후](screens/transport-public-ev-334x188-detail-after.png) |
| 334 × 188 px · 검색 결과 없음 | [변경 전](screens/transport-public-ev-334x188-empty-before.png) | [변경 후](screens/transport-public-ev-334x188-empty-after.png) |

## Pinvi 웹

지도 위에서 목록과 상세 사이를 이동하는 과정

| 화면 | 변경 전 | 변경 후 |
| --- | --- | --- |
| 1440 px · 목록 | [변경 전](screens/pinvi-mobility-web-1440-before.png) | [변경 후](screens/pinvi-mobility-web-1440-after.png) |
| 1440 px · 상세 | [변경 전](screens/pinvi-mobility-web-1440-detail-before.png) | [변경 후](screens/pinvi-mobility-web-1440-detail-after.png) |
| 390 px · 목록 | [변경 전](screens/pinvi-mobility-web-390-before.png) | [변경 후](screens/pinvi-mobility-web-390-after.png) |
| 390 px · 상세 | [변경 전](screens/pinvi-mobility-web-390-detail-before.png) | [변경 후](screens/pinvi-mobility-web-390-detail-after.png) |
| 320 px · 목록 | [변경 전](screens/pinvi-mobility-web-320-before.png) | [변경 후](screens/pinvi-mobility-web-320-after.png) |
| 320 px · 상세 | [변경 전](screens/pinvi-mobility-web-320-detail-before.png) | [변경 후](screens/pinvi-mobility-web-320-detail-after.png) |

## Pinvi 모바일

모바일 컴포넌트의 목록과 상세 예시

| 화면 | 변경 전 | 변경 후 |
| --- | --- | --- |
| 390 px · 목록 | [변경 전](screens/pinvi-mobility-mobile-390-before.png) | [변경 후](screens/pinvi-mobility-mobile-390-after.png) |
| 390 px · 상세 | [변경 전](screens/pinvi-mobility-mobile-390-detail-before.png) | [변경 후](screens/pinvi-mobility-mobile-390-detail-after.png) |
