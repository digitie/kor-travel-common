// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)

// 소비자의 @theme inline이 크기와 줄 높이를 빌드 때 확정하므로 변수 재정의만으로는 맞지 않는다.
// 목록·사용량과 별도 포털에 뜨는 각 창에서만 공용 척도를 적용하고 색은 앱에 맡긴다.
export const KEY_LAYOUT = [
  "font-kt-sans text-[length:var(--text-kt-sm)] leading-[1.5] tracking-normal [font-feature-settings:normal]",
  "[&_.cn-font-heading]:font-kt-sans [&_.font-mono]:font-kt-mono",
  "[&_.text-xs]:text-kt-xs [&_.text-sm]:text-kt-sm [&_.text-base]:text-kt-sm",
  "[&_.rounded-lg]:rounded-kt-control [&_.rounded-xl]:rounded-kt-panel",
  "[&_.rounded-t-xl]:rounded-t-kt-panel [&_.rounded-b-xl]:rounded-b-kt-panel",
  "[&_.rounded-sm]:rounded-[2px] [&_[data-slot=badge]]:rounded-full",
  "[&_button]:rounded-kt-control [&_button]:text-kt-xs [&_button]:leading-[1.5]",
  "[&_button]:min-w-[max(44px,2.75rem)] [&_button]:min-h-[max(44px,2.75rem)]",
  "[&_summary]:min-h-[max(44px,2.75rem)]",
].join(" ");

export const KEY_DIALOG = [
  KEY_LAYOUT, "rounded-[var(--kt-radius-panel)]",
  "[&_:is(input:not([type=radio]),select)]:min-h-[max(44px,2.75rem)]",
  "[&_:is(input:not([type=radio]),select)]:min-w-[max(44px,2.75rem)]",
  "[&_:is(input:not([type=radio]),select)]:text-kt-sm",
  "[&_[data-slot=dialog-title]]:pr-11 [&_[data-slot=dialog-title]]:leading-[1.5]",
].join(" ");

// 좁은 화면에서도 취소 → 확인 순서가 Tab 이동과 같고, 확대 시에는 줄바꿈한다.
export const KEY_FOOTER = "flex-row flex-wrap gap-2 [&_button]:h-auto [&_button]:whitespace-normal max-sm:[&_button]:flex-1";
