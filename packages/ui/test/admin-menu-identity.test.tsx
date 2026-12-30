// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { AdminIdentity, ADMIN_ROLE, adminIdentityRoles, hasAdminRole, parseAdminRoles } from "../src/admin-identity.js";
import { adminHomeItem, buildAdminMenu } from "../src/admin-menu.js";
import { AdminShell } from "../src/admin-shell.js";
import { AppMenu } from "../src/app-menu.js";
import { opsMenuGroups } from "../src/ops-navigation.js";

describe("buildAdminMenu", () => {
  it("보안 메뉴는 제공한 경로만 표준 순서로 표시한다", () => {
    const groups = buildAdminMenu({ security: {
      mcp: { id: "tokens", href: "/tokens" }, audit: { id: "audit", href: "/audit" },
    } });
    expect(groups).toHaveLength(1);
    expect(groups[0]?.label).toBe("보안·감사");
    expect(groups[0]?.items.map(i => i.label)).toEqual(["로그인·관리자 감사", "MCP 토큰"]);
  });

  it("홈 → 도메인 → 파이프라인 → 모니터링 → 확장 → 시스템 순서와 표준 시스템 이름을 쓴다", () => {
    const ops = opsMenuGroups({
      capabilities: ["overview", "calls"],
      routes: { overview: "/ops", calls: "/ops/calls" },
      extensions: [{ id: "ext", href: "/ops/ext", label: "수집 원장" }],
    });
    const groups = buildAdminMenu({
      home: [{ id: "dash", href: "/", label: "대시보드", exact: true }],
      domains: [{ id: "weather", label: "날씨", items: [{ id: "map", href: "/map", label: "날씨지도" }] }],
      ops: [...ops].reverse(),
      system: {
        extra: [{ id: "dev", href: "/dev", label: "개발 도구" }],
        settings: { id: "settings", href: "/settings" },
        files: { id: "files", href: "/files" },
      },
    });
    expect(groups.map(group => group.id)).toEqual(["home", "weather", "ops-pipeline", "ops-monitoring", "ops-extensions", "system"]);
    expect(groups[0]?.label).toBeUndefined();
    expect(groups.at(-1)?.label).toBe("시스템");
    expect(groups.at(-1)?.items.map(item => item.label)).toEqual(["파일 관리", "설정", "개발 도구"]);
  });

  it("앱이 정한 앱 전용 그룹 이름이 메뉴 목록의 접근 가능한 이름이 된다", () => {
    const ops = opsMenuGroups({
      capabilities: ["overview"], routes: { overview: "/ops" },
      extensions: [{ id: "uploads", href: "/uploads", label: "오프라인 업로드" }], extensionsLabel: "지도 데이터",
    });
    render(<AppMenu groups={buildAdminMenu({ ops })} />);
    expect(screen.getByRole("list", { name: "지도 데이터" })).toBeTruthy();
    expect(screen.queryByText(/확장 칸/)).toBeNull();
  });

  it("빈 그룹을 빼고 예약 id·중복 id·외부 ops 그룹을 거부한다", () => {
    expect(buildAdminMenu({})).toEqual([]);
    expect(() => buildAdminMenu({ domains: [{ id: "system", items: [] }] })).toThrow(/예약어/);
    expect(() => buildAdminMenu({ domains: [{ id: "d", items: [] }, { id: "d", items: [] }] })).toThrow(/그룹 id 'd'가 중복/);
    expect(() => buildAdminMenu({ ops: [{ id: "x", items: [] }] })).toThrow(/opsMenuGroups/);
    const extensions = [{ id: "ext", href: "/ext", label: "원장" }];
    expect(() => buildAdminMenu({
      ops: opsMenuGroups({ capabilities: [], routes: {}, extensions, extensionsLabel: " 시스템 " }),
      system: { settings: { id: "settings", href: "/settings" } },
    })).toThrow(/그룹 이름 '시스템'/);
    expect(() => buildAdminMenu({
      domains: [{ id: "data", label: "지도 데이터", items: [{ id: "d", href: "/d", label: "데이터" }] }],
      ops: opsMenuGroups({ capabilities: [], routes: {}, extensions, extensionsLabel: "지도 데이터" }),
    })).toThrow(/겹칩니다/);
    expect(buildAdminMenu({
      ops: opsMenuGroups({ capabilities: [], routes: {}, extensions, extensionsLabel: "모니터링" }),
    }).map(group => group.label)).toEqual(["모니터링"]);
    expect(() => buildAdminMenu({
      home: [{ id: "a", href: "/", label: "홈" }], system: { settings: { id: "a", href: "/s" } },
    })).toThrow(/중복/);
  });
});

describe("표준 항목의 기본값", () => {
  const link = { id: "x", href: "/x" };

  it("첫 메뉴는 이름과 아이콘을 채우고 하위 주소에서는 선택하지 않는다", () => {
    const home = adminHomeItem({ id: "/", href: "/" });
    expect(home).toMatchObject({ label: "홈", exact: true });
    expect(adminHomeItem({ id: "/", href: "/", exact: undefined }).exact).toBe(true);
    expect(adminHomeItem({ id: "/", href: "/", exact: false }).exact).toBe(false);
    expect(render(<>{home.icon}</>).container.querySelector("svg.lucide-house")).toBeTruthy();
  });

  it("이름이 정해진 항목은 모두 서로 다른 기본 아이콘을 갖는다", () => {
    const groups = buildAdminMenu({
      home: [adminHomeItem({ id: "/", href: "/" })],
      ops: opsMenuGroups({
        capabilities: ["overview", "dagster", "failures", "datasets", "resources", "calls", "logs"],
        routes: { overview: "/o", dagster: "/d", failures: "/f", schedules: "/s", datasets: "/t", resources: "/r", calls: "/c", logs: "/l" },
        collections: "/n",
      }),
      system: {
        status: { id: "1", href: "/1" }, files: { id: "2", href: "/2" }, backup: { id: "3", href: "/3" },
        retention: { id: "4", href: "/4" }, settings: { id: "5", href: "/5" }, apiCheck: { id: "6", href: "/6" },
      },
      security: { audit: { id: "7", href: "/7" }, credentials: { id: "8", href: "/8" }, mcp: { id: "9", href: "/9" } },
    });
    const icons = groups.flatMap(group => group.items).map(item => {
      const { container, unmount } = render(<>{item.icon}</>);
      const svg = container.querySelector('svg[aria-hidden="true"]')?.innerHTML;
      unmount();
      return svg;
    });
    expect(icons).toHaveLength(19);
    expect(icons.every(Boolean)).toBe(true);
    expect(new Set(icons).size).toBe(19);
  });

  it("앱이 넘긴 아이콘을 먼저 쓰고 null이면 두지 않는다", () => {
    const items = buildAdminMenu({
      ops: opsMenuGroups({ capabilities: ["overview", "logs"], routes: { overview: "/o", logs: "/l" }, collections: "/n",
        icons: { overview: "앱", logs: null, collections: null } }),
      system: { settings: { ...link, icon: "앱" } }, security: { audit: { ...link, id: "y", icon: null } },
    }).flatMap(group => group.items);
    expect(items.map(item => item.icon)).toEqual(["앱", null, null, "앱", null]);
  });
});

describe("buildAdminMenu 겹치는 그룹 이름 — 운영", () => {
  it("운영에서는 던지지 않고 console.error 한 번, 뒤 그룹 이름에 id를 덧붙여 그린다", () => {
    vi.stubEnv("NODE_ENV", "production");
    const error = vi.spyOn(console, "error").mockImplementation(() => undefined);
    try {
      const extensions = [{ id: "ext", href: "/ext", label: "원장" }];
      const sections = {
        domains: [{ id: "data", label: "지도 데이터", items: [{ id: "d", href: "/d", label: "데이터" }] }],
        ops: opsMenuGroups({ capabilities: [], routes: {}, extensions, extensionsLabel: "지도 데이터" }),
      };
      const groups = buildAdminMenu(sections);
      expect(groups.map(group => group.label)).toEqual(["지도 데이터", "지도 데이터 (ops-extensions)"]);
      buildAdminMenu(sections);
      expect(error).toHaveBeenCalledOnce();
      render(<AppMenu groups={groups} />);
      expect(screen.getByRole("list", { name: "지도 데이터" })).toBeTruthy();
      expect(screen.getByRole("list", { name: "지도 데이터 (ops-extensions)" })).toBeTruthy();
    } finally {
      error.mockRestore();
      vi.unstubAllEnvs();
    }
  });
});

describe("AdminIdentity", () => {
  it("계정과 권한 라벨을 표시하고 키는 노출하지 않는다", () => {
    render(<AdminIdentity name="kim" email="kim@example.invalid" testId="who"
      roles={adminIdentityRoles(["cpo", "admin", "viewer"], { cpo: "개인정보 보호책임자" })} />);
    const root = screen.getByTestId("who");
    expect(root).toHaveAttribute("title", "kim@example.invalid");
    expect(root).toHaveTextContent("kim");
    expect(root).toHaveTextContent("권한: 조회자, 관리자, 개인정보 보호책임자");
    expect(root).not.toHaveTextContent("cpo");
  });

  it("접힌 rail에서는 아이콘과 숨김 문구, title을 제공하고 역할이 없으면 권한 없음이다", () => {
    const { rerender } = render(<AdminIdentity roles={[ADMIN_ROLE]} collapsed testId="who" />);
    expect(screen.getByTestId("who")).toHaveAttribute("title", "관리자 계정 · 권한: 관리자");
    rerender(<AdminIdentity roles={[]} email="a@example.invalid" testId="who" />);
    expect(screen.getByTestId("who")).toHaveTextContent("권한 없음");
    expect(screen.getByTestId("who")).not.toHaveAttribute("title");
  });
});

describe("AdminShell rail tone", () => {
  const menu = <AppMenu groups={[{ id: "h", items: [{ id: "a", href: "/", label: "홈" }] }]} />;

  it("모바일 메뉴가 열린 채 권한이 바뀌면 rail과 drawer에서 계정 표시와 보안 링크가 함께 갱신된다", async () => {
    function Shell({ roles }: { roles: unknown }) {
      const parsed = parseAdminRoles(roles);
      const groups = buildAdminMenu({
        home: [adminHomeItem({ id: "home", href: "/" })],
        security: hasAdminRole(parsed, "admin") ? { credentials: { id: "credentials", href: "/credentials" } } : {},
      });
      return <AdminShell railService="geo" menu={<AppMenu groups={groups} />}
        railFooter={<AdminIdentity roles={adminIdentityRoles(parsed)} rolesStatus={parsed.status} />}>본문</AdminShell>;
    }
    const { container, rerender } = render(<Shell roles={["admin"]} />);
    await userEvent.click(screen.getByRole("button", { name: "메뉴 열기" }));
    const drawer = screen.getByRole("dialog", { name: "메뉴" });
    const rail = container.querySelector('[data-slot="admin-shell-rail"]')!;
    expect(within(drawer).getByRole("link", { name: "비밀번호·키" })).toHaveAttribute("href", "/credentials");
    expect(rail.querySelector('a[href="/credentials"]')).toBeInTheDocument();
    for (const [roles, label] of [[["viewer"], "조회자"], [["admin", false], "권한 확인 불가"], [[], "권한 없음"]] as const) {
      rerender(<Shell roles={roles} />);
      for (const surface of [rail, drawer]) {
        expect(surface).toHaveTextContent(label);
        expect(surface.querySelector('a[href="/credentials"]')).toBeNull();
        expect(surface.querySelector('a[href="/"]')).toBeInTheDocument();
        expect(surface).toHaveAttribute("data-kt-service", "geo");
      }
    }
    rerender(<Shell roles={["admin"]} />);
    expect(within(drawer).getByRole("link", { name: "비밀번호·키" })).toBeVisible();
    expect(rail.querySelector('a[href="/credentials"]')).toBeInTheDocument();
  });

  it("기본은 1.4.0과 같은 surface이고 brand는 선택해야 켜진다", () => {
    const { container, rerender } = render(<AdminShell menu={menu}>본문</AdminShell>);
    const rail = () => container.querySelector('[data-slot="admin-shell-rail"]');
    expect(rail()).toHaveAttribute("data-tone", "surface");
    expect(rail()).not.toHaveAttribute("data-kt-surface");
    expect(rail()?.className).not.toContain("--_kt-rail-bg");
    rerender(<AdminShell menu={menu} railTone="brand">본문</AdminShell>);
    expect(rail()).toHaveAttribute("data-tone", "brand");
    expect(rail()).toHaveAttribute("data-kt-surface", "rail");
    expect(rail()?.className).toContain("[--kt-surface-card:var(--_kt-rail-bg)]");
    expect(rail()?.className).toContain("[--kt-surface-page:var(--_kt-rail-bg)]");
  });

  it("명시한 surface는 서비스 색을 끈다", () => {
    const { container } = render(<AdminShell menu={menu} railService="geo" railTone="surface">본문</AdminShell>);
    expect(container.querySelector('[data-slot="admin-shell-rail"]')).not.toHaveAttribute("data-kt-service");
  });

  it.each(["map", "pinvi-admin", "geo", "weather", "transport", "forest", "concierge", "manager"] as const)(
    "%s rail과 포털 drawer가 같은 서비스 색조를 쓴다", async service => {
      const { container } = render(<AdminShell menu={menu} railService={service}>본문</AdminShell>);
      expect(container.querySelector('[data-kt-surface="rail"]')).toHaveAttribute("data-kt-service", service);
      await userEvent.click(screen.getByRole("button", { name: "메뉴 열기" }));
      const drawer = document.querySelector('[data-slot="admin-shell-drawer"]');
      expect(drawer).toHaveAttribute("data-kt-service", service);
      expect(drawer).toHaveAttribute("data-tone", "brand");
      expect(drawer).toHaveAttribute("data-kt-surface", "rail");
    },
  );
});
