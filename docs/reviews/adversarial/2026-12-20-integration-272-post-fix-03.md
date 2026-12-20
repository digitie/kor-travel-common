# 복원 중단과 보존 · #272

2026-12-20-integration-272-post-fix-03 · FULL · 수정 요청

[A 원문](evidence/2026-12-20-integration-272-post-fix-03-reviewer-a.md) · [B 원문](evidence/2026-12-20-integration-272-post-fix-03-reviewer-b.md)

## 검토 대상

~~~
common 81267688af7143e84248f677bc82c71edf207236 0a6cc2edf39caad492dcf96e1d3a59a1e16c8e14 3d1a922dff333a78f5a431929329fac51a3b5342
geo dc034937113e815aa71221b37afa71d4d53a3af4 902f77c431f407398f32e29ef80f32aba46e5fb9 f572671b0a3c3903f052e37b679097cff15d67dc
weather 9f273601ed261fb7b9b9c23afd77011a0d16eda2 f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 aeca36fd48ba532121c762a615a4b9c434a49d9a
map b3368302adaed15f216844e751c3533daa203f11 bb7200da9a5f84897a4fd79e723c261f95e62d58 a63803d7db7320348eb20a1c108fd49b766e9005
manager 7c974d6ca754a4ba421547ffcb8ebebca5303ce5 cee4b5f0b7ee3eec239faaba466c66988a308557 1b47cc65fce71e0ddf201c74999eaade8ca4f01a
pinvi 0a35a2bd08a334bc3701379a8338d49a1fd57429 0f51f645dec95219afbc5936d92044ad7e717da5 72a663b60ad0dc71bfb94a06176e8b193caa99df
transport 30913216c51840fc364e583e871ad46fc28faa98 c9c68351625573cd346eabc4cf97b655d39c51bb bb591f2da9abbdce57c4ee751bb80d74a11bbbc6
concierge 208602faeda533b8f2f6b1c7afa72a9bc19dc2c4 cf9c2af5ad470802a78a8747ddf3fc8d222b7073 13d0c9db90d14eae3f8e150131ddfd45a94fc4dd
~~~

## 지적과 후속 처분

- 5A-1 P1 FIXED. 48a3f91에서 서비스 OID와 datallowconn을 재조회한다. 연결 허용 명령의 미적용과 응답만 유실된 경우를 구분했다.
- 5B-1 P1 FIXED. 잠금 아래 중단된 롤백의 부모 DB를 보존한다. 읽기 오류 잔여 사례는 다음 보고서에서 따로 추적한다.
