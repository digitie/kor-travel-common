// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 운영 콘솔 상태 레지스트리 — `(domain, status) → {label, tone}`의 단일 정본(설계 §2.3, UX-G5).
// 같은 한글 라벨은 같은 tone이다(시험으로 잠근다). 앱 덮어쓰기는 `createOpsStatusRegistry(overrides)`
// 명시적 확장 표로만 허용한다(예: geo의 run `CANCELED` → warning).

/** UX-G5.1 다섯 tone. */
export type OpsTone = "neutral" | "info" | "success" | "warning" | "destructive";

export type OpsStatusEntry = { readonly label: string; readonly tone: OpsTone };

export type OpsStatusDomain =
  | "run" | "step" | "call" | "schedule" | "sensor" | "freshness" | "flag" | "source"
  | "action_result" | "alert" | "delivery" | "log_level" | "live" | "tick" | "location" | "work_item" | "panel";

/**
 * 앱 고유 상태 domain(예: Concierge 수집 작업 `app:collect_job`). 기본 표에는 없고 `createOpsStatusRegistry`의
 * 확장 표로만 정의한다. `app:` 접두로 공용 domain과 이름이 겹치지 않는다.
 */
export type OpsAppStatusDomain = `app:${string}`;
// 실행 시에는 `app:` 뒤가 소문자로 시작하는 [a-z0-9_.-]만 받는다(개발 모드에서 다른 이름은 throw, 운영에서는 버림).

/** 레지스트리가 조회할 수 있는 domain(공용 + 앱 고유). */
export type OpsAnyStatusDomain = OpsStatusDomain | OpsAppStatusDomain;

/** 실시간 연결 상태(§5.9). */
export type OpsLiveState = "idle" | "connecting" | "live" | "reconnecting" | "polling" | "unauthorized" | "offline";

type Table = Readonly<Record<string, OpsStatusEntry>>;

const e = (label: string, tone: OpsTone): OpsStatusEntry => Object.freeze({ label, tone });

const scheduleTable: Table = { RUNNING: e("사용", "success"), STOPPED: e("중지", "neutral") };

/** 기본 표. `run`의 `STALLED`는 서버 판정 파생 상태(§4.5 `stall`)다. */
export const OPS_STATUS_TABLE: Readonly<Record<OpsStatusDomain, Table>> = {
  run: {
    QUEUED: e("대기 중", "info"),
    NOT_STARTED: e("시작 전", "info"),
    STARTING: e("시작 중", "info"),
    STARTED: e("진행 중", "info"),
    SUSPENDED: e("외부 작업 대기", "info"),
    CANCELING: e("취소 중", "warning"),
    SUCCESS: e("성공", "success"),
    FAILURE: e("실패", "destructive"),
    CANCELED: e("취소됨", "neutral"),
    STALLED: e("정체 의심", "warning"),
  },
  step: {
    PENDING: e("차례 대기", "neutral"),
    RUNNING: e("진행 중", "info"),
    RETRYING: e("재시도 대기", "warning"),
    SUCCEEDED: e("성공", "success"),
    FAILED: e("실패", "destructive"),
    SKIPPED: e("건너뜀", "neutral"),
    INTERRUPTED: e("중단됨", "warning"),
  },
  call: {
    no_response: e("응답 없음", "destructive"),
  },
  schedule: scheduleTable,
  sensor: scheduleTable,
  freshness: {
    fresh: e("신선", "success"),
    due: e("갱신 임박", "info"),
    stale: e("SLA 초과", "warning"),
    failing: e("연속 실패", "destructive"),
    unknown: e("확인 불가", "warning"),
    never_run: e("미실행", "neutral"),
    disabled: e("비활성", "neutral"),
  },
  flag: {
    override: e("코드 기본값과 다름", "warning"),
    overdue: e("tick 지연", "warning"),
    held: e("동결·순환 중", "info"),
    quarantined: e("격리", "warning"),
    cooldown: e("대기 시간", "info"),
    quota_near: e("한도 임박", "warning"),
    quota_exhausted: e("한도 소진", "warning"),
  },
  source: {
    ok: e("정상", "success"),
    stale: e("오래됨", "warning"),
    unavailable: e("확인 불가", "warning"),
  },
  action_result: {
    accepted: e("접수됨", "success"),
    unchanged: e("변경 없음", "neutral"),
    blocked: e("막힘", "warning"),
    unknown: e("결과 미확정", "warning"),
    rejected: e("거부됨", "destructive"),
  },
  alert: {
    open: e("열림", "destructive"),
    acked: e("확인함", "warning"),
    muted: e("음소거", "neutral"),
    resolved: e("해소", "success"),
  },
  delivery: {
    sent: e("보냄", "success"),
    failed: e("실패", "destructive"),
    suppressed: e("억제", "neutral"),
    disabled: e("꺼짐", "neutral"),
    pending: e("전송 대기", "info"),
  },
  // Dagster schedule·sensor tick 상태(§2.3 `tick`).
  tick: {
    STARTED: e("진행 중", "info"),
    SUCCESS: e("성공", "success"),
    FAILURE: e("실패", "destructive"),
    SKIPPED: e("건너뜀", "neutral"),
  },
  // Dagster 코드 위치 로드 상태(§2.3 `location`). 로드 오류는 서버 `error_code`가 있을 때 `LOAD_ERROR`로 다룬다.
  location: {
    LOADING: e("불러오는 중", "info"),
    LOADED: e("정상", "success"),
    LOAD_ERROR: e("로드 오류", "destructive"),
  },
  // 앱 작업 단위(`OpsWorkItem.status`, parity §3.2). 처음 보는 값은 원문 + neutral(앱 덮어쓰기로 더한다).
  work_item: {
    queued: e("대기 중", "info"),
    running: e("진행 중", "info"),
    canceling: e("취소 중", "warning"),
    done: e("완료", "success"),
    failed: e("실패", "destructive"),
    cancelled: e("취소 완료", "neutral"),
  },
  // 앱 상태 패널(`OpsStatusPanel.state`, parity §3.4).
  panel: {
    ok: e("정상", "success"),
    warning: e("주의", "warning"),
    error: e("오류", "destructive"),
    unknown: e("확인 불가", "warning"),
  },
  // 설계 표는 tone만 정한다. 원문 렌더 금지(UX-G5.2)에 맞춰 한글 라벨을 둔다.
  log_level: {
    DEBUG: e("디버그", "neutral"),
    INFO: e("정보", "info"),
    WARNING: e("경고", "warning"),
    ERROR: e("오류", "destructive"),
    CRITICAL: e("치명", "destructive"),
  },
  // 실시간 연결 배지(§2.2·§5.9 상태). 설계 표 밖이지만 같은 레지스트리 불변을 따른다.
  live: {
    idle: e("멈춤", "neutral"),
    connecting: e("연결 중", "info"),
    live: e("실시간", "success"),
    reconnecting: e("재연결 중", "warning"),
    polling: e("주기 조회", "warning"),
    unauthorized: e("인증 필요", "destructive"),
    offline: e("연결 끊김", "warning"),
  },
};

/** HTTP 상태 tone(UX-G5.4): 2xx neutral · 3xx info · 4xx warning · 5xx destructive. 그 밖은 neutral. */
export function httpStatusTone(status: number): OpsTone {
  if (!Number.isInteger(status)) return "neutral";
  if (status >= 300 && status < 400) return "info";
  if (status >= 400 && status < 500) return "warning";
  if (status >= 500 && status < 600) return "destructive";
  return "neutral";
}

export type OpsStatusOverrides = Partial<Record<OpsAnyStatusDomain, Readonly<Record<string, OpsStatusEntry>>>>;

export type OpsStatusRegistry = {
  /** 처음 보는 값은 `{label: 원문, tone: "neutral"}`(개발 모드에서 한 번 경고). */
  get(domain: OpsAnyStatusDomain, value: string | null | undefined): OpsStatusEntry;
  http(status: number | null | undefined): OpsStatusEntry;
  /** 덮어쓰기를 반영한 전체 표(시험·문서용). 앱 domain은 확장 표에 준 것만 있다. */
  readonly table: Readonly<Record<OpsStatusDomain, Table> & Partial<Record<OpsAppStatusDomain, Table>>>;
};

declare const process: { env: { NODE_ENV?: string } } | undefined;

function isDevelopment(): boolean {
  // 번들러가 `process.env.NODE_ENV`를 상수로 바꾼다. 치환이 없는 브라우저에서는 process가 없어 경고하지 않는다.
  return typeof process !== "undefined" && process.env.NODE_ENV !== "production";
}

const warned = new Set<string>();

const EMPTY: OpsStatusEntry = e("—", "neutral");

/** 같은 한글 라벨이 다른 tone을 가지면 그 설명을, 없으면 null(UX-G5.2 불변). */
export function findToneConflict(table: Readonly<Record<string, Table>>): string | null {
  const seen = new Map<string, { tone: OpsTone; where: string }>();
  for (const [domain, entries] of Object.entries(table)) {
    for (const [value, entry] of Object.entries(entries)) {
      const where = `${domain}:${value}`;
      const prior = seen.get(entry.label);
      if (prior && prior.tone !== entry.tone) return `"${entry.label}" ${prior.where}=${prior.tone} · ${where}=${entry.tone}`;
      if (!prior) seen.set(entry.label, { tone: entry.tone, where });
    }
  }
  return null;
}

/** 앱 확장 표를 더한 레지스트리를 만든다. 덮어쓴 표도 같은 라벨⇒같은 tone이어야 한다(개발 모드에서 throw). 기본 표의 다른 값은 그대로다. */
export function createOpsStatusRegistry(overrides: OpsStatusOverrides = {}): OpsStatusRegistry {
  const keys = Object.keys(overrides);
  const invalid = keys.filter((key) => key.startsWith("app:") && !isAppDomain(key));
  if (invalid.length && isDevelopment()) {
    throw new Error(`[ops-status] 앱 domain 이름은 app:소문자로 시작하는 [a-z0-9_.-]여야 합니다: ${invalid.join(", ")}`);
  }
  const appDomains = (keys as OpsAnyStatusDomain[]).filter(isAppDomain);
  const table = Object.fromEntries([
    ...(Object.keys(OPS_STATUS_TABLE) as OpsStatusDomain[]).map((domain) => [
      domain,
      Object.freeze({ ...OPS_STATUS_TABLE[domain], ...overrides[domain] }),
    ]),
    // 앱 domain은 기본 표가 없다. `app:` 접두가 아닌 모르는 domain은 버린다(오타가 조용히 새 domain이 되지 않게).
    ...appDomains.map((domain) => [domain, Object.freeze({ ...overrides[domain] })]),
  ]) as Record<OpsStatusDomain, Table> & Partial<Record<OpsAppStatusDomain, Table>>;
  const conflict = findToneConflict(table as Readonly<Record<string, Table>>);
  if (conflict && isDevelopment()) throw new Error(`[ops-status] 같은 라벨에 다른 tone: ${conflict}`);
  return {
    table,
    get(domain, value) {
      if (value === null || value === undefined || value === "") return EMPTY;
      const entries: Table | undefined = Object.hasOwn(table, domain) ? (table as Record<string, Table>)[domain] : undefined;
      const hit = entries && Object.hasOwn(entries, value) ? entries[value] : undefined;
      if (hit) return hit;
      const tag = `${domain}:${value}`;
      if (isDevelopment() && !warned.has(tag)) {
        warned.add(tag);
        console.warn(`[ops-status] 레지스트리에 없는 값: ${tag}`);
      }
      return { label: value, tone: "neutral" };
    },
    http(status) {
      if (status === null || status === undefined || !Number.isFinite(status)) return EMPTY;
      return { label: String(status), tone: httpStatusTone(status) };
    },
  };
}

function isAppDomain(domain: string): domain is OpsAppStatusDomain {
  return /^app:[a-z][a-z0-9_.-]*$/.test(domain);
}

/** 덮어쓰기 없는 기본 레지스트리. */
export const opsStatusRegistry: OpsStatusRegistry = createOpsStatusRegistry();

/** 기본 레지스트리 조회 단축. */
export function opsStatus(domain: OpsAnyStatusDomain, value: string | null | undefined): OpsStatusEntry {
  return opsStatusRegistry.get(domain, value);
}

/** 원천과 의존 서비스가 공유하는 조회 사유 문구. */
const SOURCE_REASON_LABELS: Readonly<Record<string, string>> = {
  TIMEOUT: "응답 시간 초과",
  UNREACHABLE: "서비스에 연결할 수 없음",
  NOT_CONFIGURED: "연결 설정 없음",
  ACCESS_DENIED: "접근 권한 없음",
  RATE_LIMITED: "요청 횟수 제한 초과",
  REQUEST_TOO_LARGE: "요청 크기 제한 초과",
  INVALID_ORIGIN: "잘못된 요청 출처",
  INVALID_RESPONSE: "잘못된 응답 형식",
  BAD_RESPONSE: "응답 오류",
  QUERY_FAILED: "조회 실패",
  NO_RECENT_SAMPLES: "최근 표본 없음",
  INCOMPLETE_SAMPLES: "일부 표본 누락",
  UPSTREAM_STATUS: "상위 서비스 응답 오류",
  UPSTREAM_UNAVAILABLE: "상위 서비스 확인 불가",
  DAGSTER_UNAVAILABLE: "Dagster 확인 불가",
  NO_RECENT_DAGSTER_UPDATE: "최근 Dagster 갱신 없음",
  LOG_STORE_UNAVAILABLE: "로그 저장소 확인 불가",
  LOG_SEARCH_TRUNCATED: "로그 검색 결과 일부 생략",
  CALL_TARGETS_TRUNCATED: "호출 대상 일부 생략",
};

/** 미등록 사유는 계약의 분류 코드만 표시하고 예외 원문은 노출하지 않는다. */
export function sourceReasonLabel(code: string | null | undefined): string {
  if (!code) return "";
  if (typeof code !== "string" || !/^[A-Z][A-Z0-9_]{0,63}$/.test(code)) return "사유 확인 불가";
  return SOURCE_REASON_LABELS[code] ?? `기타 사유(${code})`;
}

/** 동작 비활성·막힘 이유 코드(`disabled_reason`·`reason_code`) → 문구. */
export const OPS_DISABLED_REASON_LABELS: Readonly<Record<string, string>> = {
  FORBIDDEN: "권한이 없습니다.",
  RUN_NOT_FINISHED: "실행이 아직 끝나지 않았습니다.",
  RUN_NOT_ACTIVE: "현재 실행 상태에서는 정상 취소할 수 없습니다.",
  RUN_NOT_FAILED: "실패한 실행만 재실행할 수 있습니다.",
  PARTIAL_SELECTION: "이 화면에서는 원래 실행 범위를 유지해 재실행할 수 없습니다.",
  APP_STATE_RUN: "해당 작업의 관리 화면에서 다시 실행해 주세요.",
  POLICY_DISABLED: "갱신 정책이 꺼져 있습니다. 데이터셋 정책을 확인하세요.",
  TARGETED_POLICY_DISABLED: "이 데이터셋은 지금 갱신을 쓰지 않게 설정되어 있습니다. 데이터셋 정책을 확인하세요.",
  ALREADY_ACKED: "이미 확인한 실패입니다.",
  ALREADY_REEXECUTED: "이미 재실행을 요청했습니다.",
  ALREADY_RUNNING: "이미 실행 중입니다.",
  ALREADY_STOPPED: "이미 중지되어 있습니다.",
  NOT_MUTED: "음소거된 실패가 아닙니다.",
  NOT_CANCELING: "취소 중인 실행이 아닙니다.",
  NOT_RUNNING: "이미 끝난 실행입니다.",
  NOT_TERMINABLE: "지금은 정상 취소를 받지 않는 실행입니다. 강제 종료를 쓰세요.",
  NOT_FAILED: "실패한 실행이 아닙니다.",
  APP_STATE: "앱 상태를 가진 실행이라 전체 재실행할 수 없습니다.",
  SCOPE_UNKNOWN: "코드 위치·저장소를 알 수 없어 조작할 수 없습니다.",
  COOLDOWN: "대기 시간이 끝나지 않았습니다.",
  RECOVERY_NEEDS_OPERATOR: "자동 복구가 안전하지 않아 운영자 확인이 필요합니다.",
  IDEMPOTENCY_IN_PROGRESS: "같은 요청을 처리하고 있습니다.",
  IDEMPOTENCY_KEY_MISMATCH: "같은 요청 ID로 다른 내용을 보냈습니다.",
  DRY_RUN_UNSUPPORTED: "이 동작은 미리보기(dry-run)를 지원하지 않습니다.",
  REASON_REQUIRED: "사유를 5자 이상 입력해야 합니다.",
  CONFIRM_TEXT_MISMATCH: "확인 문구가 일치하지 않습니다.",
  ACTION_BLOCKED: "지금 상태에서는 실행할 수 없습니다.",
  // parity §3.1(2026-12-17)
  BAD_PARAMS: "입력 형식이 올바르지 않습니다.",
  PARAM_REQUIRED: "필수 입력이 비어 있습니다.",
  PARAM_OUT_OF_RANGE: "입력 값이 허용 범위를 벗어났습니다.",
  PARAM_INVALID_OPTION: "허용되지 않는 선택입니다.",
  PARAM_INVALID_CRON: "cron 형식이 올바르지 않습니다.",
  REVISION_CONFLICT: "그 사이 다른 변경이 저장됐습니다. 최신 값을 확인한 뒤 다시 저장하세요.",
  REVISION_EXHAUSTED: "정책 revision이 소진되어 더 저장할 수 없습니다.",
  NOT_EDITABLE: "편집할 수 없는 항목입니다.",
  ACTION_NOT_UNKNOWN: "결과가 이미 확정된 동작입니다.",
  OPERATOR_CONFIRMED_NOT_APPLIED: "운영자가 반영되지 않았음을 확인했습니다.",
  DAGSTER_UNAVAILABLE: "Dagster에 연결하지 못했습니다.",
  DAGSTER_REJECTED: "Dagster가 요청을 거절했습니다.",
  NOT_FOUND: "대상을 찾지 못했습니다.",
  NO_CHANGES: "바뀐 값이 없습니다.",
  TARGET_UNRESOLVED: "이 대상에 결과를 확인하지 못한 동작이 있습니다. 먼저 결과 확인 처리를 하세요. 다른 사람이 한 동작은 관리자가 처리해야 합니다.",
  ACTION_NOT_RESOLVABLE: "미리보기 동작은 결과 확인 처리를 하지 않습니다.",
  LOCATION_LOAD_FAILED: "코드 위치를 다시 읽었지만 불러오지 못했습니다.",
  // 수집 주기(2026-12-23)
  SCHEDULE_LOCKED: "화면에서 주기를 바꿀 수 없는 수집입니다.",
  INTERVAL_OUT_OF_RANGE: "이 수집에 허용한 간격을 벗어났습니다.",
  DAILY_BUDGET_EXCEEDED: "이 원천에서 쓰기로 한 하루 호출 수를 넘습니다.",
  DAILY_BUDGET_UNKNOWN: "호출 수를 몰라 지금보다 자주 돌릴 수 없습니다.",
  COLLECTION_POLICY_OFF: "갱신을 꺼 둔 자료입니다.",
  ACTION_UNAVAILABLE: "지금은 할 수 없는 동작입니다.",
};

/** 이유 코드 문구. 표에 없으면 일반 문구 + 코드(원문만 단독 렌더하지 않는다). */
export function disabledReasonLabel(code: string | null | undefined): string {
  if (!code) return "";
  return Object.hasOwn(OPS_DISABLED_REASON_LABELS, code)
    ? (OPS_DISABLED_REASON_LABELS[code] as string)
    : `지금은 실행할 수 없습니다(${code}).`;
}
