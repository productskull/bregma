import { act, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { Tool } from "../api/tools";
import { bootstrap, json, mockServer } from "../test/fixtures";
import { renderApp } from "../test/render";
import { sent } from "../test/wiki";

const card = {
  title: "Frogs",
  bars: [{ title: "By pond", items: [{ name: "Big", value: 12 }, { name: "Reed", value: 3, critical: true }] }],
};
const tool = (patch: Partial<Tool> = {}): Tool => ({
  id: "frogs", name: "Frogs", about: "Counts frogs.", home: true, page: true, state: "ready", problem: "",
  run: ["python3", "run.py"], files: [], mark: "abc", folder: "tools/frogs", running: false, inputs: [],
  last: { at: "2030-03-10T09:15:00+01:00", ok: true, why: "", card },
  ...patch,
});
const folders = [...bootstrap.workspace.folders.filter((f) => f.key !== "tools"), { key: "tools", path: "tools", exists: true }];
const serve = (one: Tool, more = {}) =>
  mockServer({
    "/bootstrap": () => json({ ...bootstrap, workspace: { ...bootstrap.workspace, folders } }),
    "/tools": () => json({ exists: true, tools: [one] }),
    ...more,
  });

const open = async () => {
  await renderApp("/tools/frogs");
  const frame = (await screen.findByTitle("Frogs")) as HTMLIFrameElement;
  const post = vi.spyOn(frame.contentWindow!, "postMessage").mockImplementation(() => {});
  const say = (data: object, source: unknown = frame.contentWindow) =>
    act(async () => {
      dispatchEvent(new MessageEvent("message", { data: { bregma: 1, ...data }, source: source as Window }));
    });
  const answers = () => post.mock.calls.map(([message]) => message as Record<string, unknown>).filter((m) => m.id);
  return { frame, say, answers };
};

describe("The page of a tool", () => {
  it("is in a frame without an origin and grows with what it holds", async () => {
    serve(tool());
    const { frame, say } = await open();
    expect(frame.getAttribute("sandbox")).toBe("allow-scripts allow-forms");
    expect(frame.getAttribute("src")).toBe("/tool-page/frogs");
    await say({ height: 612.3 });
    expect(frame.style.height).toBe("613px");
    await say({ height: 9e9 });
    expect(frame.style.height).toBe("20000px");
  });

  it("answers what the frame asks, for this tool", async () => {
    const fetch = serve(tool(), {
      "/tools/frogs/run": () => json({ exists: true, tools: [tool()] }),
      "/tools/frogs/data": () => json({ data: [1, 2] }),
    });
    const { say, answers } = await open();
    await say({ id: 1, ask: "run", inputs: { days: 14, pond: null } });
    await say({ id: 2, ask: "data" });
    await say({ id: 3, ask: "last" });
    await say({ id: 4, ask: "tasks" });
    await waitFor(() => expect(answers()).toHaveLength(4), { timeout: 5_000 });
    expect(sent(fetch, "/tools/frogs/run")).toEqual([{ inputs: { days: "14", pond: "" } }]);
    const by = Object.fromEntries(answers().map((a) => [a.id as number, a]));
    expect(by[1]).toMatchObject({ ok: true, answer: card });
    expect(by[2]).toMatchObject({ ok: true, answer: [1, 2] });
    expect(by[3]).toMatchObject({ ok: true, answer: card });
    expect(by[4]).toMatchObject({ ok: false });
  });

  it("does not listen to anyone else", async () => {
    const fetch = serve(tool());
    const { say, answers } = await open();
    await say({ id: 1, ask: "run" }, window);
    expect(answers()).toEqual([]);
    expect(sent(fetch, "/tools/frogs/run")).toEqual([]);
  });

  it("is not shown before the yes", async () => {
    serve(tool({ state: "changed" }));
    await renderApp("/tools/frogs");
    expect(await screen.findByRole("link", { name: "It waits for your yes" })).toBeTruthy();
    expect(screen.queryByTitle("Frogs")).toBeNull();
  });

  it("is where the card on Home leads, and the chart is drawn there", async () => {
    serve(tool());
    await renderApp("/");
    const home = within(await screen.findByRole("region", { name: "Frogs" }));
    expect(home.getByRole("link", { name: "Frogs" }).getAttribute("href")).toBe("/tools/frogs");
    expect(screen.getByRole("list", { name: "By pond" }).children).toHaveLength(2);
  });

  it("stands in the menu under Tools, one without a page does not", async () => {
    serve(tool());
    await renderApp("/tools/frogs");
    const menu = within(await screen.findByRole("group", { name: "Tools with a page" }));
    const link = menu.getByRole("link", { name: "Frogs" });
    expect(link.getAttribute("href")).toBe("/tools/frogs");
    expect(link.getAttribute("aria-current")).toBe("page");
  });

  it("leaves the menu as it is when no tool has a page", async () => {
    serve(tool({ page: false }));
    await renderApp("/tools");
    await screen.findByRole("article", { name: "Frogs" });
    expect(screen.queryByRole("group", { name: "Tools with a page" })).toBeNull();
  });
});
