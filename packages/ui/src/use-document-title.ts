// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useEffect } from "react";

/**
 * 브라우저 탭 제목을 `title`로 맞춘다. 빈 값이면 건드리지 않는다.
 * Next는 이동한 뒤 늦게 도착한 metadata로 제목을 다시 쓰므로, 화면이 떠 있는 동안 바뀌면 되돌린다.
 * 다른 코드도 제목을 되돌리면 끝없이 다투므로 1초에 열 번을 넘기면 물러선다.
 * 화면을 떠나면 앱이 마지막으로 정한 제목을 돌려준다. 다음 화면이 이미 제목을 정했으면 그대로 둔다.
 */
export function useDocumentTitle(text: string) {
  // `document.title`은 이어진 빈칸과 줄바꿈을 한 칸으로 줄여 돌려준다. 같은 모양으로 맞추지 않으면 늘 다르다고 보고 되돌리기를 되풀이한다.
  const title = text.replace(/[\t\n\f\r ]+/g, " ").trim();
  useEffect(() => {
    if (!title) return undefined;
    let fromApp = document.title;
    let since = performance.now();
    let times = 0;
    const apply = () => {
      if (document.title === title) return;
      const now = performance.now();
      if (now - since > 1000) { since = now; times = 0; }
      times += 1;
      if (times > 10) { observer.disconnect(); return; }
      fromApp = document.title;
      document.title = title;
    };
    const observer = new MutationObserver(apply);
    apply();
    observer.observe(document.head, { childList: true, characterData: true, subtree: true });
    return () => {
      observer.disconnect();
      if (document.title === title) document.title = fromApp;
    };
  }, [title]);
}
