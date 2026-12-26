import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Brief, BriefsState } from "../api/briefs";
import { json } from "../test/fixtures";
import { firstViews, garden, gardenServer, openTasks, view } from "../test/tasks";

const brief: Brief = {
  verdict: "brief", why: "", stands: "Kim, who builds the gate, sent an offer.", start: "Call Kim.",
  decide: "", use: [{ what: "Message to Kim", text: "Hello Kim" }], careful: ["The price is old."],
  question: "", sources: ["fix-gate.md"], cut: [], left_out: [], deadline: null,
  at: "2026-12-25T07:00:00+01:00",
};
const quiet: BriefsState = { running: null, problem: null, failed: {}, result: null, briefs: {} };

function open(state: Partial<BriefsState>, one: Partial<Brief> | null = brief, fresh = true, note = "") {
  const posts: string[] = [];
  let now: BriefsState = { ...quiet, ...state };
  const answer = (path: string) => (init: RequestInit) => {
    if (init.method === "POST") {
      posts.push(path);
      now = { ...now, running: { done: 1, total: 4, since: "", names: ["fix-gate.md"] } };
    }
    return json(path === "/briefs/fix-gate.md" && init.method !== "POST"
      ? { name: "fix-gate.md", brief: one && { ...brief, ...one }, fresh }
      : now);
  };
  const paths = ["/briefs", "/briefs/today", "/briefs/fix-gate.md"];
  const server = gardenServer(garden(), {
    note,
    views: [...firstViews, view("today", {}, { focus: "today" })],
    handlers: Object.fromEntries(paths.map((path) => [path, answer(path)])),
  });
  return { ...server, posts };
}
const DETAILS = "/tasks?view=all&task=fix-gate.md";
const said = { "fix-gate.md": { verdict: "brief" as const, at: brief.at } };

describe("Briefs", () => {
  it("prepares the tasks of the Today view, and only offers it there", async () => {
    const { posts } = open({});
    await openTasks("/tasks?view=all");
    expect(screen.queryByRole("button", { name: "Prepare today" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /^Today/ }));
    fireEvent.click(await screen.findByRole("button", { name: "Prepare today" }));
    expect(await screen.findByText("Looking at the tasks, 1 of 4")).toBeTruthy();
    expect(posts).toEqual(["/briefs/today"]);
  });

  it("says what came of it", async () => {
    open({ result: { at: "", wanted: false, brief: 1, clear: 6, ask: 0, failed: 0 } });
    await openTasks("/tasks?view=today");
    expect(await screen.findByText("1 brief, 6 tasks are clear without one")).toBeTruthy();
  });

  it("marks the row and shows the brief above the note, with the rest folded", async () => {
    open({ briefs: said });
    await openTasks(DETAILS);
    expect(await screen.findByText("has a brief")).toBeTruthy();
    const section = await screen.findByRole("region", { name: "Brief" });
    expect(await within(section).findByText("Call Kim.")).toBeTruthy();
    expect(section.querySelector("details")!.open).toBe(false);
    expect(within(section).queryByText("You decide")).toBeNull();
  });

  it("says when the task has changed since", async () => {
    const { posts } = open({ briefs: said }, brief, false);
    await openTasks(DETAILS);
    expect(await screen.findByText("Made before the last change")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Make again" }));
    await waitFor(() => expect(posts).toEqual(["/briefs/fix-gate.md"]));
  });

  it("stays quiet for a task that is clear", async () => {
    open({ briefs: { "fix-gate.md": { verdict: "clear", at: brief.at } } }, { verdict: "clear" });
    await openTasks(DETAILS);
    expect(await screen.findByText("Clear enough without a brief")).toBeTruthy();
    expect(screen.queryByText("has a brief")).toBeNull();
  });

  it("puts the answer to a question into the note and looks again", async () => {
    const ask = { verdict: "ask" as const, question: "How wide is the gate?" };
    const { calls, posts } = open({ briefs: { "fix-gate.md": { verdict: "ask", at: "" } } }, ask, true, "Rusty.\n");
    await openTasks(DETAILS);
    fireEvent.change(await screen.findByLabelText("How wide is the gate?"), { target: { value: "One metre" } });
    fireEvent.click(screen.getByRole("button", { name: "Add to the note" }));
    await waitFor(() => expect(posts).toEqual(["/briefs/fix-gate.md"]));
    expect(calls[0]?.body.note).toBe("Rusty.\n\n25.12.2026: How wide is the gate?\nOne metre\n");
  });
});
