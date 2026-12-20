# 읽기 실패와 잠금 · #272

2026-12-20-integration-272-post-fix-04 · FULL · 수정 요청

[A 원문](evidence/2026-12-20-integration-272-post-fix-04-reviewer-a.md) · [B 원문](evidence/2026-12-20-integration-272-post-fix-04-reviewer-b.md)

## 검토 대상

~~~
common 81267688af7143e84248f677bc82c71edf207236 48a3f918d400ad63222be2d9cb32495a429f7ebf e34adce328e9f5c2bb8859e27599339704c23b8f
geo dc034937113e815aa71221b37afa71d4d53a3af4 902f77c431f407398f32e29ef80f32aba46e5fb9 f572671b0a3c3903f052e37b679097cff15d67dc
weather 9f273601ed261fb7b9b9c23afd77011a0d16eda2 f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 aeca36fd48ba532121c762a615a4b9c434a49d9a
map b3368302adaed15f216844e751c3533daa203f11 bb7200da9a5f84897a4fd79e723c261f95e62d58 a63803d7db7320348eb20a1c108fd49b766e9005
manager 7c974d6ca754a4ba421547ffcb8ebebca5303ce5 d7c0408066463116853ddbdddf77f5ddab7b7aa4 af522a3a9323209e4eea74089940bbc00f38d500
pinvi 0a35a2bd08a334bc3701379a8338d49a1fd57429 76899cfe1a137a7f1cc007d8f94db6ae9b1f213d 66c2096e139316dd7dcc17744fcc9b990b98fbc7
transport 30913216c51840fc364e583e871ad46fc28faa98 c9c68351625573cd346eabc4cf97b655d39c51bb bb591f2da9abbdce57c4ee751bb80d74a11bbbc6
concierge 208602faeda533b8f2f6b1c7afa72a9bc19dc2c4 cf9c2af5ad470802a78a8747ddf3fc8d222b7073 13d0c9db90d14eae3f8e150131ddfd45a94fc4dd
~~~

## 지적과 후속 처분

- 6A-1·6B-1 P1 FIXED. 6da7fff·6cfc04c에서 실행 이력 일부라도 읽을 수 없다면 새 복원과 실제 삭제를 차단한다. 원 SDK 검토의 A12·B10과 같다.
- 6A-2·6B-2 P2 FIXED. 오래된 롤백의 잠금·OID 검사 중 중단 시 실행 중인 자식 기록이 남지 않게 했다.
- 6B-3 P3 FIXED. 쓰기 재개 실패와 복원 상태 미확인을 구분한다. Manager 서비스 및 CLI 시험과 다음 회차의 독립 실행으로 확인했다.
