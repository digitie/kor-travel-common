# Feature 공통 계약

Map·Pinvi·Transport·Weather가 장소·시설·관측 위치를 주고받을 때 사용할 공통 정의와 구현을 이곳에서 관리한다. 출발점은 Map의 결정적 식별자와 Feature 모델, 분류 정의다. 서비스 간 호출 없이도 같은 입력에서 같은 식별자를 얻어야 한다.

## 이관 범위

- 기존 식별자의 입력 순서·정규화·빈 값 처리와 예외를 보존한다. UUID와 외부 식별자는 원래 의미를 유지한다.
- 종류·생애주기·게시·품질, 좌표, 주소, 유형별 상세, 장소 분류와 참조 규칙을 공통 모듈에 둔다.
- Map은 공통 구현을 다시 내보내 기존 import를 보존한다. Transport는 시설 식별자와 좌표, Weather는 관측 위치의 좌표와 위치 참조, Pinvi는 저장·검색 결과와 서비스 응답을 해석하는 데 공통 코드를 쓴다.
- 각 서비스의 데이터베이스·권한·적재 정책과 관측값·가격 등 업무 데이터는 해당 서비스가 관리한다. Weather 위치 식별자나 Transport 자연키를 임의의 Map 장소 식별자로 바꾸지 않는다.

## 인수 기준

기존 Map의 고정 예제와 저장된 참조의 호환성을 검증하고, 네 서비스와 Concierge에서 동일한 Common 릴리스로 시험한다. 경계 좌표·누락·잘못된 입력·중복·주소와 종류별 상세·직렬화·문서와 생성 타입 일치를 확인한다. 검증 전에는 기존 경로를 제거하지 않는다.

## Python 1.10.0 소비 방법

`kortravelcommon.feature`에서 `validate_feature_ref`로 입력을 검사한다. 허용 길이는 1~256자이고 양끝 공백을 허용하지 않는다. UUID와 기존 문자열을 모두 원형대로 반환한다. 식별자 해석은 소유 서비스에서 수행한다. 새 식별자는 `make_feature_uuid`로 발급한다. `feature_uuid_from_legacy`는 과거 변환을 재현하는 용도로만 쓴다.

`GeoPoint(lon=127.1, lat=43)`는 세계 좌표의 유효성을 검사한다. 한국 장소용 Decimal 좌표인 `dto.Coordinate`와 적용 범위가 다르다. `GeoPoint.in_bounds`에는 날짜 변경선을 넘지 않는 사각형을 전달한다.

Concierge는 `kortravelcommon.feature.category.iter_categories`에서 장소 분류 제안 목록을 구성한다. 모델의 자유 응답과 저장 허용 여부는 앱이 관리한다. 관측소나 운송 시설의 외부 식별자는 기존 도메인을 따른다.

[Feature 모델](feature-model.md)과 [장소 분류 149개](category.md)를 함께 참조한다.

## 별칭 이관

Map과 Pinvi는 `kortravelcommon.feature.alias_map`의 `FeatureAliasMapRowV1`과 `feature_alias_map_merkle_root`로 저장된 별칭 목록을 대조한다. 행은 NFC 별칭과 소문자 하이픈 UUID, `legacy_feature_id` 종류로 구성한다. 중복은 거부한다. 기존 세대와 새 UUID가 섞여 있어도 정렬 순서와 결과가 일정하다.
[고정 예제](../../packages/py/kor-travel-common/tests/fixtures/feature-alias-map-v1-golden.json)는 Map의 4cbf0770 커밋을 기준으로 하며 앱별 시험에서도 기존 예제를 유지한다.
