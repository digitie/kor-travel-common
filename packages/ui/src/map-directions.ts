// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Origin: kor-travel-transport@29ef9582aebb54658e2968caa8b39a36d203f43f packages/kor-travel-transport-admin/frontend/lib/fuel-station-links.ts (GPL-3.0-or-later)
// Derived-From: stationMapLinks, directionsUrl
// Modified: 2026-12-25 — 주유소에 매인 이름과 표시 문구를 빼고 주소만 만든다. 카카오맵의 이름에서 쉼표를 뺀다.

export type MapDestination = { name: string; latitude: number; longitude: number; address?: string | null };

/** 카카오맵은 쉼표로 이름과 좌표를 나눈다. 이름에 쉼표가 있으면 다른 곳을 연다. */
const kakao = (kind: "to" | "map", { name, latitude, longitude }: MapDestination) =>
  `https://map.kakao.com/link/${kind}/${encodeURIComponent(name.replaceAll(",", " "))},${latitude},${longitude}`;

/** 좌표를 모를 때 쓰는 검색 주소. 이름과 주소를 이어서 넘긴다. */
export function mapSearchLinks(query: string) {
  const text = encodeURIComponent(query);
  return {
    naver: `https://map.naver.com/p/search/${text}`,
    google: `https://www.google.com/maps/search/?api=1&query=${text}`,
  };
}

/**
 * 그곳까지 가는 길을 여는 주소. 어느 앱을 어떤 이름으로 보일지는 앱이 정한다.
 * `naverApp`은 휴대폰에 깔린 앱을 여는 주소라 PC에서는 `naverWeb`을 쓴다. `appName`은 네이버지도에 알리는 우리 앱의 이름이나 주소다.
 */
export function directionsLinks(destination: MapDestination, { appName }: { appName: string }) {
  const { name, address, latitude, longitude } = destination;
  const point = `${latitude},${longitude}`;
  return {
    naverApp: `nmap://route/car?${new URLSearchParams({ dlat: String(latitude), dlng: String(longitude), dname: name, appname: appName })}`,
    naverWeb: mapSearchLinks([name, address].filter(Boolean).join(" ")).naver,
    kakao: kakao("to", destination),
    google: `https://www.google.com/maps/dir/?${new URLSearchParams({ api: "1", destination: point, travelmode: "driving" })}`,
    apple: `https://maps.apple.com/directions?${new URLSearchParams({ destination: point, mode: "driving" })}`,
  };
}

/** 길찾기가 아니라 그 자리를 카카오맵에서 보는 주소. */
export const kakaoPlaceLink = (destination: MapDestination) => kakao("map", destination);
