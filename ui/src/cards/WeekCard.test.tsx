import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import type { Outcome, Week } from "../api/week";
import { App } from "../app/App";
import { failure, json, mockServer } from "../test/fixtures";
import { progress } from "./WeekCard";

const one: Outcome = {
  line: 4, raw: "- [ ] The offer is decided", text: "The offer is decided", goal: "A pond", done: false, gone: 0,
  tasks: [
    { name: "offer.md", title: "Get the offer", status: "done" },
    { name: "liner.md", title: "Ask about the liner", status: "open" },
  ],
};
const week: Week = { week: "2026-W52", used: true, file: "notes/x.md", version: "v1", outcomes: [one] };

function home(answer: Partial<Week>, check?: (body: unknown) => Response) {
  mockServer({
    "/week": () => json({ ...week, ...answer }),
    "/week/check": (init) => check!(JSON.parse(String(init.body))),
  });
  render(
    <MemoryRouter>
      <App />
    </MemoryRouter>,
  );
  return screen.findByRole("heading", { name: "Home" });
}

describe("This week", () => {
  it("shows each outcome with how far its tasks are", async () => {
    await home({});
    expect(await screen.findByRole("checkbox", { name: "The offer is decided" })).toBeTruthy();
    expect(screen.getByText("1 of 2 tasks done")).toBeTruthy();
    expect(screen.getByText("goal: A pond")).toBeTruthy();
    const link = screen.getByText("Ask about the liner").closest("a")!;
    expect(link.getAttribute("href")).toBe("/tasks?view=all&task=liner.md");
  });

  it("ticks an outcome on the version that was shown", async () => {
    let sent: unknown;
    await home({}, (body) => {
      sent = body;
      return json({ ...week, version: "v2", outcomes: [{ ...one, done: true }] });
    });
    fireEvent.click(await screen.findByRole("checkbox"));
    await waitFor(() => expect(screen.getByRole<HTMLInputElement>("checkbox").checked).toBe(true));
    expect(sent).toEqual({ version: "v1", line: 4, raw: one.raw, done: true });
  });

  it("says when the file was changed elsewhere", async () => {
    await home({}, () => failure(409, "changed", "The file of the week has changed."));
    fireEvent.click(await screen.findByRole("checkbox"));
    expect(await screen.findByText("The file of the week has changed.")).toBeTruthy();
  });

  it("is quiet without outcomes, and not there for who does not use it", async () => {
    await home({ file: null, outcomes: [] });
    expect(await screen.findByText("No outcomes for this week yet")).toBeTruthy();
  });

  it("states and does not judge", () => {
    const words = (...states: Outcome["tasks"][number]["status"][]) =>
      progress({ tasks: states.map((status, i) => ({ name: `${i}`, title: "", status })) });
    expect([words(), words("open"), words("open", "in-progress"), words("done")]).toEqual([
      "no tasks yet", "not started", "started", "1 of 1 task done",
    ]);
  });
});
