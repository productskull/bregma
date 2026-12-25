import { fireEvent, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { Job, Machine, Status } from "../api/status";
import { failure, json, mockServer } from "../test/fixtures";
import { renderApp } from "../test/render";
import { headline, whenText } from "./words";

const job = (id: string, patch: Partial<Job> = {}): Job => ({
  id, name: `Job ${id}`, state: "fine", last_run: new Date().toISOString(), model: null, ...patch,
});
const shed: Machine = {
  name: "shed",
  written: new Date().toISOString(),
  version: "1.2.0",
  jobs: ["a", "b", "c"].map((id) => job(id)),
  sign_ins: [{ name: "Claude", ok: true, until: "2027-01-22" }],
  newer: [],
  problems: [],
};
const late = {
  key: "job a late", text: "Watering did not run in time", note: "It was due.",
  since: "2026-12-20T07:00:00+01:00", fix: "ssh shed water",
};
const serve = (machine: Partial<Machine> | null, problems: Status["problems"] = []) =>
  mockServer({
    "/status": () =>
      json({ version: "1.2.3", problems, machines: machine ? [{ ...shed, ...machine }] : [] }),
  });

describe("Status page", () => {
  it("is the second tab of Settings, and Settings stays marked in the menu", async () => {
    serve({});
    await renderApp("/settings");
    fireEvent.click(screen.getByRole("link", { name: "Status" }));
    expect(await screen.findByRole("heading", { name: "All fine" })).toBeTruthy();
    const main = screen.getByRole("navigation", { name: "Main" });
    expect(within(main).getByRole("link", { name: "Settings" }).getAttribute("aria-current")).toBe("page");
    expect(within(main).getByRole("link", { name: "Home" }).getAttribute("aria-current")).toBeNull();
    expect(screen.getByText("Signed in until 22.01.2027")).toBeTruthy();
    expect(screen.getByText("1.2.3 here, 1.2.0 there")).toBeTruthy();
  });

  it("shows a problem with its command, and its job first", async () => {
    const writeText = vi.fn(() => Promise.resolve());
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
    serve({ jobs: [job("x"), job("a", { state: "late", last_run: null })], problems: [late] });
    await renderApp("/settings/status");
    expect(await screen.findByRole("heading", { name: "1 thing to look at" })).toBeTruthy();
    const rows = within(screen.getByRole("list", { name: "Jobs" })).getAllByRole("listitem");
    expect(rows[0]?.textContent).toBe("Job a not seenLate");
    fireEvent.click(screen.getByRole("button", { name: "Copy the command" }));
    expect(await screen.findByText("Copied")).toBeTruthy();
    expect(writeText).toHaveBeenCalledWith("ssh shed water");
  });

  it("folds healthy jobs after five, but never just one", async () => {
    serve({ jobs: "abcdefgh".split("").map((id) => job(id)) });
    await renderApp("/settings/status");
    expect(await screen.findByText("3 more, all fine")).toBeTruthy();
    expect(within(screen.getByRole("list", { name: "Jobs" })).getAllByRole("listitem")).toHaveLength(5);
  });

  it("names newer models without calling them a problem", async () => {
    serve({ newer: [{ model: "Fern 2", newer: "Fern 3", used_by: ["Water", "Weeds"] }] });
    await renderApp("/settings/status");
    const list = await screen.findByRole("list", { name: "Newer models" });
    expect(list.textContent).toBe("Fern 2 Water, WeedsFern 3 is out");
    expect(screen.getByRole("heading", { name: "All fine" })).toBeTruthy();
  });

  it("says when nothing is watched, and never fine when it cannot tell", async () => {
    serve(null);
    await renderApp("/settings/status");
    expect(await screen.findByText(/No machine is watched/)).toBeTruthy();
    expect(screen.queryByText("All fine")).toBeNull();
  });

  it("shows the message when the answer fails", async () => {
    mockServer({ "/status": () => failure(500, "failed", "Broke.") });
    await renderApp("/settings/status");
    expect(await screen.findByText("Broke.")).toBeTruthy();
    expect(screen.queryByText("All fine")).toBeNull();
  });
});

describe("Status card", () => {
  it("is not there while all is fine", async () => {
    serve({ newer: [{ model: "Fern 2", newer: "Fern 3", used_by: ["Water"] }] });
    await renderApp("/");
    await screen.findByRole("list", { name: "When open tasks are due" });
    expect(screen.queryByRole("heading", { name: "Status" })).toBeNull();
  });

  it("comes first with at most three lines", async () => {
    serve({ problems: ["1", "2", "3", "4"].map((n) => ({ ...late, key: n, text: `Problem ${n}` })) });
    await renderApp("/");
    const link = await screen.findByRole("link", { name: "Status" });
    expect(link.getAttribute("href")).toBe("/settings/status");
    expect(screen.getByText("Problem 3")).toBeTruthy();
    expect(screen.queryByText("Problem 4")).toBeNull();
    expect(screen.getByText("1 more")).toBeTruthy();
  });
});

describe("words", () => {
  it("says when", () => {
    const now = new Date(2026, 11, 25, 9, 0);
    const text = (...at: [number, number, number, number, number]) =>
      whenText(new Date(...at).toISOString(), now);
    expect(text(2026, 11, 25, 7, 5)).toBe("today 07:05");
    expect(text(2026, 11, 24, 23, 0)).toBe("yesterday 23:00");
    expect(text(2026, 11, 21, 8, 5)).toBe("Mon 21.12. 08:05");
    expect(text(2026, 11, 1, 7, 15)).toBe("01.12.2026");
    expect([headline(0), headline(1), headline(2)]).toEqual([
      "All fine", "1 thing to look at", "2 things to look at",
    ]);
  });
});
