// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { useRef, useState, useSyncExternalStore } from "react";
import { MapDetailOverlay, MapFilterBar, MapFilterField, MapFilterPanel, MapKindFilter, MapStage, MapTabPanel, MapTabs, MapViewTabs, MapWorkspace } from "@kor-travel/ui/map-controls";
import { BasemapPicker, type BasemapLayer } from "@kor-travel/ui/map-engine";
import "@kor-travel/ui/map-engine.css";
import "../map-shell-contracts/map-library.css";

const never = () => () => {};

/** 설치 산출물의 높이·키보드·스크롤 계약만 검증하며 실제 조회는 하지 않는다. */
export default function WorkspaceSmoke() {
  // `?map`이면 바탕지도 고르기, 폭을 다 쓰는 요약, 지도 라이브러리의 출처를 함께 둔다.
  const map = useSyncExternalStore(never, () => window.location.search.includes("map"), () => false);
  // `?map=left`면 출처를 왼쪽 아래에 둔다.
  const left = useSyncExternalStore(never, () => window.location.search.includes("map=left"), () => false);
  // `?labeled`면 상세의 닫기에 글자를, `?long`이면 긴 이름을 적는다.
  const labeled = useSyncExternalStore(never, () => window.location.search.includes("labeled"), () => false);
  const long = useSyncExternalStore(never, () => window.location.search.includes("long"), () => false);
  const [layer, setLayer] = useState<BasemapLayer>("Base");
  const [credit, setCredit] = useState(true);
  const [view, setView] = useState("map");
  const [selected, setSelected] = useState(true);
  const [state, setState] = useState("자료 없음");
  const trigger = useRef<HTMLButtonElement>(null);
  const detail = useRef<HTMLElement>(null);
  const stage = useRef<HTMLDivElement>(null);
  return <main className="workspace-smoke-route" style={{ height: "100dvh", display: "flex", flexDirection: "column", minHeight: 0, padding: 8, boxSizing: "border-box" }}>
    <h1 style={{ fontSize: 16, margin: "0 0 8px" }}>공용 지도 작업면</h1>
    <MapWorkspace expandable>
      <MapFilterPanel triggerRef={trigger} label="지도 필터 · 모든 종류 · 전체 데이터 출처 · 선택 조건 요약">
        <MapFilterBar>
          <MapKindFilter value={["station"]} options={[{ value: "station", label: "역", icon: <span aria-hidden="true">●</span> }, { value: "fuel", label: "주유소" }]} onToggle={() => undefined} />
          <MapFilterField label="데이터 출처" htmlFor="source"><select id="source" value={state} onChange={(event) => setState(event.target.value)}>{["자료 없음", "키 없음", "WebGL 불가", "조회 중"].map((value) => <option key={value}>{value}</option>)}</select></MapFilterField>
        </MapFilterBar>
      </MapFilterPanel>
      <MapTabs value={view} onValueChange={(value) => { if (typeof value === "string") setView(value); }}>
        <MapViewTabs count={0} viewport={null} />
        {["map", "list"].map((value) => <MapTabPanel key={value} value={value}>
          <MapStage ref={stage} tabIndex={-1} view={value === "map" ? "map" : "list"} summary={<div style={{ background: "var(--kt-surface-card)", padding: 4 }}>{map ? "예시 자료 12,345곳 가운데 이 화면에 1,234곳이 보입니다. 마지막 갱신은 오늘 오전 9시이고, 일부 지역은 갱신이 늦었습니다. 확대하면 더 자세히 보입니다. 이 문장은 폭을 다 쓰는 요약을 흉내 낸 것입니다." : "저장 관측 · 갱신 지연"}</div>}
            detail={selected ? <MapDetailOverlay ref={detail} header={long ? "국립공원공단 북한산국립공원사무소 도봉탐방지원센터 앞 임시 공영주차장 제2구역 안내소" : "선택 장소"} collapsible labeledClose={labeled} onDismiss={() => { setSelected(false); (trigger.current?.getClientRects().length ? trigger.current : stage.current)?.focus(); }}>
              {Array.from({ length: 30 }, (_, index) => <p key={index}>상세 정보 {index + 1}</p>)}
            </MapDetailOverlay> : null}>
            {value === "map" ? <div style={{ background: "var(--kt-surface-subtle)", position: "relative" }}>
              <button style={{ position: "absolute", right: 4, top: 4 }} onClick={() => { setSelected(true); requestAnimationFrame(() => detail.current?.focus()); }}>확대</button>
              <span style={{ position: "absolute", left: 4, bottom: 4 }}>지도 출처</span><span>{state}</span>
              {map && <>
              <BasemapPicker value={layer} onChange={setLayer} />
              <div className="maplibregl-map" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}><div className={left ? "maplibregl-ctrl-bottom-left" : "maplibregl-ctrl-bottom-right"} style={{ [left ? "left" : "right"]: 0, bottom: 0 }}>
                <div className={`maplibregl-ctrl maplibregl-ctrl-attrib maplibregl-compact ${credit ? "maplibregl-compact-show" : ""}`}>
                  <button type="button" className="maplibregl-ctrl-attrib-button" aria-label="지도 출처" aria-expanded={credit} onClick={() => setCredit(!credit)} />
                  {credit && <div className="maplibregl-ctrl-attrib-inner"><a href="/map-workspace">© 바탕지도 예시 기관</a></div>}
                </div>
              </div></div>
              </>}
            </div> : <div>{Array.from({ length: 100 }, (_, index) => <p key={index}>목록 {index + 1}</p>)}</div>}
          </MapStage>
        </MapTabPanel>)}
      </MapTabs>
    </MapWorkspace>
  </main>;
}
