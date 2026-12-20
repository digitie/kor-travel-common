# 변경 후 전체 검토 · #272

2026-12-20-integration-272-post-fix-02 · FULL · 수정 요청

[A 원문](evidence/2026-12-20-integration-272-post-fix-02-reviewer-a.md) · [B 원문](evidence/2026-12-20-integration-272-post-fix-02-reviewer-b.md)

## 검토 대상

~~~
common 81267688af7143e84248f677bc82c71edf207236 77955f0280a5f8d042164e6323259c94c934b927 85f158bcd2716f9afdbfa279b5a46d578ce78329
geo dc034937113e815aa71221b37afa71d4d53a3af4 902f77c431f407398f32e29ef80f32aba46e5fb9 f572671b0a3c3903f052e37b679097cff15d67dc
weather 9f273601ed261fb7b9b9c23afd77011a0d16eda2 f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 aeca36fd48ba532121c762a615a4b9c434a49d9a
map b3368302adaed15f216844e751c3533daa203f11 4fae6b517f5cf46c4832852e2f57214d88a54bbf 1bd0b0729808a40fffef221c335ceec06a857384
manager 7c974d6ca754a4ba421547ffcb8ebebca5303ce5 f9c40beaa79fcd15dd1147bbd448bf26785513b4 fafa964e92d79c94353c2efcb7b3cd0ecf4d8fa1
pinvi 0a35a2bd08a334bc3701379a8338d49a1fd57429 94cbac8c779954bbae69236c71bbdf3f16f7256f 170e90c948e57ef1ec48a6f5fbe9ed9b30f8fc6c
transport 30913216c51840fc364e583e871ad46fc28faa98 38b2ebad3931c177f33bebc5929d34d00ce15303 905b96fc812fd7e71ceffd5cf6d06a3e47c429ac
concierge 208602faeda533b8f2f6b1c7afa72a9bc19dc2c4 0f7e5585c893f4cd2f1f7c1510733de93f7d4aa6 82a9b9746f68a1165183b21d464e6157fede38d3
~~~

## 지적과 후속 처분

- 4A-1·4B-1 P2, 4B-2 P3 FIXED. 수동 롤백 중단 시 두 DB의 OID 대조를 적용하고 복구 문서를 고쳤다.
- 4A-2·4B-3 P1 FIXED. Manager 54ff933과 Common 0a6cc2e에서 중지 전 대상 기록, 응답 유실과 재개 검증을 추가했다. Docker 응답은 격리 대역을 사용했다.
- 4A-3·4B-4 P2 FIXED. Transport c9c6835는 전체 원장에서도 최신 충전 상태를 선택한다. Pinvi 06444b2는 수집 후 10분 경계와 앱 복귀 시 만료를 적용한다.
