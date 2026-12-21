# Feature 모델

[공용 계약](feature-contract.md)에서 제공하는 `kortravelcommon.feature.dto.Feature`는 장소·행사·안내·경로·영역과 가격·기상 참조를 직렬화한다. [Map의 기존 사양](https://github.com/digitie/kor-travel-map/blob/4cbf0770fea21b97e71168590ce1fda810d7402e/docs/architecture/feature-model.md)에서 저장과 적재에 종속되는 부분은 Map에 둔다.

## 공개 필드

| 필드 | 용도 |
| --- | --- |
| `feature_id` | 저장 참조. UUID와 레거시 별칭을 구분한다. |
| `provider_natural_key` | 공급자가 제공한 원본 키 |
| `kind` | 아래의 FeatureKind 값 |
| `name` | 원문 이름 |
| `coord` | 한국 범위의 경도·위도 Decimal 좌표 |
| `coord_precision_digits` | 좌표 정밀도. 좌표가 없으면 비운다. |
| `geom` | 경로의 선 또는 영역의 면 |
| `address` | 구조화 주소 Address |
| `category` | [장소 분류](category.md) 8자리. 형식 검사와 등록 여부 확인은 구분한다. |
| `urls` | 연결 주소 FeatureUrls |
| `marker_icon` | 아이콘 이름 |
| `marker_color` | P-01부터 P-16까지 |
| `parent_feature_id` | 상위 항목 참조 |
| `sibling_group_id` | 연관 항목 그룹 |
| `detail` | 종류에 맞는 상세 모델 |
| `raw_refs` | 원본 자료 참조 RawDataRef 목록 |
| `lifecycle_state` | active 또는 retired |
| `publication_state` | draft, published 또는 suppressed. retired는 suppressed로만 발행할 수 있다. |
| `quality_state` | 품질 판정 |
| `created_at` | 시간대가 있는 생성 시각 |
| `updated_at` | 시간대가 있는 수정 시각 |

## 종류별 상세

| kind | detail | 적용 |
| --- | --- | --- |
| place | PlaceDetail | 장소·시설. 방문 정보, 운영시간과 시설 참조를 포함할 수 있다. |
| event | EventDetail | 행사 기간과 장소 |
| notice | NoticeDetail | 한시적 안내와 안전 공지 |
| route | RouteDetail | 선형 경로 |
| area | AreaDetail | 영역 |
| price | 없음 | 가격 시계열 참조 |
| weather | 없음 | 기상 시계열 참조 |

공급자 키와 시설 참조는 서비스의 조회 조건이며 Map API를 반드시 거칠 필요가 없다. 교통 상태는 Transport, 관측값과 예보는 Weather에서 조회한다. 저장된 별칭을 새 장소 UUID로 덮어쓰지 않는다.
상세가 있는 응답은 먼저 종류에 맞는 상세 모델을 구성한 뒤 `Feature.model_validate`에 전달한다. 자유 형식의 상세 딕셔너리는 허용되지 않는다. 직렬화에는 `model_dump(mode="json")`을 쓴다. 외부 공개 필드와 권한은 응답을 생성하는 서비스가 정한다.
