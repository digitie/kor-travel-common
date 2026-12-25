// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 상태 레지스트리 불변(설계 §2.3, UX-G5.2): 같은 한글 라벨은 같은 tone, 아는 값은 원문으로 렌더하지 않는다.
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  OPS_STATUS_TABLE, createOpsStatusRegistry, findToneConflict, disabledReasonLabel, httpStatusTone, opsStatus, type OpsStatusDomain,
} from "../src/ops-status";

const TONES = new Set(["neutral", "info", "success", "warning", "destructive"]);

afterEach(() => vi.restoreAllMocks());

describe("운영 상태 레지스트리", () => {
  it("같은 한글 라벨은 레지스트리 전체에서 같은 tone이다", () => {
    const seen = new Map<string, string>();
    for (const [domain, table] of Object.entries(OPS_STATUS_TABLE)) {
      for (const [value, entry] of Object.entries(table)) {
        expect(TONES.has(entry.tone), `${domain}:${value}`).toBe(true);
        const prior = seen.get(entry.label);
        if (prior) expect(entry.tone, `${entry.label} (${domain}:${value})`).toBe(prior);
        seen.set(entry.label, entry.tone);
      }
    }
  });

  it("아는 값은 원문 enum으로 렌더하지 않는다", () => {
    for (const [domain, table] of Object.entries(OPS_STATUS_TABLE)) {
      for (const value of Object.keys(table)) {
        expect(opsStatus(domain as OpsStatusDomain, value).label, `${domain}:${value}`).not.toBe(value);
      }
    }
  });

  it("설계 표의 대표 값", () => {
    expect(opsStatus("run", "FAILURE")).toEqual({ label: "실패", tone: "destructive" });
    expect(opsStatus("run", "CANCELED")).toEqual({ label: "취소됨", tone: "neutral" });
    expect(opsStatus("run", "STALLED")).toEqual({ label: "정체 의심", tone: "warning" });
    expect(opsStatus("sensor", "RUNNING")).toEqual({ label: "사용", tone: "success" });
    expect(opsStatus("freshness", "unknown").tone).toBe("warning");
    expect(opsStatus("action_result", "unknown")).toEqual({ label: "결과 미확정", tone: "warning" });
    expect(opsStatus("log_level", "CRITICAL").tone).toBe("destructive");
    expect(opsStatus("flag", "quota_near")).toEqual({ label: "한도 임박", tone: "warning" });
    expect(opsStatus("call", "no_response")).toEqual({ label: "응답 없음", tone: "destructive" });
  });

  it("HTTP 상태는 class로 tone을 정한다", () => {
    expect([200, 301, 404, 503, 99].map(httpStatusTone)).toEqual(["neutral", "info", "warning", "destructive", "neutral"]);
    expect(createOpsStatusRegistry().http(429)).toEqual({ label: "429", tone: "warning" });
    expect(createOpsStatusRegistry().http(null).label).toBe("—");
  });

  it("처음 보는 값은 원문·neutral이고 개발 모드에서 한 번만 경고한다", () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    expect(opsStatus("step", "WEIRD_NEW")).toEqual({ label: "WEIRD_NEW", tone: "neutral" });
    opsStatus("step", "WEIRD_NEW");
    expect(warn).toHaveBeenCalledTimes(1);
    expect(opsStatus("step", "toString")).toEqual({ label: "toString", tone: "neutral" });
  });

  it("값이 없으면 `—`", () => {
    expect(opsStatus("run", null)).toEqual({ label: "—", tone: "neutral" });
  });

  it("앱 덮어쓰기는 명시적 확장 표로만, 다른 값은 그대로", () => {
    const geo = createOpsStatusRegistry({ run: { CANCELED: { label: "취소됨", tone: "warning" } } });
    expect(geo.get("run", "CANCELED").tone).toBe("warning");
    expect(geo.get("run", "FAILURE")).toEqual(opsStatus("run", "FAILURE"));
    expect(opsStatus("run", "CANCELED").tone).toBe("neutral");
  });

  it("덮어쓴 표가 같은 라벨에 다른 tone을 주면 개발 모드에서 거부한다", () => {
    expect(findToneConflict(OPS_STATUS_TABLE)).toBeNull();
    expect(() => createOpsStatusRegistry({ run: { CANCELED: { label: "실패", tone: "neutral" } } })).toThrow(/실패/);
    // `건너뜀`은 step·tick이 함께 쓰므로 둘을 같이 덮어써야 같은 라벨 ⇒ 같은 tone이 유지된다.
    expect(() => createOpsStatusRegistry({ step: { SKIPPED: { label: "건너뜀", tone: "info" } } })).toThrow(/건너뜀/);
    expect(() => createOpsStatusRegistry({
      step: { SKIPPED: { label: "건너뜀", tone: "info" } }, tick: { SKIPPED: { label: "건너뜀", tone: "info" } },
    })).not.toThrow();
  });

  it("비활성 이유 코드 문구와 대체 문구", () => {
    expect(disabledReasonLabel("NOT_CANCELING")).toBe("취소 중인 실행이 아닙니다.");
    expect(disabledReasonLabel("POLICY_DISABLED")).toBe("갱신 정책이 꺼져 있습니다. 데이터셋 정책을 확인하세요.");
    expect(disabledReasonLabel("TARGETED_POLICY_DISABLED")).not.toContain("TARGETED_POLICY_DISABLED");
    expect(disabledReasonLabel("TARGET_UNRESOLVED")).toContain("다른 사람이 한 동작은 관리자가 처리해야 합니다.");
    expect(disabledReasonLabel("SOMETHING_NEW")).toContain("SOMETHING_NEW");
    expect(disabledReasonLabel("SOMETHING_NEW")).not.toBe("SOMETHING_NEW");
    expect(disabledReasonLabel(null)).toBe("");
    expect(disabledReasonLabel("CONFIRM_TEXT_MISMATCH")).toBe("확인 문구가 일치하지 않습니다.");
    expect(disabledReasonLabel("REASON_REQUIRED")).toContain("5자");
    expect(disabledReasonLabel("ACTION_BLOCKED")).not.toContain("ACTION_BLOCKED");
    expect(disabledReasonLabel("DRY_RUN_UNSUPPORTED")).not.toContain("DRY_RUN_UNSUPPORTED");
    const geoReasonLabels = {
      RUN_NOT_ACTIVE: "현재 실행 상태에서는 정상 취소할 수 없습니다.",
      RUN_NOT_FAILED: "실패한 실행만 재실행할 수 있습니다.",
      PARTIAL_SELECTION: "이 화면에서는 원래 실행 범위를 유지해 재실행할 수 없습니다.",
      APP_STATE_RUN: "해당 작업의 관리 화면에서 다시 실행해 주세요.",
      ALREADY_ACKED: "이미 확인한 실패입니다.",
      ALREADY_REEXECUTED: "이미 재실행을 요청했습니다.",
      ALREADY_RUNNING: "이미 실행 중입니다.",
      ALREADY_STOPPED: "이미 중지되어 있습니다.",
      NOT_MUTED: "음소거된 실패가 아닙니다.",
    };
    for (const [code, label] of Object.entries(geoReasonLabels)) {
      expect(disabledReasonLabel(code)).toBe(label);
    }
    // 설계·Python이 정하지 않은 코드는 표에 두지 않고 대체 문구로 보인다.
    for (const code of ["HELD", "CONFIRM_MISMATCH"]) expect(disabledReasonLabel(code)).toContain(code);
  });
});
