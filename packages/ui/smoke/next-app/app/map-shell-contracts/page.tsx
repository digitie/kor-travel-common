// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { useState, useSyncExternalStore } from "react";
import { useBackDismiss } from "@kor-travel/ui/back-dismiss";
import { DetailSheet, DetailSheetBody, DetailSheetClose, DetailSheetHandle, DetailSheetHeader, DetailSheetTitle } from "@kor-travel/ui/detail-sheet";
import { MAP_SHELL_WIDE, MapClusterMark, MapDot, MapFacts, MapListSheet, MapMark, MapRow, MapRows, MapSearchResults, MapShell, MapShellBody, MapShellChip, MapShellChips, MapShellSearch, MapShellTop, useMapSheet } from "@kor-travel/ui/map-shell";
import { BasemapNotice } from "@kor-travel/ui/map-engine";
import { useMediaQuery } from "@kor-travel/ui/use-media-query";

const places = Array.from({ length: 30 }, (_, i) => `장소 ${i + 1}`);

const never = () => () => {};

/** 지도 라이브러리가 넣는 축척과 여닫는 출처를 같은 이름과 크기로 둔다. */
function MapLibraryControls({ scale }: { scale: boolean }) {
  const [credit, setCredit] = useState(true);
  return <div className="maplibregl-map"><div className="maplibregl-ctrl-bottom-right">
        {scale && <div className="maplibregl-ctrl maplibregl-ctrl-scale" style={{ width: 118 }}>10 km</div>}
        <div className={`maplibregl-ctrl maplibregl-ctrl-attrib maplibregl-compact ${credit ? "maplibregl-compact-show" : ""}`}>
          <button type="button" className="maplibregl-ctrl-attrib-button" aria-label="지도 출처" aria-expanded={credit} onClick={() => setCredit(!credit)} />
          {credit && <div className="maplibregl-ctrl-attrib-inner">© 바탕지도 예시 기관 | 지도 라이브러리</div>}
        </div>
      </div></div>;
}

const MORE = ["수목원", "자연휴양림", "숲길", "치유의숲", "생태공원", "정원", "박물관"];
/** 칩이 두 줄이 되게 더 두는 것. */
const moreChips = (onPress: (name: string) => void) => MORE.map(name => <MapShellChip key={name} pressed mark={<MapDot color="var(--kt-brand)" />} onClick={() => onPress(name)}>{name}</MapShellChip>);

/** 지도 자리에는 색만 칠한다. 배치, 겹치는 차례, 뒤로 가기, 초점을 본다. */
export default function Page() {
  // 서버가 보낸 HTML에는 없다. 시험은 이 표시를 보고 누르거나 적기 시작한다.
  const ready = useSyncExternalStore(never, () => true, () => false);
  // `?notice`면 바탕지도 중단 안내를 함께 띄운다.
  const notice = useSyncExternalStore(never, () => window.location.search.includes("notice"), () => false);
  // `?scale`이면 지도 라이브러리가 넣는 축척과 여닫는 출처를 같은 이름과 크기로 둔다.
  const scale = useSyncExternalStore(never, () => window.location.search.includes("scale"), () => false);
  // `?attribution`면 축척 없이 여닫는 출처만 둔다. `?chips`면 칩이 두 줄이 되게 여덟 개 둔다.
  const attribution = useSyncExternalStore(never, () => window.location.search.includes("attribution"), () => false);
  const chips = useSyncExternalStore(never, () => window.location.search.includes("chips"), () => false);
  const wide = useMediaQuery(MAP_SHELL_WIDE);
  const [on, setOn] = useState(true);
  const [expanded, setExpanded] = useState(false);
  const [query, setQuery] = useState({ text: "", key: 0 });
  const [pressed, setPressed] = useState("");
  const [place, setPlace] = useState<string>();
  const clear = () => setQuery(last => ({ text: "", key: last.key + 1 }));
  const { sheet, cover, onFrameChange } = useMapSheet({ wide, listed: on, detailOpen: place !== undefined });
  useBackDismiss({ open: expanded && !wide, onDismiss: () => setExpanded(false) });
  useBackDismiss({ open: query.text !== "", onDismiss: clear });
  const rows = (names: string[]) => <MapRows>{names.map(name => <MapRow key={name} mark={<MapDot color="var(--kt-brand)" />} title={name} aside="1km" lines={["예시 설명"]} onSelect={() => setPlace(name)} />)}</MapRows>;
  return <MapShell sheet={sheet} detailOpen={place !== undefined} panel={<>
    <MapShellTop title="예시 지도">
      <MapShellSearch label="장소 찾기" placeholder="장소 이름" value={query.text} resetKey={query.key} onClear={clear} onCommit={text => { setPlace(undefined); setQuery(last => ({ ...last, text })); }} />
      {place === undefined && (wide || !query.text) && <MapShellChips label="종류"><MapShellChip pressed={on} mark={<MapDot color="var(--kt-brand)" />} onClick={() => setOn(!on)}>장소</MapShellChip>{chips && moreChips(setPressed)}</MapShellChips>}
    </MapShellTop>
    <MapShellBody>
      <MapListSheet label="이 화면의 장소" expanded={expanded} onExpandedChange={setExpanded} hidden={place !== undefined || query.text !== ""} onFrameChange={onFrameChange}
        head={<><button type="button" data-testid="head-button" className="float-right h-11 w-11" onClick={() => setPressed("목록")}>새로</button><h2>이 화면</h2><p className="kt-map-quiet">{on ? "장소 30곳" : "종류를 골라 주세요."}</p></>} foot={<span>출처 예시</span>}>{on && rows(places)}</MapListSheet>
      <MapSearchResults open={query.text !== ""} label="검색 결과" status="1곳" hidden={place !== undefined}>{rows([`${query.text} 결과`])}</MapSearchResults>
      <DetailSheet open={place !== undefined} contentKey={place} onClose={() => setPlace(undefined)} dockedQuery={MAP_SHELL_WIDE} className="kt-map-shell-detail">
        <DetailSheetHandle><span /></DetailSheetHandle><DetailSheetHeader><button type="button" data-testid="detail-button" className="h-11 w-11 shrink-0" onClick={() => setPressed("상세")}>뒤로</button><DetailSheetTitle>{place}</DetailSheetTitle><DetailSheetClose /></DetailSheetHeader>
        <DetailSheetBody><MapFacts items={[["주소", "예시로 1"]]} /></DetailSheetBody>
      </DetailSheet>
    </MapShellBody>
  </>}>
    <div className="kt-map-shell-map bg-kt-surface-muted" role="region" aria-label="지도" data-cover={cover} data-pressed={pressed} data-ready={ready || undefined}>
      <div data-testid="mark" className="absolute top-1/4 left-1/2"><MapMark label="2/5">가나다라</MapMark></div>
      <div data-testid="cluster" className="absolute top-1/4 left-1/4"><MapClusterMark count={120} /></div>
      {scale || attribution ? <MapLibraryControls scale={scale} /> : <div data-testid="attribution" className="maplibregl-ctrl-bottom-right absolute h-6">© 예시</div>}
      <button type="button" className="kt-map-shell-locate" aria-label="내 위치로" onClick={() => setPressed("위치")}>◎</button>
      {notice && <BasemapNotice onRetry={() => setPressed("다시")} onDismiss={() => setPressed("닫기")} />}
    </div>
  </MapShell>;
}
