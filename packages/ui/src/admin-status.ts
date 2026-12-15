// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-weather@e88ec2b3a8c6af4dd3398814941268229d19d0ef packages/kor-travel-weather-admin/frontend/lib/status-label.ts (GPL-3.0-or-later)
// Derived-From: STATUS_LABELS, STATUS_TONE, normalizeStatusKey, statusLabel, toneFor, httpStatusTone
// Modified: 2026-12-15 — 관리자 라벨과 톤을 한 행에 묶고 운영 콘솔의 도메인별 판정과 구분했다.
import type { OpsTone } from "./ops-status.js";

// 앱별 배지 색상과 도메인 예외는 소비자가 정한다. 두 조회표는 같은 행에서 만든다.
function statusTables(entries: Record<string, readonly [string, OpsTone]>) {
  // 서버가 보낸 미등록 키가 Object.prototype의 속성과 겹쳐도 원문으로 표시한다.
  const labels: Record<string, string> = Object.create(null);
  const tones: Record<string, OpsTone> = Object.create(null);
  for (const [key, [label, tone]] of Object.entries(entries)) {
    labels[key] = label;
    tones[key] = tone;
  }
  return { labels: Object.freeze(labels), tones: Object.freeze(tones) };
}

export const { labels: ADMIN_STATUS_LABELS, tones: ADMIN_STATUS_TONES } = statusTables({
  // 정상과 완료
  ok: ["정상", "success"],
  normal: ["정상", "success"],
  success: ["성공", "success"],
  succeeded: ["성공", "success"],
  done: ["완료", "success"],
  completed: ["완료", "success"],
  active: ["활성", "success"],
  ready: ["준비됨", "success"],
  accepted: ["수락됨", "success"],
  merged: ["병합됨", "success"],
  resolved: ["해결됨", "success"],
  started: ["시작됨", "success"],
  uploading: ["업로드중", "info"],
  applied: ["반영됨", "success"],
  curated: ["큐레이션됨", "success"],
  validated: ["검증됨", "success"],
  loaded: ["적재됨", "success"],
  implemented: ["구현됨", "success"],
  fresh: ["최신", "success"],
  published: ["공개", "success"],
  included: ["포함됨", "success"],
  imported: ["반영됨", "success"],
  promoted: ["승격됨", "success"],
  delivered: ["전달됨", "success"],
  reconciled: ["정합화됨", "success"],
  // 결과가 확정된 confirmed와 사람이 인지한 acknowledged를 구분한다.
  confirmed: ["확인 완료", "success"],
  confirmed_applied: ["반영 확인", "success"],
  confirmed_not_applied: ["미반영 확인", "success"],
  allowed: ["허용", "success"],
  saved: ["저장됨", "success"],
  recorded: ["기록됨", "success"],
  finalized: ["확정됨", "success"],
  found: ["발견됨", "success"],
  managed: ["관리됨", "success"],
  // 검토를 기다리는 pending과 실행 순서를 기다리는 queued는 라벨과 톤이 다르다.
  queued: ["실행 대기", "info"],
  pending: ["대기", "warning"],
  loading: ["로딩중", "info"],
  running: ["실행중", "info"],
  starting: ["시작중", "info"],
  dry_run: ["모의실행", "info"],
  validating: ["검증중", "info"],
  in_progress: ["진행중", "info"],
  materializing: ["구체화중", "info"],
  scheduled: ["예정됨", "info"],
  planned: ["예정됨", "info"],
  // 행사 진행과 기계 작업 진행을 구분한다.
  ongoing: ["행사중", "success"],
  acknowledged: ["확인됨", "info"],
  open: ["열림", "warning"],
  candidate: ["후보", "info"],
  uploaded: ["업로드됨", "info"],
  canceling: ["취소중", "info"],
  deleting: ["삭제중", "info"],
  paused: ["일시정지", "warning"],
  connecting: ["연결중", "info"],
  reconnecting: ["재연결중", "warning"],
  live: ["실시간", "success"],
  polling: ["폴링 보완", "info"],
  leased: ["처리중", "info"],
  preparing: ["준비중", "info"],
  armed: ["대기중", "info"],
  // 실패, 제한 및 종료
  error: ["오류", "destructive"],
  failed: ["실패", "destructive"],
  failure: ["실패", "destructive"],
  // 정상 취소는 중립이고 취소 요청 자체가 실패한 cancel_failed만 오류다.
  cancelled: ["취소됨", "neutral"],
  canceled: ["취소됨", "neutral"],
  unavailable: ["사용불가", "destructive"],
  unauthorized: ["로그인 필요", "destructive"],
  critical: ["심각", "destructive"],
  rejected: ["거절됨", "destructive"],
  denied: ["거부됨", "destructive"],
  inactive: ["비활성", "neutral"],
  deleted: ["삭제됨", "neutral"],
  disabled: ["비활성화", "neutral"],
  expired: ["만료됨", "neutral"],
  archived: ["보관됨", "neutral"],
  deprecated: ["지원중단", "neutral"],
  revoked: ["폐기됨", "neutral"],
  skipped: ["건너뜀", "neutral"],
  validation_failed: ["검증실패", "destructive"],
  load_failed: ["적재실패", "destructive"],
  cancel_failed: ["취소 실패", "destructive"],
  terminal_record_failed: ["기록 실패", "destructive"],
  not_found: ["없음", "neutral"],
  degraded: ["저하됨", "warning"],
  manual_required: ["수동 필요", "warning"],
  manual_review: ["수동 검토", "warning"],
  provider_needed: ["공급자 필요", "warning"],
  manual_only: ["수동 전용", "warning"],
  ended: ["종료됨", "neutral"],
  stopped: ["중지됨", "neutral"],
  ignored: ["무시됨", "neutral"],
  hidden: ["숨김", "neutral"],
  not_started: ["시작 전", "neutral"],
  never_run: ["미실행", "neutral"],
  stale: ["오래됨", "warning"],
  overdue: ["오래됨", "warning"],
  blocked: ["차단됨", "destructive"],
  dead: ["데드레터", "destructive"],
  dead_letter: ["데드레터", "destructive"],
  quarantined: ["격리", "warning"],
  invalid: ["형식 오류", "destructive"],
  unmatched: ["미일치", "warning"],
  review_required: ["수동 검토", "warning"],
  ambiguous: ["후보 다수", "warning"],
  mismatch: ["불일치", "warning"],
  pending_verification: ["검증 대기", "warning"],
  retry: ["재시도", "warning"],
  retryable: ["재시도 가능", "warning"],
  fenced: ["펜스 차단", "warning"],
  restore_fenced: ["복원 펜스", "warning"],
  orphan: ["고아 항목", "warning"],
  missing: ["누락", "warning"],
  transient: ["일시적", "warning"],
  permanent: ["영구적", "destructive"],
  retired: ["종료", "neutral"],
  suppressed: ["비공개", "neutral"],
  superseded: ["대체됨", "neutral"],
  // 초안, 로그 수준 및 기타 상태
  draft: ["초안", "info"],
  valid: ["유효", "info"],
  unknown: ["알수없음", "neutral"],
  none: ["없음", "neutral"],
  info: ["정보", "info"],
  warning: ["경고", "warning"],
  debug: ["디버그", "neutral"],
  standby: ["대기 모드", "neutral"],
  canonical: ["정본", "neutral"],
  no_data: ["데이터 없음", "neutral"],
  unchanged: ["변경 없음", "neutral"],
  not_applicable: ["해당 없음", "neutral"],
  not_requested: ["미요청", "neutral"],
  already_terminal: ["이미 종료", "neutral"],
  cleared: ["해제됨", "neutral"],
  consumed: ["소비됨", "neutral"],
  uncertain: ["불확실", "warning"],
});

export function normalizeAdminStatusKey(status: string): string {
  return status.trim().toLowerCase().replace(/-/g, "_");
}

export function adminStatusLabel(status: string | null | undefined): string {
  if (status == null) return "";
  return ADMIN_STATUS_LABELS[normalizeAdminStatusKey(status)] ?? status;
}

export function adminStatusTone(status: string | null | undefined): OpsTone {
  if (status == null) return "neutral";
  return ADMIN_STATUS_TONES[normalizeAdminStatusKey(status)] ?? "neutral";
}

/** 관리자 배지는 문자열 앞의 정수를 읽으며 600 이상도 오류로 표시한다. */
export function adminHttpStatusTone(code: number | string | null | undefined): OpsTone {
  const numeric = typeof code === "number" ? code : Number.parseInt(code ?? "", 10);
  if (!Number.isFinite(numeric)) return "neutral";
  if (numeric >= 500) return "destructive";
  if (numeric >= 400) return "warning";
  if (numeric >= 300) return "info";
  return "neutral";
}
