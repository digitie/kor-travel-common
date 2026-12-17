// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { describe, expect, it } from "vitest";
import {
  NEUTRAL_TILE_DATA_URI, isVWorldApiKeyConfigured, keylessMapStyle, keylessTransformRequest,
  parseVWorldBrowserKey, readVWorldBrowserKey, vworldBrowserKeyWarning,
} from "../src/vworld-key.js";

// 실제 키처럼 보이지 않는 시험용 값만 쓴다.
const SAMPLE = "TEST-0000-0000-0000-SAMPLE";

describe("VWorld 브라우저 키 판정", () => {
  it("앞뒤 공백·CR을 걷어 내고 URL 안전 문자만 받는다", () => {
    expect(parseVWorldBrowserKey(`  ${SAMPLE}\r\n`)).toEqual({ status: "ok", key: SAMPLE });
    expect(isVWorldApiKeyConfigured(` ${SAMPLE} `)).toBe(true);
  });

  it.each([undefined, null, "", "   ", 42])("값이 없으면 missing (%s)", (raw) => {
    expect(parseVWorldBrowserKey(raw)).toEqual({ status: "missing", key: "" });
  });

  it.each(["your_vworld_key_here", "CHANGE_ME", "changeme", "replace-me", "<vworld-key>", "placeholder"])(
    "자리표시자는 키 없음으로 본다 (%s)", (raw) => {
      expect(parseVWorldBrowserKey(raw)).toEqual({ status: "placeholder", key: "" });
      expect(isVWorldApiKeyConfigured(raw)).toBe(false);
    },
  );

  it.each(['"quoted"', "has space", "a/b", "a?b=c", "x".repeat(257)])("형식이 다르면 malformed (%s)", (raw) => {
    expect(parseVWorldBrowserKey(raw)).toEqual({ status: "malformed", key: "" });
  });

  it("호출자가 정한 env 이름에서 읽는다", () => {
    expect(readVWorldBrowserKey({ APP_KEY: SAMPLE }, "APP_KEY").status).toBe("ok");
    expect(readVWorldBrowserKey({}, "APP_KEY").status).toBe("missing");
  });

  it("경고 문구에는 env 이름과 상태만 있고 값은 없다", () => {
    expect(vworldBrowserKeyWarning({ status: "ok", key: SAMPLE }, { envName: "APP_KEY" })).toBeNull();
    const malformed = parseVWorldBrowserKey("bad value with secret-ish text");
    const warning = vworldBrowserKeyWarning(malformed, { envName: "APP_KEY", label: "ktc-ui" });
    expect(warning).toContain("APP_KEY");
    expect(warning).toContain("[ktc-ui]");
    expect(warning).not.toContain("secret-ish");
  });
});

describe("키 없는 배경", () => {
  it("원격 source 없이 배경 한 층만 둔다", () => {
    const style = keylessMapStyle();
    expect(style.version).toBe(8);
    expect(style.sources).toEqual({});
    expect(style.layers).toEqual([{ id: "kt-keyless-background", type: "background", paint: { "background-color": "#edf1f5" } }]);
    expect(keylessMapStyle(null).layers).toEqual([]);
  });

  it("모든 요청을 로컬 데이터 URI로 바꾼다", () => {
    expect(keylessTransformRequest()).toEqual({ url: NEUTRAL_TILE_DATA_URI });
    expect(NEUTRAL_TILE_DATA_URI.startsWith("data:image/png;base64,")).toBe(true);
  });
});
