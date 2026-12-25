// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useEffect } from "react";

/**
 * 브라우저 탭 제목을 `title`로 맞춘다. 빈 값이면 건드리지 않는다.
 * Next는 이동한 뒤 늦게 도착한 metadata로 제목을 다시 쓰므로, 화면이 떠 있는 동안 바뀌면 되돌린다.
 * 화면을 떠나면 앱이 마지막으로 정한 제목을 돌려준다. 다음 화면이 이미 제목을 정했으면 그대로 둔다.
 */
export function useDocumentTitle(title: string) {
  useEffect(() => {
    if (!title) return undefined;
    let fromApp = document.title;
    const apply = () => {
      if (document.title === title) return;
      fromApp = document.title;
      document.title = title;
    };
    apply();
    const observer = new MutationObserver(apply);
    observer.observe(document.head, { childList: true, characterData: true, subtree: true });
    return () => {
      observer.disconnect();
      if (document.title === title) document.title = fromApp;
    };
  }, [title]);
}
