// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { useState } from "react";
import { act, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
import { describe, expect, it, vi } from "vitest";
import { AiSearchPanel, AiSearchSettings } from "../src/ai-search.js";
import type { AiSearchModel } from "../src/ai-search.js";

const models: readonly AiSearchModel[] = [
  { id: "default", label: "기본 엔진", available: true },
  { id: "gpt-6-luna", label: "GPT-6 Luna", available: true },
  { id: "claude-haiku-5-5", label: "Claude Haiku 5.5", available: false },
];
const settings = { value: { model: "default" }, models, canEdit: true };
const select = () => screen.getByRole("combobox", { name: "AI 검색 모델" });
const save = () => screen.getByRole("button", { name: "저장" });
const search = () => screen.getByRole("button", { name: "심층 조사" });

function pendingRequest() {
  let finish!: () => void;
  const promise = new Promise<void>(resolve => { finish = resolve; });
  return { request: vi.fn(() => promise), finish };
}

describe("AI 검색 설정", () => {
  it("사용 불가 모델을 임의로 대체하지 않고 권한과 가용성을 다시 확인한다", async () => {
    const user = userEvent.setup();
    const onSave = vi.fn();
    const props = { ...settings, value: { model: "claude-haiku-5-5" }, onSave };
    const { rerender } = render(<AiSearchSettings {...props} />);
    expect(select()).toHaveValue("claude-haiku-5-5");
    expect(screen.getByRole("option", { name: /Claude Haiku/ })).toBeDisabled();
    expect(save()).toBeDisabled();
    await user.selectOptions(select(), "gpt-6-luna");
    rerender(<AiSearchSettings {...props} models={models.map(item => ({ ...item, available: false }))} />);
    expect(select()).toBeDisabled();
    expect(save()).toBeDisabled();
    rerender(<AiSearchSettings {...props} canEdit={false} />);
    expect(select()).toBeDisabled();
    fireEvent.change(select(), { target: { value: "default" } });
    await user.click(save());
    expect(onSave).not.toHaveBeenCalled();
    rerender(<AiSearchSettings {...props} />);
    expect(select()).toHaveValue("claude-haiku-5-5");
    expect(save()).toBeDisabled();
  });

  it("실패 후 명시적으로 재시도하고 모델만 한 번씩 저장한다", async () => {
    const user = userEvent.setup();
    const { request, finish } = pendingRequest();
    request.mockRejectedValueOnce(new Error("internal"));
    render(<AiSearchSettings {...settings} onSave={request} />);
    await user.selectOptions(select(), "gpt-6-luna");
    await user.click(save());
    expect(screen.getByRole("alert")).toHaveTextContent("다시 시도");
    expect(screen.queryByText(/internal/)).not.toBeInTheDocument();
    await user.dblClick(save());
    expect(save()).toHaveAttribute("aria-busy", "true");
    expect(select()).toBeDisabled();
    expect(request.mock.calls).toEqual([[{ model: "gpt-6-luna" }], [{ model: "gpt-6-luna" }]]);
    await act(finish);
    expect(screen.getByRole("status")).toHaveTextContent("저장했습니다");
    expect(save()).toBeDisabled();
  });

  it("저장 콜백에서 상위 설정을 바로 갱신해도 성공 안내를 유지한다", async () => {
    const user = userEvent.setup();
    function SettingsPage() {
      const [model, setModel] = useState("gpt-6-luna");
      return <AiSearchSettings {...settings} value={{ model }} onSave={async value => setModel(value.model)} />;
    }
    render(<SettingsPage />);
    await user.selectOptions(select(), "default");
    await user.click(save());
    expect(select()).toHaveValue("default");
    expect(screen.getByRole("status")).toHaveTextContent("검색 모델을 저장했습니다.");
    expect(save()).toBeDisabled();
    await user.selectOptions(select(), "gpt-6-luna");
    expect(save()).toBeEnabled();
    expect(screen.getByRole("status")).toHaveTextContent("선택하세요");
  });

  it("저장 완료 뒤 도착한 같은 모델의 설정에만 성공 안내를 유지한다", async () => {
    const user = userEvent.setup();
    const onSave = vi.fn().mockResolvedValue(undefined);
    const editor = (model: string) => <AiSearchSettings {...settings} value={{ model }} onSave={onSave} />;
    const { rerender } = render(editor("default"));
    await user.selectOptions(select(), "gpt-6-luna");
    await user.click(save());
    rerender(editor("gpt-6-luna"));
    expect(screen.getByRole("status")).toHaveTextContent("검색 모델을 저장했습니다.");
    rerender(editor("default"));
    rerender(editor("gpt-6-luna"));
    expect(screen.getByRole("status")).toHaveTextContent("선택하세요");
  });

  it("외부 설정 변경 전의 응답으로 새 요청을 완료하지 않는다", async () => {
    const user = userEvent.setup();
    const first = pendingRequest();
    const next = pendingRequest();
    const { rerender } = render(<AiSearchSettings {...settings} onSave={first.request} />);
    await user.selectOptions(select(), "gpt-6-luna");
    await user.click(save());
    rerender(<AiSearchSettings {...settings} value={{ model: "claude-haiku-5-5" }} onSave={next.request} />);
    await user.selectOptions(select(), "default");
    await user.click(save());
    expect(next.request).toHaveBeenCalledOnce();
    await act(first.finish);
    expect(screen.getByRole("status")).toHaveTextContent("저장하고 있습니다");
    await act(next.finish);
    expect(screen.getByRole("status")).toHaveTextContent("검색 모델을 저장했습니다.");
  });

  it.each(["편집", "저장 중", "저장 완료"])("외부 설정이 바뀌었다 돌아와도 %s 상태가 되살아나지 않는다", async state => {
    const user = userEvent.setup();
    const { request, finish } = pendingRequest();
    const editor = (model: string) => <AiSearchSettings {...settings} value={{ model }} onSave={request} />;
    const { rerender } = render(editor("default"));
    await user.selectOptions(select(), "gpt-6-luna");
    if (state !== "편집") await user.click(save());
    if (state === "저장 완료") await act(finish);
    rerender(editor("claude-haiku-5-5"));
    expect(select()).toHaveValue("claude-haiku-5-5");
    rerender(editor("default"));
    if (state === "저장 중") await act(finish);
    expect(select()).toHaveValue("default");
    expect(screen.getByRole("status")).toHaveTextContent("선택하세요");
    expect(save()).toBeDisabled();
  });
});

describe("AI 검색 결과", () => {
  it("출처가 없어도 본문을 그대로 표시하고 HTML은 실행하지 않는다", () => {
    const content = "<img src=x>\n출처 없는 결과";
    const { container, rerender } = render(<AiSearchPanel content={content} onSearch={vi.fn()} />);
    expect(container.querySelector('[data-slot="ai-search-result"]')?.textContent).toBe(content);
    expect(container.querySelector("img")).toBeNull();
    rerender(<AiSearchPanel content={content} sources={["javascript:alert(1)"]} onSearch={vi.fn()} />);
    expect(screen.getByText(/출처 없는 결과/)).toBeVisible();
    expect(screen.queryByText("참고 출처")).not.toBeInTheDocument();
  });

  it("각 출처를 독립적으로 검사하고 안전한 HTTPS 링크만 중복 없이 새 탭에서 연다", () => {
    const sources = [
      "https://example.org", "https://example.org/", "https://[bad", "//example.com",
      "http://example.com", ["https://", "user:key", "@example.com"].join(""), "javascript:alert(1)", "data:text/html,x",
      "https://localhost.", "https://app.localhost", "https://intranet",
      ...["local", "internal", "lan"].map(suffix => "https://host." + suffix), "https://router.home.arpa", "https://127.1", "https://0x7f000001",
      ...[[192,168], [172,16], [10,0]].map(prefix => "https://" + [...prefix,0,1].join(".")), "https://169.254.169.254",
      "https://[::1]", "https://[" + "fc00" + "::1]", "https://[::ffff:127.0.0.1]", "https://bad.example/\u0000",
      "https://example.org\\@host.example", "https://example.org/\u202e", "https://docs.example.org/view?id=2",
    ];
    render(<AiSearchPanel content="원문" sources={sources} onSearch={vi.fn()} />);
    const links = screen.getAllByRole("link");
    expect(links.map(link => link.getAttribute("href"))).toEqual(["https://example.org/", "https://docs.example.org/view?id=2"]);
    for (const link of links) {
      expect(link).toHaveAttribute("target", "_blank");
      expect(link).toHaveAttribute("rel", "noopener noreferrer");
      expect(link).toHaveAttribute("referrerpolicy", "no-referrer");
      expect(link).toHaveAccessibleName(/새 탭/);
    }
  });

  it("직접 요청할 때만 실행하고 실패와 재시도 중에도 기존 결과를 유지한다", async () => {
    const user = userEvent.setup();
    const { request, finish } = pendingRequest();
    request.mockRejectedValueOnce(new Error("internal"));
    const props = { title: "장소 조사", onSearch: request, content: "기존 결과" };
    const { rerender } = render(<AiSearchPanel {...props} disabled />);
    expect(screen.getByRole("region", { name: "장소 조사" })).toBeVisible();
    await user.click(search());
    rerender(<AiSearchPanel {...props} />);
    expect(request).not.toHaveBeenCalled();
    await user.click(search());
    expect(screen.getByRole("alert")).toHaveTextContent("다시 시도");
    expect(screen.queryByText(/internal/)).not.toBeInTheDocument();
    await user.dblClick(search());
    expect(request).toHaveBeenCalledTimes(2);
    expect(search()).toHaveAttribute("aria-busy", "true");
    expect(screen.getByText("기존 결과")).toBeVisible();
    await act(finish);
    expect(screen.getByRole("status")).toHaveTextContent("요청했습니다");
    rerender(<AiSearchPanel {...props} content="새 결과" />);
    expect(screen.getByText("새 결과")).toBeVisible();
    expect(screen.queryByText(/요청했습니다/)).not.toBeInTheDocument();
  });

  it("작업이 대기 중이면 재요청을 막고 완료되면 접수 안내를 지운다", async () => {
    const user = userEvent.setup();
    const onSearch = vi.fn().mockResolvedValue(undefined);
    const { rerender } = render(<AiSearchPanel onSearch={onSearch} />);
    await user.click(search());
    expect(screen.getByRole("status")).toHaveTextContent("요청했습니다");
    rerender(<AiSearchPanel onSearch={onSearch} status="pending" content="기존 결과" />);
    expect(search()).toBeDisabled();
    expect(screen.getByRole("status")).toHaveTextContent("기다려");
    expect(screen.getByText("기존 결과")).toBeVisible();
    await user.click(search());
    expect(onSearch).toHaveBeenCalledOnce();
    rerender(<AiSearchPanel onSearch={onSearch} status="done" content="새 결과" />);
    expect(search()).toBeEnabled();
    expect(screen.getByText("새 결과")).toBeVisible();
    expect(screen.getByRole("status")).toBeEmptyDOMElement();
    rerender(<AiSearchPanel onSearch={onSearch} status="done" />);
    expect(screen.getByRole("status")).toHaveTextContent("완료");
  });

  it("작업 실패와 오래된 결과를 구분해 알리고 이전 본문과 재시도 버튼을 유지한다", async () => {
    const user = userEvent.setup();
    const props = { onSearch: vi.fn().mockResolvedValue(undefined), content: "기존 결과" };
    const { rerender } = render(<AiSearchPanel {...props} />);
    await user.click(search());
    rerender(<AiSearchPanel {...props} status="error" />);
    expect(screen.getByRole("alert")).toHaveTextContent("실패");
    expect(screen.getByText("기존 결과")).toBeVisible();
    expect(search()).toBeEnabled();
    rerender(<AiSearchPanel {...props} status="stale" />);
    expect(screen.getByRole("status")).toHaveTextContent("최신");
    expect(screen.getByText("기존 결과")).toBeVisible();
    await user.click(search());
    expect(props.onSearch).toHaveBeenCalledTimes(2);
  });

  it("상위 폼을 제출하지 않고 키보드로 저장과 조사를 요청한다", async () => {
    const user = userEvent.setup();
    const submit = vi.fn(event => event.preventDefault());
    const onSave = vi.fn().mockResolvedValue(undefined);
    const onSearch = vi.fn().mockResolvedValue(undefined);
    const { container } = render(
      <form onSubmit={submit}>
        <AiSearchSettings {...settings} onSave={onSave} />
        <AiSearchPanel onSearch={onSearch} sources={["https://example.org/"]} />
      </form>,
    );
    expect(container.querySelectorAll("form")).toHaveLength(1);
    await user.selectOptions(select(), "gpt-6-luna");
    await user.tab();
    expect(save()).toHaveFocus();
    await user.keyboard("{Enter}");
    expect(onSave).toHaveBeenCalledOnce();
    search().focus();
    await user.keyboard(" ");
    expect(onSearch).toHaveBeenCalledOnce();
    expect(submit).not.toHaveBeenCalled();
    const result = await axe.run(container, { rules: { "color-contrast": { enabled: false } } });
    expect(result.violations).toEqual([]);
  });
});
