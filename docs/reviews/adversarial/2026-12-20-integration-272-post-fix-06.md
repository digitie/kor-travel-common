# 파일 보존·서비스 재개·상태 표시 재검증

2026-12-20-integration-272-post-fix-06 · FULL · [A 원문](evidence/2026-12-20-integration-272-post-fix-06-reviewer-a.md) · [B 원문](evidence/2026-12-20-integration-272-post-fix-06-reviewer-b.md)

두 원 검토자는 Common 변경을 통과로 판정했다. Manager와 Transport의 소비자 검증은 따로 남는다.

## 검토 기준

~~~
common 81267688af7143e84248f677bc82c71edf207236 b47740e6b2a3f62ad9b45a3ae8be5da5b7e0f80f d2841de0bbbe301555cd8d21b2d5b75da08b787f
geo dc034937113e815aa71221b37afa71d4d53a3af4 902f77c431f407398f32e29ef80f32aba46e5fb9 f572671b0a3c3903f052e37b679097cff15d67dc
weather 9f273601ed261fb7b9b9c23afd77011a0d16eda2 f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 aeca36fd48ba532121c762a615a4b9c434a49d9a
map b3368302adaed15f216844e751c3533daa203f11 2b15e7b6650a7b2bbbcffa2b3ee5b608196575b8 1bcff89b948c2b15f17507febf34ccac72d2e525
manager 7c974d6ca754a4ba421547ffcb8ebebca5303ce5 5037cb62d78c13713de12ddfc3f0f641f56663ae 057a7b9b8b5bb5fa27e7856c40ec151fb5ee33dc
pinvi 0a35a2bd08a334bc3701379a8338d49a1fd57429 f210527f35942e882c89b0621da4378bc115f207 b3e1ecd12e5d1eb27373dae6681cbc5a63ad9234
transport 30913216c51840fc364e583e871ad46fc28faa98 8029685423f4e7c78e1da28da8778b91c6f76883 6dca7f0f6a4e47bc0cbe764dfba89b883c6d5374
concierge 208602faeda533b8f2f6b1c7afa72a9bc19dc2c4 cf9c2af5ad470802a78a8747ddf3fc8d222b7073 13d0c9db90d14eae3f8e150131ddfd45a94fc4dd
~~~

- R7-GC P1 FIXED. bc055b2와 Manager ca01c76에서 파일 정리도 실행 기록을 확인한다. 중단·손상·정상 해소 전후의 실제 PostgreSQL 검증을 포함해 Common 96건, Manager 사본 34건 통과.
- R7-START P1 FIXED. 5037cb6에서 쓰기 서비스 기동 후 두 번 가동 상태를 검사한다. 격리 Docker와 PostgreSQL로 교체·롤백 직후 종료를 재현하고 수동 재개 전 해소가 차단됨을 확인했다. Manager 서비스·CLI·상태 조회 31건 통과.
- R7-POLL·R7-RESULT P2 FIXED(Common). b47740e에서 중단과 복원본 유지 안내를 분리하고 무응답이나 반복 응답에도 조회 기한을 적용했다. UI 대상 23건과 Chromium에서 실제 Manager 조회 처리기를 확인했다. 397f569는 재생성한 설치 무결성 한 줄만 바꾼다.
- R7-POLL·R7-RESULT 소비자 DEFERRED. 검토 기준의 Manager에는 이전 tarball이 있다. Manager #732 담당 Codex가 병합 전에 최종 UI 파일을 고정하고 브라우저를 재검사한다. 후보 적용 후 Manager 화면 7건 통과.
- R8-PAGE·R8B-FERRY P2 DEFERRED. 전체 건수보다 작은 중간 페이지가 원장을 대체할 수 있다. [KRIC #21](https://github.com/digitie/python-kric-api/pull/21)과 [Transport #427](https://github.com/digitie/kor-travel-transport/pull/427) 담당 Codex가 Transport 병합 전에 수집 거부 및 기존 원장 보존을 확인한다.

전체 앱 CI와 운영 배포 검증은 이 검토에 포함되지 않는다.
