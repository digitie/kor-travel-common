// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// BackDismissRoot가 없는 앱. 라우터가 먼저 연결된 뒤 훅이 연결된다.
import "@kor-travel/ui/detail-sheet.css";
import { BackDismissContracts } from "../back-dismiss-contracts/contracts";

export default function Page() {
  return <BackDismissContracts />;
}
