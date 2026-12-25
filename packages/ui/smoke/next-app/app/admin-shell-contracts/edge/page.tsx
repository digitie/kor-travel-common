// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { useState } from "react";
import { AdminPageTitle } from "@kor-travel/ui";
import { createCopyButton } from "@kor-travel/ui/copy-button";
import { HelpTip } from "@kor-travel/ui/help-tip";

const CopyButton = createCopyButton({ info: () => {}, error: () => {} });

/** 상단 바의 오른쪽 끝에 작은 단추가 온다. 누르는 자리는 보이는 단추보다 넓다. */
export default function Page() {
  const [copy, setCopy] = useState(false);
  return <>
    <AdminPageTitle title="오른쪽 끝" actions={copy ? <CopyButton label="주소" value="서울" /> : <HelpTip label="상단 바">도움말</HelpTip>} />
    <button type="button" onClick={() => setCopy(true)}>복사 단추로 바꾸기</button>
  </>;
}
