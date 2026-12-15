# T-325 운영 콘솔 실패·실행·전달 저장소 (2026-12-14, PR #178)

- 상태: DONE
- 우선순위: P1
- Gate: PostgreSQL 18 통합 시험, 기존 브리지 호출 호환성, 2인 리뷰
- 선행: T-320
- 외부 선행: 없음
- 소유 저장소: kor-travel-common

[공용 운영 콘솔 설계](../architecture/ops-console.md) §4.6·§6.1·§8·§11의 실행 요약·실패 서명·발생·전달 기록을
같은 계약으로 저장한다. 앱 migration이 필요한 표에 적용하며, 기존 원장과 P0b 저장소의 생성 SQL을 바꾸지 않는다.

- 같은 실행 ID를 재처리해도 발생 횟수와 경보가 중복되지 않아야 한다. 서명·발생·대기 경보와 원장 이벤트는 하나의 transaction에 포함한다.
- 새 서명과 재발의 경보 간격, 확인·음소거·해결 상태는 §8을 따른다. 실패 표본은 가려서 저장한다.
- 경보는 커밋 뒤 보내며 동시 처리·오래된 처리 결과와 재시도를 식별한다. 봇 키와 전송 대상은 소비자만 보관한다.
- runtime 역할은 기록에 필요한 권한만 받는다. 보존 삭제 권한은 별도 정비 역할로 부여한다.
- 소비자 배포, 과거 실행 backfill 및 실제 Telegram 메시지 전송은 이 저장소 검증 범위 밖이다.

## 소비자 적용과 후속 검증

- `failure_store_upgrade_sql`이 새 표 네 개와 브리지의 `failure_hint` 열을 함께 만든다. 기존 앱은 migration을 먼저 적용한 후 `failure_app_prefixes`와 `on_run_finished`를 켠다.
- `failure.signature` 수신 후 REST 목록과 상세를 다시 조회한다. A-P2-04의 서명 갱신 순서 문제는 [독립 검토](../reviews/adversarial/2026-12-13-ops-order.md)에서 두 커밋 순서로 수정 결과를 확인했다.
- 실패 단계의 `failureMetadata`에 `ops.error_class`, `ops.sqlstate`, `ops.upstream_target`, `ops.upstream_status`, `ops.upstream_result_code`를 담으면 해당 값을 서명에 사용한다. 생산자가 제공하지 않은 값은 Dagster 기본 오류 이름과 확보된 단계·프레임까지만 사용한다.
- Telegram은 hook 없는 전용 HTTPX 클라이언트로 전송한다. 대기열을 커밋한 뒤 예약하고, 전송 결과를 별도 transaction에서 기록한다.

## 1.0.0 전환 확인

[공용 시험과 소비자별 적용 근거](../evidence/releases/ops-console-1.0-verification.md)에서 시험 범위와 독립 검토 결과를 확인한다.
