// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
import { Card, CardContent } from "@kor-travel/ui/card";
import { createStatStrip, type StatStripProps } from "@kor-travel/ui/stat-strip";

const setup = {
  Link: ({ href, className, children }: { href: string; className: string; children: React.ReactNode }) => <a href={href} className={className}>{children}</a>,
  HelpTip: () => null,
  formatCount: (value: number | null) => value?.toLocaleString("ko-KR") ?? "—",
};
const StatStrip = createStatStrip(setup);
/** 앱이 격자를 직접 넘기던 방식. 전과 같아야 한다. */
const AppGrid = createStatStrip({ ...setup, classes: { grid: "grid grid-cols-[repeat(auto-fit,minmax(9rem,1fr))] gap-y-4 [&>*:not(:first-child)]:border-l [&>*:not(:first-child)]:border-border" } });

// 모두 지어낸 값이다.
const items = ["장소", "사진", "영업시간", "축제", "해수욕장", "주차장", "정류장"].map((label, index) => ({ label, value: 1234 * (index + 1), unit: "개", caption: "오늘 갱신", href: "#list" }));
const cases: readonly [name: string, count: number, props?: Partial<StatStripProps>, card?: boolean][] = [
  ["세 칸", 3], ["네 칸, 폭마다 정한 열", 4, { className: "grid-cols-1 sm:grid-cols-2 xl:grid-cols-4", size: "lg" }, true], ["일곱 칸", 7],
  ["테두리", 7, { framed: true }],
];

export default function Page() {
  return (
    <main className="mx-auto grid w-full max-w-6xl grid-cols-[minmax(0,1fr)] gap-8 p-4">
      <h1 className="text-lg font-semibold">숫자 요약</h1>
      {cases.map(([name, count, props, card]) => {
        const strip = <StatStrip ariaLabel={name} items={items.slice(0, count)} {...props} />;
        return (
          <section key={name} data-case={name} className="grid grid-cols-[minmax(0,1fr)] gap-2">
            <h2 className="text-sm font-medium">{name}</h2>
            {card ? <Card size="sm"><CardContent data-edge="">{strip}</CardContent></Card> : <div data-edge="">{strip}</div>}
          </section>
        );
      })}
      <section data-app-grid="" className="grid grid-cols-[minmax(0,1fr)] gap-2">
        <h2 className="text-sm font-medium">앱이 격자를 넘긴 것</h2>
        <AppGrid ariaLabel="앱 격자" items={items.slice(0, 3)} />
      </section>
    </main>
  );
}
