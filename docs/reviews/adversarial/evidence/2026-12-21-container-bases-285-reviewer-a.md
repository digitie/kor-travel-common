# T-510 · A

실행 01a2955d-4299-7dc3-940e-e4efe93afed6. 2026-12-21 08:49–08:55 KST. Ubuntu-26.04의 분리된 작업 트리에서 지정한 두 문서를 읽고 인덱스 원문과 저장소를 대조했다. 각 차수는 동일한 기준선과 두 문서를 지정했다.

## imgreview87 · 원문 SHA-256 `5c3fad34498f7fc6004e6124ffe85e76a233d2185311a07d7034d3d9fde41c1a`

# Common #285 독립 검토 — FAIL

4ac3230964295d161f95fa0fb1b03221f850bc22 → 38e410d5f7d98acb714a4c0dc4bb77abc02d7daa. PR·핀 대조는 PASS. 권장안 안에 상충하는 실행 지침이 남았다.

## Findings

- **P2 · Pinvi 예외와 nginx 기준 충돌**. docs/standards/container-base-images.md:58,213은 Debian 패키지 조합을 요구하지만 113은 같은 nginx 줄의 Debian 태그, 258–259는 nginx:1.27-bookworm을 안내한다. 63도 현재 1.27이며 최초 채택 대기라고 한다. 실제 cf2a4f9f8aa7:infra/nginx/Dockerfile은 debian:trixie-slim에서 nginx와 libnginx-mod-http-geoip2를 함께 설치한다. 공식 nginx 이미지와 Debian 모듈을 섞도록 예시를 따라가면 ABI 일치를 보장하지 못한다. §5.3과 §10을 실제 조합으로 맞추고 §3에는 T-510:161의 1.30-alpine 채택 사실을 반영한다.
- **P3 · 끊긴 절 참조**. 권장안 181의 ‘§9 순서 1’은 이번 변경으로 삭제됐다(245–249). Manager docs/prod-deployment.md §2 자체는 유효하다. docs/tasks/T-510-container-base-image-uniformity.md:148의 권장 베이스는 권장안 §2가 아닌 §3이다. 권장안 3의 마지막 갱신일도 205의 재확인일보다 앞선다.
- **P3 · 근거 시점 구분**. T-510:165의 원문 조회와 269의 ‘이 판 … registry 조회 NOT_RUN’이 충돌한다. 269를 12월 18일 초기 조사로 한정한다. 160의 Transport와 Pinvi는 각각 #427·#923의 첫 부모에도 같은 uv 핀이 있다. 두 PR은 해당 핀 유지 사례로 표시하면 최초 도입으로 오해하지 않는다.

## 독립 대조

권장안 209–215의 확인 커밋은 모두 로컬 origin/main 조상이다. PR URL의 소유자·저장소와 번호를 로컬 Git 이력에서 대조했다. 아래는 각 PR 반영 커밋과 문서의 확인 커밋에서 확인한 핀이다.

| 저장소 | PR 및 반영 커밋 | 확인 커밋 | 범위 |
|---|---|---|---|
| Manager | #732 91629e4a | 9482b5cdf859 | Python, nginx (docker-compose.yml:1180,3021) |
| Weather | #394 de33bf54 | daf79149df65 | Python, Node, uv, nginx |
| Geo | #709 7ef576ec | f55ee82996c2 | Python, Node |
| Transport | #427 3e5be52a, #428 a4f50575 | 5a30851624e7 | Python, Node, uv, nginx. #428도 동일 |
| Pinvi | #923 4c945b04 | cf2a4f9f8aa7 | Python, Node, uv, Debian |
| Concierge | #348 f5aab43 | e49f36d0ceeb | Python, Node |
| Map | #1691 fe0ee6931 | 6aaf839ad5b8 | Python, Node |

T-510:159–163의 전체 태그와 digest 5개를 소스와 대조했다. idx87-* 원문 SHA-256을 재계산하고 각 Linux amd64·arm64 자식 digest 10개가 indices87과 일치함을 확인했다. indices87의 FROM 집계에 없는 Manager nginx는 compose에서 별도 확인했다. 두 문서의 상대 링크 대상 파일은 모두 존재한다. Ubuntu-26.04 WSL ext4에서 로컬 자료만 읽었다. 원격 조회, 빌드, 운영 접근, 저장소 변경은 하지 않았다.

## imgrecheck88 · 원문 SHA-256 `fa3ff6cb08cd8cf637e1a39e43b594f7ddb97f1ac2314311c1260921128d93f2`

# Common #285 재검토 — FAIL

4ac3230964295d161f95fa0fb1b03221f850bc22 → 3bc0b85228da1e0c0d8b5d5e80a864da9be9a369. 저장소별 PR·핀·manifest 대조는 PASS. 두 문서의 일관성과 근거 링크에 아래 두 건이 남았다. 둘 다 이번 변경에서 새로 추가한 문구는 아니다.

## 남은 findings

- **P2 · Pinvi 예외의 상충 지침** — docs/tasks/T-510-container-base-image-uniformity.md:129–135의 P-1 ‘권장 베이스 집합’이 여전히 Pinvi에 `nginx:<같은 줄>-trixie@…`를 권장한다. 17행에 초기 조사 시점이 적혀 있지만 이 표는 현황표와 분리된 권장안이며 135행에 폐기 표시가 없다. 수정된 docs/standards/container-base-images.md:113,213,258–260 및 T-510:159와 충돌한다. Pinvi cf2a4f9f8aa7의 infra/nginx/Dockerfile:6–12는 debian:trixie-slim에서 nginx와 libnginx-mod-http-geoip2를 같은 Debian 패키지로 설치해 ABI를 맞춘다. 135행의 예외를 이 조합으로 고치거나 해당 제안이 폐기됐음을 표시하고 §5.3을 연결한다. 초기 현황표 87행은 보존해도 된다.
- **P3 · 링크는 열리지만 채택 근거가 아님** — T-510:17의 ‘소비자 7개 PR’은 docs/plan/admin-adoption-272.md로 연결된다. 대상은 관리자 설정·감사·인증 등 기능 조사이며 베이스 digest 검증 근거가 없다. 12월 20일 기록을 유지한다면 당시 근거를 연결하고, 현재 채택 PR은 ../standards/container-base-images.md#81-현황표 를 연결한다. 7개 저장소의 실제 링크는 Transport 보완을 포함해 8건이다.

## 재확인 결과

- 이전 지적 중 표준 문서의 nginx 1.30-alpine, Pinvi Debian 예시, 갱신일, 삭제된 §9 순서 참조와 T-510:148의 §3, 160의 uv 유지 표기, 269의 초기 조사 시점은 수정됐다.
- 표준 문서 209–215의 확인 커밋 모두 로컬 origin/main 조상이다. 각 링크의 소유자·저장소와 다음 PR 반영 커밋을 확인했다. 반영 직후와 확인 커밋에서 표의 핀 집합이 일치한다.

| 저장소 | PR 반영 커밋 | 확인 커밋 | 핀 |
|---|---|---|---|
| Manager | #732 91629e4a | 9482b5cdf859 | Python, nginx (compose 1180·3021) |
| Weather | #394 de33bf54 | daf79149df65 | Python, Node, uv, nginx |
| Geo | #709 7ef576ec | f55ee82996c2 | Python, Node |
| Transport | #427 3e5be52a, #428 a4f50575 | 5a30851624e7 | Python, Node, uv 유지, nginx |
| Pinvi | #923 4c945b04 | cf2a4f9f8aa7 | Python, Node, uv 유지, Debian |
| Concierge | #348 f5aab43 | e49f36d0ceeb | Python, Node |
| Map | #1691 fe0ee6931 | 6aaf839ad5b8 | Python, Node |

- T-510:159–163의 5개 전체 참조를 indices87 및 소스와 대조했다. idx87-* 원문 SHA-256 5개를 다시 계산했고 Linux amd64·arm64 자식 digest 10개가 모두 일치했다.
- 내부 링크 39건의 파일과 그중 앵커 13건이 존재한다. 표준 문서 223–243의 대상 엔진 로컬 ID 비교를 Manager scripts/dagster_host_image.py:198–228과 대조했다. 셸 예시는 Docker 대신 모의 함수로 정상 2건과 호스트 조합·실제 플랫폼·ID·실행 상태 불일치 4건을 확인했다. git diff --check 통과.
- Ubuntu-26.04 WSL ext4에서 로컬 자료만 읽었다. 보고서 외 파일 쓰기, 원격 조회, 빌드, 운영 접근은 없었다. 실제 이미지 기동이나 배포 성공 판정은 범위 밖이다.

## imgfinal88 · 원문 SHA-256 `3be564fb49ce500693ec87f09adc0c13ad106a5a641460793e816910e7c6b60a`

# Common #285 최종 독립 검토 — PASS

4ac3230964295d161f95fa0fb1b03221f850bc22 → edaa91e80daad3f619ce72c2f8f22cee6758fc62. 이전 P2와 P3 모두 해소됐다. 검토 범위에서 추가 차단 사유는 없다.

## 수정 확인

3bc0b852 이후 docs/tasks/T-510-container-base-image-uniformity.md의 17행과 135행만 바뀌었다. docs/standards/container-base-images.md의 Git blob은 두 판 모두 6e899044282af2169f126464281b6c599fa5215f다.

- P2 해소. 135행은 Pinvi 선택형 edge에 debian:trixie-slim을 쓰고 같은 Debian 저장소에서 nginx와 GeoIP2 모듈을 설치하도록 명시했다. 권장안 §5.3·§10, T-510:159 및 Pinvi cf2a4f9f8aa7의 infra/nginx/Dockerfile:6–12와 일치한다.
- P3 해소. 17행 링크가 권장안 §8의 실제 제목으로 연결된다. 바로 아래 209–215행에 7개 저장소의 채택 PR 8건과 확인 커밋이 있다. 제작·배포 확인을 별도로 구분했다.

## 재검증 근거

PR 링크의 소유자와 저장소, PR 번호를 로컬 Git 이력과 대조했다. 확인 커밋은 모두 로컬 origin/main의 조상이다. 각 PR 반영 시점과 문서의 확인 커밋에서 다음 핀 집합이 일치했다.

| 저장소 | PR 반영 커밋 | 확인 커밋 | 확인한 핀 |
|---|---|---|---|
| Manager | #732 91629e4a | 9482b5cdf859 | Python, nginx (compose) |
| Weather | #394 de33bf54 | daf79149df65 | Python, Node, uv, nginx |
| Geo | #709 7ef576ec | f55ee82996c2 | Python, Node |
| Transport | #427 3e5be52a, #428 a4f50575 | 5a30851624e7 | Python, Node, uv, nginx |
| Pinvi | #923 4c945b04 | cf2a4f9f8aa7 | Python, Node, uv, Debian |
| Concierge | #348 f5aab43 | e49f36d0ceeb | Python, Node |
| Map | #1691 fe0ee6931 | 6aaf839ad5b8 | Python, Node |

T-510:159–163의 전체 이미지 참조를 indices87 및 위 소스와 대조했다. idx87-* 원문의 SHA-256 5개를 다시 계산했다. Debian 353279db7f, uv ff07b86af5, nginx 83cc137be6, Node abe7e5a82b, Python d348349087 모두 전체 digest가 일치했다. Linux amd64·arm64 자식 manifest digest 10개도 indices87과 일치했다. 내부 링크 40건과 그중 앵커 14건의 대상을 확인했고 전체 범위 git diff --check도 통과했다.

Ubuntu-26.04 WSL ext4에서 로컬 증거만 사용했다. 보고서 외 파일 및 저장소 변경, 원격 조회, 실제 빌드, 운영 접근은 없었다. 이 판정은 문서와 채택 근거에 한정한다.
