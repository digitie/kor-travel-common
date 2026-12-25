// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { directionsLinks, kakaoPlaceLink, mapSearchLinks } from "../src/map-directions";
import { copyText, shareText } from "../src/share-text";
import { requestUserPosition } from "../src/user-position";

const position = { coords: { latitude: 37.5, longitude: 127 } } as GeolocationPosition;
const ask = vi.fn<Geolocation["getCurrentPosition"]>();
const succeed: Geolocation["getCurrentPosition"] = done => done(position);
const failWith = (code: number): Geolocation["getCurrentPosition"] => (_done, fail) => fail?.({ code } as GeolocationPositionError);

beforeEach(() => {
  ask.mockReset();
  vi.stubGlobal("navigator", { geolocation: { getCurrentPosition: ask } });
  vi.stubGlobal("isSecureContext", true);
});
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

it("대략의 위치로 답하고, 안 되면 정확한 위치로 한 번 더 찾는다", async () => {
  ask.mockImplementationOnce(failWith(3)).mockImplementationOnce(succeed);
  expect(await requestUserPosition()).toEqual({ ok: true, position });
  expect(ask.mock.calls.map(call => call[2]?.enableHighAccuracy)).toEqual([false, true]);
});

it("거부는 다시 묻지 않고, 나머지 실패는 마지막 까닭을 돌려준다", async () => {
  ask.mockImplementationOnce(failWith(1));
  expect(await requestUserPosition()).toEqual({ ok: false, reason: "denied" });
  expect(ask).toHaveBeenCalledTimes(1);
  ask.mockImplementation(failWith(2));
  expect(await requestUserPosition()).toEqual({ ok: false, reason: "unavailable" });
  ask.mockImplementation(failWith(3));
  expect(await requestUserPosition()).toEqual({ ok: false, reason: "timeout" });
  ask.mockImplementation(() => { throw new Error("막힘"); });
  expect(await requestUserPosition()).toEqual({ ok: false, reason: "unavailable" });
});

it("지원하지 않거나 보안 연결이 아니면 묻지 않는다", async () => {
  vi.stubGlobal("isSecureContext", false);
  expect(await requestUserPosition()).toEqual({ ok: false, reason: "insecure" });
  vi.stubGlobal("isSecureContext", true);
  vi.stubGlobal("navigator", {});
  expect(await requestUserPosition()).toEqual({ ok: false, reason: "unsupported" });
  expect(ask).not.toHaveBeenCalled();
});

it("답이 없으면 상한에서 끝내고, 그 뒤의 실패로 다시 묻지 않는다", async () => {
  vi.useFakeTimers();
  const result = requestUserPosition();
  await vi.advanceTimersByTimeAsync(30_000);
  expect(await result).toEqual({ ok: false, reason: "timeout" });
  ask.mock.calls[0]![1]!({ code: 2 } as GeolocationPositionError);
  expect(ask).toHaveBeenCalledTimes(1);
});

it("상한을 끄면 늦은 답도 받는다", async () => {
  vi.useFakeTimers();
  const result = requestUserPosition({ limitMs: Infinity });
  await vi.advanceTimersByTimeAsync(120_000);
  ask.mock.calls[0]![0](position);
  expect(await result).toEqual({ ok: true, position });
});

it("취소하면 바로 끝내고 다음 단계로 넘어가지 않는다", async () => {
  const controller = new AbortController();
  const result = requestUserPosition({ signal: controller.signal });
  controller.abort();
  expect(await result).toEqual({ ok: false, reason: "cancelled" });
  ask.mock.calls[0]![1]!({ code: 3 } as GeolocationPositionError);
  expect(ask).toHaveBeenCalledTimes(1);
  expect(await requestUserPosition({ signal: controller.signal })).toEqual({ ok: false, reason: "cancelled" });
  expect(ask).toHaveBeenCalledTimes(1);
});

it("길찾기 주소는 앱이 쓰던 주소와 글자까지 같다", () => {
  const place = { name: "예시 주유소", address: "서울 중구 예시로 1", latitude: 37.5, longitude: 127.01 };
  expect(directionsLinks(place, { appName: "https://example.test" })).toEqual({
    naverApp: "nmap://route/car?dlat=37.5&dlng=127.01&dname=%EC%98%88%EC%8B%9C+%EC%A3%BC%EC%9C%A0%EC%86%8C&appname=https%3A%2F%2Fexample.test",
    naverWeb: `https://map.naver.com/p/search/${encodeURIComponent("예시 주유소 서울 중구 예시로 1")}`,
    kakao: `https://map.kakao.com/link/to/${encodeURIComponent("예시 주유소")},37.5,127.01`,
    google: "https://www.google.com/maps/dir/?api=1&destination=37.5%2C127.01&travelmode=driving",
    apple: "https://maps.apple.com/directions?destination=37.5%2C127.01&mode=driving",
  });
  expect(mapSearchLinks("가 나").google).toBe(`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent("가 나")}`);
});

it("카카오맵은 이름의 쉼표를 좌표로 읽지 않게 빼고, 주소가 없으면 이름만 찾는다", () => {
  const place = { name: "가,나", address: null, latitude: 37, longitude: 127 };
  expect(kakaoPlaceLink(place)).toBe(`https://map.kakao.com/link/map/${encodeURIComponent("가 나")},37,127`);
  expect(directionsLinks(place, { appName: "시험" }).naverWeb).toBe(`https://map.naver.com/p/search/${encodeURIComponent("가,나")}`);
});

const data = { title: "장소", text: "주소" };
const writeText = vi.fn(async (_text: string) => {});
const browser = (share?: () => Promise<void>, canShare?: () => boolean) =>
  vi.stubGlobal("navigator", { clipboard: { writeText }, ...(share && { share }), ...(canShare && { canShare }) });
const reject = (error: Error) => async () => { throw error; };

it("공유창을 쓰고, 닫으면 복사하지 않는다", async () => {
  writeText.mockClear();
  browser(async () => {});
  expect(await shareText(data, "주소")).toBe("shared");
  browser(reject(new DOMException("닫음", "AbortError")));
  expect(await shareText(data, "주소")).toBe("cancelled");
  expect(writeText).not.toHaveBeenCalled();
});

it("공유창이 없거나 열지 못하면 복사한다. 복사할 글이 없으면 까닭을 나눈다", async () => {
  browser();
  expect(await shareText(data, "주소")).toBe("copied");
  expect(await shareText(data)).toBe("unsupported");
  browser(async () => {}, () => false);
  expect(await shareText(data)).toBe("unsupported");
  browser(reject(new Error("실패")));
  expect(await shareText(data, "주소")).toBe("copied");
  expect(await shareText(data)).toBe("failed");
});

it("복사가 막히면 알린다", async () => {
  vi.stubGlobal("navigator", { clipboard: { writeText: reject(new Error("막힘")) } });
  expect(await copyText("주소")).toBe(false);
  expect(await shareText(data, "주소")).toBe("failed");
  vi.stubGlobal("navigator", {});
  expect(await copyText("주소")).toBe(false);
});
