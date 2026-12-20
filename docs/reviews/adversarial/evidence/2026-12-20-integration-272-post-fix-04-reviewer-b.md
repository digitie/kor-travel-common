# 2026-12-20-integration-272-post-fix-04 · 검토자 B

- 실행 01a293b7-ce6e-7271-ba01-1fbf7caf8ba9 · 기능·API·화면과 장애 복구
- 기록 파일 갱신 2026-12-20 23:12:42 KST. 개별 시작·종료 시각과 격리 확인은 원문에 명시된 범위만 확인 가능하다.
- 요청 요약 · 지정된 커밋의 변경과 기존 지적 및 회귀 가능성을 독립 검토하고 판정과 근거를 기록한다.
- 결과 원문 SHA-256 c5272c65426fd19b8da97fa20b30536c15f5ae4fa585de27a5e25cce3ba3cddb

---

# 독립 기능·API·장애 재검토 6B
2026-12-20 23:09:22 KST 시작. Ubuntu-26.04 WSL2, /home/digitie/dev/wsl-builds/roll272, ext4 확인.

**결론** Common #272와 Manager #732 복원 보류. 5A·5B의 두 P1은 기존 재현 조건에서 해소됐다. 다만 자식 기록 읽기에 실패하면 이전 DB 보호가 풀린다. Pinvi #923 만료 P2 해소. 나머지 5개는 변경 없음.

## 격리·대상·명령

PowerShell에서 wsl -d Ubuntu-26.04 -- bash로 실행했다. 5차 지적과 지정 로그를 대조하고 코드 및 테스트는 고정 객체에서만 읽었다. 다른 6차 보고서, 작업 트리 소스, 원격 PR은 열지 않았다. 기존 AGENTS.md 지침에 변경 없음. 저장소·Git·서버 변경, 빌드, 푸시, 병합 및 배포 없음. 유일한 작성 파일은 review6b.md다.

~~~sh
cd ~/dev/wsl-builds/roll272
export PATH=$HOME/.local/bin:$HOME/opt/node-v26.13.1-linux-x64/bin:$PATH
findmnt -n -o FSTYPE -T .
TZ=Asia/Seoul date
git -C "$r" rev-parse "$b^{commit}" "$h^{commit}" "$h^{tree}" "$o^{commit}" "$o^{tree}"
git -C "$r" diff --check "$b" "$h"
git -C "$r" diff --check "$o" "$h"
git -C "$r" diff -U1 "$o" "$h" -- "$path"
git -C "$r" show "$h:$path" | cat -n
~~~

관측 순서는 저장소, 동일 base b, 6차 head h와 tree, 5차 head o와 tree다. 8개 모두 두 목록과 일치하고 16개 diff --check 성공.

~~~
common 81267688af7143e84248f677bc82c71edf207236 48a3f918d400ad63222be2d9cb32495a429f7ebf e34adce328e9f5c2bb8859e27599339704c23b8f 0a6cc2edf39caad492dcf96e1d3a59a1e16c8e14 3d1a922dff333a78f5a431929329fac51a3b5342
geo dc034937113e815aa71221b37afa71d4d53a3af4 902f77c431f407398f32e29ef80f32aba46e5fb9 f572671b0a3c3903f052e37b679097cff15d67dc 902f77c431f407398f32e29ef80f32aba46e5fb9 f572671b0a3c3903f052e37b679097cff15d67dc
weather 9f273601ed261fb7b9b9c23afd77011a0d16eda2 f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 aeca36fd48ba532121c762a615a4b9c434a49d9a f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 aeca36fd48ba532121c762a615a4b9c434a49d9a
map b3368302adaed15f216844e751c3533daa203f11 bb7200da9a5f84897a4fd79e723c261f95e62d58 a63803d7db7320348eb20a1c108fd49b766e9005 bb7200da9a5f84897a4fd79e723c261f95e62d58 a63803d7db7320348eb20a1c108fd49b766e9005
manager 7c974d6ca754a4ba421547ffcb8ebebca5303ce5 d7c0408066463116853ddbdddf77f5ddab7b7aa4 af522a3a9323209e4eea74089940bbc00f38d500 cee4b5f0b7ee3eec239faaba466c66988a308557 1b47cc65fce71e0ddf201c74999eaade8ca4f01a
pinvi 0a35a2bd08a334bc3701379a8338d49a1fd57429 76899cfe1a137a7f1cc007d8f94db6ae9b1f213d 66c2096e139316dd7dcc17744fcc9b990b98fbc7 0f51f645dec95219afbc5936d92044ad7e717da5 72a663b60ad0dc71bfb94a06176e8b193caa99df
transport 30913216c51840fc364e583e871ad46fc28faa98 c9c68351625573cd346eabc4cf97b655d39c51bb bb591f2da9abbdce57c4ee751bb80d74a11bbbc6 c9c68351625573cd346eabc4cf97b655d39c51bb bb591f2da9abbdce57c4ee751bb80d74a11bbbc6
concierge 208602faeda533b8f2f6b1c7afa72a9bc19dc2c4 cf9c2af5ad470802a78a8747ddf3fc8d222b7073 13d0c9db90d14eae3f8e150131ddfd45a94fc4dd cf9c2af5ad470802a78a8747ddf3fc8d222b7073 13d0c9db90d14eae3f8e150131ddfd45a94fc4dd
~~~

## Common 48a3f91 · 복원 보류

이 절의 행 번호는 packages/py/kor-travel-common/src/kortravelcommon/db_restore_swap.py다. Python 3.14.4의 python3 -B로 git show 결과를 ast.parse하고 대상 함수만 메모리에서 실행했다. 파일·DB·잠금·프로세스 경계는 대역으로 교체했다. 실제 삭제나 강제 종료는 하지 않았다.

**5A P1 해소** 819–840,1033–1053,1171–1194,1231–1239,1294–1307. resolve_latched_run에서 이름 전환 전 서비스 OID 42, ALTER 응답 유실을 주입했다. 최종 카탈로그가 42/f, 조회 예외, 43/t인 세 경우 모두 failed_latched이고 resolution이 없다. 42/t인 경우만 failed/not_swapped로 해소했다. Manager도 실패 시 성공으로 반환하지 않는다.

**5B P1 원래 사례 해소** 1311–1339,1493–1499. 명시 삭제와 GC가 역할·인스턴스 잠금 안에서 부모와 자식을 다시 확인한다. 정상적으로 읽히는 자식의 running, failed_latched 두 상태 × 삭제 경로 두 개 모두 False였다. 변경된 PG 시험에는 전환 직전 SIGKILL, 해소 전 보존, 해소 후 정리까지 포함된다.

**P1 잔여 차단 사유 — 읽지 못한 자식 기록을 없는 것으로 취급한다.** 278–311,709–711,1329–1335,1366–1372,1493–1499. 부모가 done이고 이전 DB가 닫힌 상태로 롤백이 이름 전환 전에 중단된 경우다. 정상적인 SIGKILL 자체가 JSON을 손상시킨다는 가정은 하지 않았다.

1. 부모 OID 1, 서비스 OID 2, 자식은 running 또는 failed_latched로 둔다. 자식의 정상 형식 파일명은 디렉터리에 보이고 부모는 읽을 수 있다.
2. 자식 파일에만 EIO를 주거나 JSON 파싱 오류를 주입한다. _read_run이 RUN_MISSING을 던지고 list_runs가 건너뛴다. _latched는 1건에서 0건이 된다.
3. 보존 7일 경과 후 명시적으로 삭제를 적용한 GC와 정확한 확인 문구를 준 drop_previous를 각각 독립 실행했다. 오류 두 종류 × 상태 두 종류 × 경로 두 종류 모두 삭제 대역까지 도달했다. 5차와 같은 이전 DB 손실 위험이 있으며 읽기가 회복돼도 1225–1230의 OID 대조를 통과하지 못한다. 단순 조회는 삭제하지 않는다.
4. 복구·삭제 판단에서는 기록 목록을 완전하게 확인하지 못하면 중단하고 원인을 노출할 것. 목록 표시의 오류 허용과 분리하고, 디렉터리 열거 실패도 차단할 것. 읽기 오류 중에는 삭제와 신규 교체가 거부되고 복구 후 정상 해소되는 시험이 필요하다.

**P2 오래된 롤백의 사전 검사 중단** 1132–1149,1182–1186,1215–1230. 두 번 교체해 서비스 OID가 3일 때 첫 교체(1→2)의 롤백을 요청했다. _Run이 running을 기록한 직후 _locks 진입에서 SystemExit(137)을 주입하자 phases=[]로 남았다. 새 RESOLVE는 현재 OID가 1도 2도 아니어서 RUN_STATE가 되고 미해결 1건이 유지됐다. DB는 그대로지만 뒤이은 정상 복원까지 차단된다. 일반 오류 반환은 이미 수정됐다. 잠금 안에서 OID 사전 검사를 끝낸 뒤 자식 실행을 생성하거나, 정지·변경 전임을 입증한 기록만 별도로 종료하도록 할 것.

## Manager d7c0408 · 복원 보류

backend/src/kor_travel_docker_manager/services/_common_backup/db_restore_swap.py와 Common 원본의 git show | sha256sum 결과는 모두 f2cd27c39eeec68614c8d28b9fb7886f5626e5964d4e883c0a626d5c8661e9e3이다. __init__.py와 kor-travel-common.backup.vendored.json도 같은 임시 핀이다. 위 P1·P2는 중복 집계하지 않는다. cli_db_restore.py:136–141 → services/backup_engine.py:576–580에서 명시 삭제로 연결된다. Manager의 예약 GC를 가정하지 않았다.

**P3 오류 분류** services/backup_engine.py:555–571. writer가 없어도 최종 카탈로그 조회 실패로 failed_latched이면 UNDRAIN_FAILED를 반환한다. 차단은 유지되지만 운영자가 잘못된 대상을 점검할 수 있다. 실제 재시작 실패와 DB 접속 확인 실패의 코드를 구분할 것.

## Pinvi 76899cf · 변경 범위 통과

- packages/hooks/src/mobility.ts:21–57,83,101–116,120–147,198–214. 수신 및 표시 때 만료를 확인하고 가장 이른 행을 예약한다. 이전 페이지의 타이머는 객체 동일성으로 차단한다. apps/web/lib/mobility.ts:18–34의 focus·pageshow·visibilitychange와 apps/mobile/lib/mobility.ts:19–30의 active 구독 및 해제를 확인했다.
- node --input-type=module, Node v26.13.1에서 git show의 21–57행과 189–214행을 stripTypeScriptTypes로 실행했다. 가상 시각 15:21:50Z에 잔여 2면과 만차의 각각 남은 시간 10초·15초, 잘못된 시각과 누락 행을 넣었다. 9,999ms에는 2면, 10,000ms에는 정보 없음, 두 번째 만차는 유지됐다. 70초 뒤 복귀 시 만차도 제거됐고 타이머·구독 해제가 확인됐다. React 렌더와 실기기 시험은 아니다.
- Pinvi apps/api/tests/contract의 Map admin·user·service, Weather 전체 OpenAPI와 Map feature-alias-map·cache-target-source golden 2개를 고정 Map·Weather 원본과 바이트 비교해 6개 모두 일치했다. Weather 상세도 동일 전체 명세를 사용한다. apps/api/app/clients/kor_travel_weather.py:379,563–615의 선택 필드 허용과 schemas/feature.py:97,121–140의 geometry_source 전달을 확인했다. packages/schemas/src/feature.ts:80–93은 이 추가 필드를 선언하지 않으므로 클라이언트 표시까지 검증한 것은 아니다.

## 변경 없는 소비자와 남은 게이트

Geo #709, Weather #394, Map #1691, Transport #427, Concierge #348 각각 5차와 head·tree 동일, 기존 검토 통과 유지. 별도 P0 없음. 7개 Draft 모두 병합 카탈로그 의존성 정책 대기 유지. 실제 릴리스 핀과 CI, 실기기 복귀, 인증된 라이브 E2E 및 실제 장애 복구는 독립 재실행하지 않았다. 게이트 우회나 배포 승인 없음.

## 지정 재실행 로그

23:09:22 최초 조회 당시 swap 두 로그는 진행 중이었다. 23:10:03 및 23:10:21 완료 상태를 재확인했다. swap18.log 91 passed, swap18v.log 29 passed. mgkill18.log는 응답 유실 잠금, -9 후 api 의도 유지, 운영자 확인 및 롤백 재개 전 차단과 이후 done을 기록한다. 모두 server stopped로 끝난다. 기존 실행의 출력이며 로그만으로 해시 귀속을 독립 증명할 수 없다.

~~~
d0a28722e4db8e61a6fe0dd477a81e21b548214ac9a40f6282632b4b4b15f66d  review5.list
93ff31354ba5925d6438a5119a06516c2f42c7c0cc67b282aae943888933de73  review6.list
9b942a8fb7b61e4f20d7999f39e75766d509644769a29b416674738b964645a1  swap18.log
69d72b414d6f78baa8b82574b876bf9de24be44966a6e503f10b7f54d00c5f49  swap18v.log
2cf9d031fd77063f9b21cb8c1f3b45f0708068c500fee779b54a0b3406603517  mgkill18.log
~~~
완료 2026-12-20 23:12:42 KST
