import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Brief, BriefsState } from "../api/briefs";
import { json } from "../test/fixtures";
import { firstViews, garden, gardenServer, openTasks, task, view } from "../test/tasks";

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
const said = { "fix-gate.md": { verdict: "brief" as const, at: brief.at, last_day: null } };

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
    open({ briefs: { "fix-gate.md": { verdict: "clear", at: brief.at, last_day: "2026-12-31" } } },
      { verdict: "clear", deadline: { date: "2026-12-31", quote: "by 31.12." } });
    await openTasks(DETAILS);
    expect(await screen.findByText("Clear enough without a brief")).toBeTruthy();
    expect(screen.queryByText("has a brief")).toBeNull();
    // a last day is worth knowing in any task
    expect(screen.getByText("names a last day, Thu 31.12.2026")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Set due Thu 31.12.2026" })).toBeTruthy();
  });

  it("puts the answer to a question into the note and looks again", async () => {
    const ask = { verdict: "ask" as const, question: "How wide is the gate?" };
    const { calls, posts } = open({ briefs: { "fix-gate.md": { verdict: "ask", at: "", last_day: null } } }, ask, true, "Rusty.\n");
    await openTasks(DETAILS);
    fireEvent.change(await screen.findByLabelText("How wide is the gate?"), { target: { value: "One metre" } });
    fireEvent.click(screen.getByRole("button", { name: "Add to the note" }));
    await waitFor(() => expect(posts).toEqual(["/briefs/fix-gate.md"]));
    expect(calls[0]?.body.note).toBe("Rusty.\n\n25.12.2026: How wide is the gate?\nOne metre\n");
  });
});

describe("Two dates", () => {
  it("offers the last day the text names, and sets it only when asked", async () => {
    const deadline = { date: "2026-12-31", quote: "by 31.12." };
    const { calls } = open({ briefs: said }, { deadline });
    await openTasks(DETAILS);
    fireEvent.click(await screen.findByRole("button", { name: "Set due Thu 31.12.2026" }));
    await waitFor(() => expect(calls[0]?.body.set).toEqual({ due: "2026-12-31" }));
    await waitFor(() => expect(screen.queryByText(/names a last day/)).toBeNull());
  });

  it("shows a plan that has passed without calling it overdue", async () => {
    gardenServer([task("rake", { scheduled: "2026-12-01" }), task("dig", { due: "2026-12-01" })], { twoDates: true });
    await openTasks("/tasks?view=all&task=rake.md");
    expect(screen.getByText("planned for Tue 01.12.2026").className).toBe("");
    expect(screen.getByText("overdue Tue 01.12.2026").className).toBe("is-critical");
    expect(screen.getByLabelText<HTMLInputElement>("Scheduled").value).toBe("2026-12-01");
    expect(screen.getByLabelText<HTMLInputElement>("Due").value).toBe("");
  });

  it("keeps one field where the files have one date", async () => {
    gardenServer();
    await openTasks("/tasks?view=all&task=oil-tools.md");
    expect(screen.getByLabelText<HTMLInputElement>("Date").value).toBe("2026-12-28");
    expect(screen.queryByLabelText("Scheduled")).toBeNull();
  });

  it("moves only the date that keeps a task up", async () => {
    const { calls } = gardenServer(
      [task("rake", { scheduled: "2026-12-26", due: "2027-03-01" })],
      { twoDates: true },
    );
    await openTasks("/tasks?view=all&task=rake.md");
    fireEvent.change(screen.getByRole("combobox", { name: "Priority" }), { target: { value: "backlog" } });
    expect(screen.getByRole("dialog").textContent).toContain("planned for tomorrow");
    fireEvent.click(screen.getByRole("button", { name: "No date" }));
    await waitFor(() => expect(calls[0]?.body.set).toEqual({ priority: "backlog", scheduled: null }));
  });
});
