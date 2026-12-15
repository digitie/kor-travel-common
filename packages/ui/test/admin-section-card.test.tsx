// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";
import { AdminSectionCard } from "../src/admin-section-card.js";

it("기본 섹션은 작은 카드와 2단계 제목만 두고 비어 있는 슬롯은 생략한다", () => {
  const { container } = render(<AdminSectionCard title="실행" ariaLabel="  ">본문</AdminSectionCard>);
  expect(container.querySelector('[data-slot="card"]')).toHaveAttribute("data-size", "sm");
  expect(screen.getByRole("heading", { name: "실행", level: 2 })).toBeVisible();
  expect(container.querySelector('[data-slot="card-header"]')).toHaveClass("border-kt-border");
  expect(screen.getByRole("heading")).toHaveClass("group-data-[size=sm]/card:text-[length:var(--text-kt-md)]");
  expect(screen.queryByRole("region")).toBeNull();
  expect(screen.getByText("본문")).toHaveClass("space-y-4");
  for (const slot of ["description", "action", "footer"]) {
    expect(container.querySelector(`[data-slot="card-${slot}"]`)).toBeNull();
  }
});

it("이름 있는 영역의 제목 단계와 슬롯, 앱별 크기와 스타일을 보존한다", () => {
  render(<AdminSectionCard title={<span>운행</span>} headingLevel={3} ariaLabel="운행 현황"
    size="default" className="w-full" titleClassName="font-bold" descriptionClassName="text-sm"
    description="오늘" actions={<button>새로고침</button>} contentClassName="space-y-2" footer="합계">
    목록
  </AdminSectionCard>);
  const region = screen.getByRole("region", { name: "운행 현황" });
  expect(region).toHaveClass("w-full");
  expect(region).toHaveAttribute("data-size", "default");
  const card = within(region);
  expect(card.getByRole("heading", { name: "운행", level: 3 })).toHaveClass("font-bold");
  expect(card.getByText("오늘")).toHaveClass("text-sm");
  expect(card.getByRole("button", { name: "새로고침" }).parentElement).toHaveAttribute("data-slot", "card-action");
  expect(card.getByText("목록")).toHaveClass("space-y-2");
  expect(card.getByText("목록")).not.toHaveClass("space-y-4");
  expect(card.getByText("합계")).toHaveAttribute("data-slot", "card-footer");
});

it.each([1, 2, 3, 4, 5, 6] as const)("제목 단계를 %i로 지정해도 긴 한글 제목을 온전히 제공한다", (headingLevel) => {
  const title = "행정구역별 대중교통 정보 수집 현황과 최근 변경된 정류장별운행시간표검증결과";
  render(<AdminSectionCard title={title} headingLevel={headingLevel}>수집 기록</AdminSectionCard>);
  const heading = screen.getByRole("heading", { level: headingLevel, name: title });
  expect(heading).toHaveClass("break-keep", "wrap-anywhere", "font-semibold");
  expect(heading.closest('[data-slot="card"]')).toHaveClass("@container/section");
});

it("좁은 카드에서 세로로 쌓이는 동작은 제목 다음부터 본문 앞까지 작성 순서로 탐색한다", async () => {
  const user = userEvent.setup();
  render(<AdminSectionCard title="운행 안내" description="선택한 지역의 운행 기록입니다."
    actions={<><button>운행 정보 새로고침</button><a href="#history">이전 내역 확인</a></>}>
    <button>노선 선택</button>
  </AdminSectionCard>);
  const refresh = screen.getByRole("button", { name: "운행 정보 새로고침" });
  const actions = refresh.closest('[data-slot="card-action"]');
  expect(actions).toHaveClass("flex-col", "@[22.5rem]/section:flex-row", "@[22.5rem]/section:col-start-2");
  await user.tab();
  expect(refresh).toHaveFocus();
  await user.tab();
  expect(screen.getByRole("link", { name: "이전 내역 확인" })).toHaveFocus();
  await user.tab();
  expect(screen.getByRole("button", { name: "노선 선택" })).toHaveFocus();
});

it("시간 안내와 단일 동작은 카드 너비 22.5rem부터 제목·설명 두 줄 옆에 나란히 둔다", () => {
  render(<AdminSectionCard title="최근 실행" description="오전 6시 기준" actions={<button>확인</button>}>
    내역
  </AdminSectionCard>);
  const title = screen.getByRole("heading", { name: "최근 실행" });
  expect(title.closest('[data-slot="card-header"]')).toHaveClass(
    "@[22.5rem]/section:has-data-[slot=card-action]:grid-cols-[minmax(0,1fr)_fit-content(45%)]",
  );
  expect(screen.getByRole("button", { name: "확인" }).parentElement).toHaveClass(
    "@[22.5rem]/section:row-span-2", "@[22.5rem]/section:self-center",
  );
});
