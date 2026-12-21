# T-510 · B

실행 01a29448-446f-77b3-9b84-a89fd5e77784. 2026-12-21 08:49–08:55 KST. Ubuntu-26.04의 분리된 작업 트리에서 지정한 두 문서를 읽고 인덱스 원문과 저장소를 대조했다. 각 차수는 동일한 기준선과 두 문서를 지정했다.

## imgreview87 · 원문 SHA-256 `60c6d59a506bc58c1ae7f0ca0b709890e8e99e4864a8dc0f48ae20cb9e780c56`

# Common #285 독립 리뷰 — FAIL

4ac32309..38e410d5f7d98acb714a4c0dc4bb77abc02d7daa 두 문서 대상. Ubuntu-26.04 WSL ext4에서 로컬 자료만 확인했다.

## P2 — 서로 다른 이미지 저장소의 ID를 동일한 값으로 가정

docs/standards/container-base-images.md:223–224,230,237–243. 동일 플랫폼이라도 빌드 호스트의 .Id, tar config digest, 대상 엔진의 .Image가 항상 같은 종류의 식별자는 아니다. 문서가 인용한 Manager 9482b5cdf859의 scripts/dagster_host_image.py:16–19,123–127,161–228도 저장소에 따라 ID가 달라질 수 있어 tar의 config와 레이어를 검증하고 대상 OS/arch, 내용 라벨, 순서가 유지된 RootFS diff_ids를 대조한다. 빌드 측 ID로 대상에서 inspect하면 정상 배포도 실패할 수 있다.

동일한 종류로 확인된 ID끼리만 직접 비교한다. Manager는 공식 영수증 검증을 유지하고 그 검증을 통과한 대상 로컬 이미지 ID를 컨테이너 .Image와 대조한다. 설명되지 않은 차이는 차단하고 태그 일치만으로 허용하지 않는다.

## P2 — 전환 전 아카이브와 대상 플랫폼의 결합 검증 누락

같은 문서 223,230–243. 빌드 측 inspect와 sha256sum은 독립적이고 inspect 실패 시 중단도 보장하지 않는다. Buildx로 tar만 출력하면 로컬에 같은 태그의 이전 A가 남아 있어도 새 B의 체크섬과 함께 기록할 수 있다. 대상 체크섬 검사는 B를 통과시킨다. 본문에 로드 후 재확인이 있으나 예시에서는 전환 후에야 플랫폼을 검사하고, 기존 A가 계속 실행 중이면 A의 ID로도 통과할 수 있다. 잘못 정한 EXPECTED_PLATFORM을 양쪽에서 공유해도 대상 장비의 요구 플랫폼과 대조되지 않는다.

승인한 서비스·대상별 플랫폼과 실제 tar config의 OS/arch 및 이미지 신원을 전송 전에 대조한다. 실패 시 즉시 중단하고 로드 직후 전환 전에 대상 로컬 이미지와 영수증을 검증하는 단계를 명시한다. 전환 후에도 해당 서비스 컨테이너와 검증한 로컬 ID를 다시 대조한다.

## 통과 근거

T-510 159–165의 5개 인덱스(debian, nginx, python, node, uv)는 ../idx87-* 원본 SHA-256과 일치하고 각각 linux/amd64와 linux/arm64 항목이 있다. ../indices87의 nginx 소비자 목록에 빠진 Manager도 9482b5cdf859 docker-compose.yml에서 동일한 83cc137b… 핀을 확인했다. 예시 명령은 조회 위주이며 환경 전체를 출력하지 않는다. 원격·운영 접근과 빌드 없이 정적으로 검토했다.

## imgrecheck88 · 원문 SHA-256 `7e00b79951fa218763d9f6f2c0017c0c77d79b89d96b24dce1f6f53d866bd317`

# PASS — Common #285 독립 재검토

4ac32309..3bc0b85228da1e0c0d8b5d5e80a864da9be9a369의 두 문서. 이전 P2 두 건 해소. 새 차단 사항 없음.

- docs/standards/container-base-images.md §8.2 223–244행. 전송 전 실제 tar의 config·레이어와 승인한 서비스별 빌드 증거를 대조하고 대상에서 로드 전 SHA-256, 전환 전 로드 결과와 플랫폼을 확인하도록 분리했다. Manager의 내용 라벨과 순서 있는 RootFS diff IDs 검증을 유지한다. 전환 후 같은 엔진에서 검증한 로컬 ID와 실행 컨테이너의 .Image를 비교하므로 제작 엔진의 ID를 그대로 강제하던 문제가 해소됐다.
- 문서의 Bash 예시를 추출해 docker를 셸 함수로 대체한 오프라인 시험 20/20 통과. N150 amd64와 Odroid arm64 정상 조합은 통과했다. 미등록 호스트, 호스트·플랫폼 불일치, 로드 플랫폼 오류, 정지 상태, 다른 ID, 두 inspect 각각의 실패, 빈 ID·컨테이너 입력은 차단됐다. 예시는 이미 확인한 대상 엔진과 승인 기록을 전제로 한다. HOST 문자열만으로 실제 접속 대상을 인증하거나 tar를 검증하지 않는다.
- docs/tasks/T-510-container-base-image-uniformity.md 159–165행. idx87-* 원문 5개의 SHA-256이 표와 일치한다. Debian·uv·nginx·Node·Python 각각 linux/amd64 및 linux/arm64 항목이 하나씩 있고 자식 digest 10개 모두 indices87과 일치한다. 베이스 채택과 실제 빌드·운영 성공을 구분하며 Transport GDAL 유지 및 Pinvi Debian 모듈 ABI 예외도 보존했다.

Ubuntu-26.04 WSL ext4에서 git diff --check 통과. 실제 Docker 호출, 빌드, 원격·운영 접근 및 저장소 변경 없이 검토했다.

## imgfinal88 · 원문 SHA-256 `7705a1b6728b4b281a0e0929c5f5ba8d960c3d102b06a083a48fd6816f565a7e`

# PASS — Common #285 최종 독립 재검토

4ac32309..edaa91e80daad3f619ce72c2f8f22cee6758fc62. 이전 P2 두 건 해소 유지. 새 차단 사항 없음.

- 3bc0b852 이후 docs/tasks/T-510-container-base-image-uniformity.md 17·135행만 변경됐다. 17행 링크는 docs/standards/container-base-images.md §8 제목과 일치하며 베이스 채택과 실제 제작·배포 확인을 구분한다.
- 135행 Pinvi 선택형 edge 예외는 권장안 §5.3 및 Pinvi cf2a4f9f8aa7의 infra/nginx/Dockerfile과 일치한다. debian:trixie-slim 핀에서 nginx와 libnginx-mod-http-geoip2를 같은 apt 명령으로 설치한다.
- indices87 및 idx87-* 원문을 다시 대조했다. T-510의 태그별 인덱스 SHA-256 5개와 linux/amd64·linux/arm64 자식 digest 10개가 모두 일치한다.
- 권장안은 3bc0b852와 동일하다. 전송 전 tar 검증, 대상 플랫폼과 로드 결과 확인, 전환 후 대상 로컬 ID 대조가 유지된다. 이전 오프라인 모의시험 20/20 결과를 재사용했다. 전체 범위 git diff --check 통과.

Ubuntu-26.04 WSL ext4 로컬 자료만 검토했다. 저장소 변경, 원격·운영 접근, 빌드 없이 이 보고서만 작성했다.
