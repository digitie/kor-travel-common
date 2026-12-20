# 실행 이력 보호 재검토 · #272

2026-12-20-integration-272-post-fix-05 · FULL · 검토 범위 통과

[A 원문](evidence/2026-12-20-integration-272-post-fix-05-reviewer-a.md) · [B 원문](evidence/2026-12-20-integration-272-post-fix-05-reviewer-b.md)

## 검토 대상

~~~
common 81267688af7143e84248f677bc82c71edf207236 6da7fffd2db95f3f25e9a9ada46aa1deea885c61 ede053dda0c28b5ea77444fec493047b0532c4bb
geo dc034937113e815aa71221b37afa71d4d53a3af4 902f77c431f407398f32e29ef80f32aba46e5fb9 f572671b0a3c3903f052e37b679097cff15d67dc
weather 9f273601ed261fb7b9b9c23afd77011a0d16eda2 f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 aeca36fd48ba532121c762a615a4b9c434a49d9a
map b3368302adaed15f216844e751c3533daa203f11 24645478d4c4f3c57f8ea0cdb5be6f3a21bb60bf 72ec76f55f7a6bbcb9493f7a8e70db8e52740d30
manager 7c974d6ca754a4ba421547ffcb8ebebca5303ce5 6cfc04c4290495a89421236e131f28856c52a16f 999b2bf2a891e30f78553fc36856c8c4a568c02c
pinvi 0a35a2bd08a334bc3701379a8338d49a1fd57429 76899cfe1a137a7f1cc007d8f94db6ae9b1f213d 66c2096e139316dd7dcc17744fcc9b990b98fbc7
transport 30913216c51840fc364e583e871ad46fc28faa98 c9c68351625573cd346eabc4cf97b655d39c51bb bb591f2da9abbdce57c4ee751bb80d74a11bbbc6
concierge 208602faeda533b8f2f6b1c7afa72a9bc19dc2c4 cf9c2af5ad470802a78a8747ddf3fc8d222b7073 13d0c9db90d14eae3f8e150131ddfd45a94fc4dd
~~~

## 지적과 후속 처분

- 두 검토자 모두 6차 P1·P2와 Manager P3의 수정을 확인했다. 변경 범위에서 새 P0~P3를 찾지 못했다.
- 동일 소스에서 PostgreSQL 18 격리 인스턴스를 사용했다. Common의 pytest tests/test_db_restore_swap_pg.py tests/test_db_backup.py 95건, Manager 사본으로 같은 PostgreSQL 시험 33건, Manager pytest tests/test_backup_engine.py tests/test_db_restore_cli.py 25건 통과.
- 직접 실행한 강제 종료 시험에서 복원과 롤백 모두 재개 확인 전 차단되고 확인 후 완료됐다. Docker 응답은 대역이다. 운영 DB 복원이나 실제 전원 차단을 수행하지 않았다.
- 7개 소비자 최신 핀, 앱별 CI, 정식 배포와 인증 후 운영 E2E는 별도 게이트다. Map·Pinvi 등 이후 변경은 이 판정의 범위 밖이다.


## 원 검토자의 추가 교차 검증

3차 [A 원문](evidence/2026-12-20-integration-272-post-fix-reviewer-a.md) 및 [B 원문](evidence/2026-12-20-integration-272-post-fix-reviewer-b.md)의 재실행에서는 DB 삭제 보호 외에 다음 문제가 발견됐다. 적용과 재시험을 별도로 확인한다.

- R7-GC P1. 원본 백업이 정리되면 복구에 필요한 manifest가 사라진다. 파일 보존 정리도 미해결 실행에서 차단해야 한다.
- R7-START P1. 시작 직후 쓰기 서비스가 종료될 수 있어 가동 상태의 재확인이 필요하다.
- R7-POLL P2. 실행자가 종료돼도 진행 창이 닫히지 않을 수 있다.
- R7-RESULT P2. 교체 후 복원본을 유지한 실패를 교체 전 중단으로 잘못 안내할 수 있다.
