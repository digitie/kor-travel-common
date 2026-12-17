// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)

/**
 * 입력이 확인 문구와 정확히 같은가. 공백·대소문자를 보정하지 않고 빈 문구는 통과시키지 않는다.
 * 서버 계약과 같은 비교이며 `ops-confirm`과 `typed-confirm-field`가 함께 쓴다.
 */
export function typedConfirmMatches(value: string, phrase: string): boolean {
  return phrase.length > 0 && value === phrase;
}
