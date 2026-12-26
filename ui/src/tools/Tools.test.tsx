import { fireEvent, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Tool } from "../api/tools";
import { bootstrap, json, mockServer } from "../test/fixtures";
import { renderApp } from "../test/render";
import { sent } from "../test/wiki";

const boot = {
  ...bootstrap,
  workspace: {
    ...bootstrap.workspace,
    folders: [...bootstrap.workspace.folders.filter((f) => f.key !== "tools"), { key: "tools", path: "tools", exists: true }],
  },
};

const tool = (patch: Partial<Tool> = {}): Tool => ({
  id: "frogs", name: "Frogs", about: "Counts frogs.", home: true, page: false, state: "ready", problem: "",
  run: ["python3", "run.py"], files: [], mark: "abc", folder: "tools/frogs", running: false,
  inputs: [
    { id: "days", label: "Days back", type: "number", needed: true, default: "7", choices: [] },
    { id: "pond", label: "Pond", type: "choice", needed: false, default: "big", choices: ["big", "small"] },
  ],
  last: {
    at: "2030-03-10T09:15:00+01:00", ok: true, why: "",
    card: {
      title: "Four frogs", numbers: [["In the pond", "4"]],
      sections: [{ title: "Loudest", more: 2, rows: [{ text: "<b>Kim</b>", about: ["green"], lines: ["by the reed"] }] }],
    },
  },
  ...patch,
});

const serve = (tools: Tool[], more = {}) =>
  mockServer({
    "/bootstrap": () => json(boot),
    "/tools": () => json({ exists: true, tools }),
    ...more,
  });

describe("Tools", () => {
  it("shows what a tool said as plain text, on Home too", async () => {
    serve([tool(), tool({ id: "newts", name: "Newts", home: false, last: null })]);
    await renderApp("/");
    const card = within(await screen.findByRole("region", { name: "Four frogs" }));
    expect(card.getByText("<b>Kim</b>", { exact: false })).toBeTruthy();
    expect(card.getByText("by the reed")).toBeTruthy();
    expect(card.getByText("and 2 more")).toBeTruthy();
    expect(card.getByRole("link").getAttribute("href")).toBe("/tools#frogs");
    expect(screen.queryByText("Newts")).toBeNull();
  });

  it("runs one with what was typed", async () => {
    const fetch = serve([tool()], {
      "/tools/frogs/run": () => json({ exists: true, tools: [tool({ running: true })] }),
    });
    await renderApp("/tools");
    fireEvent.change(await screen.findByLabelText("Days back"), { target: { value: "14" } });
    fireEvent.click(screen.getByRole("button", { name: "Run: Frogs" }));
    expect(await screen.findByText("Running")).toBeTruthy();
    expect(sent(fetch, "/tools/frogs/run")).toEqual([{ inputs: { days: "14", pond: "big" } }]);
  });

  it("asks before a new one runs, and says yes to what was shown", async () => {
    const waits = tool({ state: "new", files: ["run.py", "tool.json"], last: null });
    const fetch = serve([waits], {
      "/tools/frogs/allow": () => json({ exists: true, tools: [tool({ last: null })] }),
    });
    await renderApp("/tools");
    expect(await screen.findByText("run.py, tool.json")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Run: Frogs" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Allow: Frogs" }));
    expect(await screen.findByRole("button", { name: "Run: Frogs" })).toBeTruthy();
    expect(sent(fetch, "/tools/frogs/allow")).toEqual([{ mark: "abc" }]);
  });

  it("says what went wrong and keeps the last card", async () => {
    serve([tool({ last: { ...tool().last!, ok: false, why: "The pond is dry." } })]);
    await renderApp("/tools");
    expect(await screen.findByText("It did not work: The pond is dry.")).toBeTruthy();
    expect(screen.getByText("by the reed")).toBeTruthy();
  });

  it("says how to make the first one", async () => {
    serve([]);
    await renderApp("/tools");
    expect(await screen.findByText(/build a tool for Bregma/)).toBeTruthy();
  });
});
