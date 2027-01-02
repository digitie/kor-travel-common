## 2027-01-02 — 역주소의 도로명 코드가 법정동 코드를 덮어쓰던 결함 수정

- VWorld를 `type=both`로 부르면 도로명 항목의 `level4LC`는 7자리 도로명 코드다. `VworldKakaoAddressResolver`가 항목 구분 없이 `legal_dong_code`에 적어 지번 항목의 10자리 코드를 잃었다.
- 지번 항목의 10자리 숫자만 적는다. 지번 항목이 없거나 형식이 다르면 `legal_dong_code`를 비운다. `admin_dong_code`와 Kakao 보조 조회는 그대로다.
- 이미 저장된 7자리 값은 다시 조회할 때까지 남는다. 읽는 앱은 10자리 여부를 확인해야 한다.
- 다음: 새 Python 판을 내면 해석기를 쓰는 앱에 반영한다.
