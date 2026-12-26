import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import type { TasksSummary } from "../api/types";
import { failure, json, mockServer, summary } from "../test/fixtures";
import { TasksOverview } from "./TasksOverview";

const show = () =>
  render(
    <MemoryRouter>
      <TasksOverview />
    </MemoryRouter>,
  );

const answer = (patch: Partial<TasksSummary>) =>
  mockServer({ "/tasks/summary": () => json({ ...summary, ...patch }) });

const stat = (label: string) => screen.getByText(label, { selector: "dt" }).parentElement!;

describe("Tasks overview card", () => {
  it("shows the four numbers and a bar per time", async () => {
    mockServer();
    show();
    const list = await screen.findByRole("list", { name: "When open tasks come up" });
    expect(stat("Open").textContent).toBe("Open12");
    expect(stat("Due in 7 days").textContent).toBe("Due in 7 days4");
    expect(stat("Waiting").textContent).toBe("Waiting2");
    const rows = within(list).getAllByRole("listitem");
    expect(rows.map((row) => row.textContent)).toEqual([
      "Overdue3",
      "Today1",
      "Next 7 days3",
      "Later5",
      "No date0",
    ]);
    expect(screen.getByRole("link", { name: "Tasks" }).getAttribute("href")).toBe("/tasks");
  });

  it("scales bars from the largest value and draws none for zero", async () => {
    mockServer();
    show();
    const rows = within(await screen.findByRole("list")).getAllByRole("listitem");
    const widths = rows.map((row) => row.querySelector<HTMLElement>(".bar")?.style.width);
    expect(widths).toEqual(["60%", "20%", "60%", "100%", undefined]);
    expect(rows[0]?.title).toBe("3 of 12 open tasks (25%)");
  });

  it("marks Overdue as critical only above zero", async () => {
    mockServer();
    show();
    await screen.findByRole("list");
    expect(stat("Overdue").className).toContain("is-critical");
  });

  it("leaves Overdue plain at zero", async () => {
    answer({ overdue: 0 });
    show();
    await screen.findByRole("list");
    expect(stat("Overdue").className).not.toContain("is-critical");
  });

  it("says when nothing is open", async () => {
    answer({
      open: 0,
      overdue: 0,
      due_soon: 0,
      waiting: 0,
      due: { overdue: 0, today: 0, week: 0, later: 0, none: 0 },
    });
    show();
    expect(await screen.findByText("No open tasks")).toBeTruthy();
    expect(screen.queryByRole("list")).toBeNull();
  });

  it("says when there is no tasks folder", async () => {
    answer({ folder: { path: "tasks", exists: false }, open: 0 });
    show();
    expect(await screen.findByText("No tasks folder found in this workspace.")).toBeTruthy();
  });

  it("links to Triage when something waits there", async () => {
    answer({ untriaged: 12 });
    show();
    const link = await screen.findByRole("link", { name: "12 to triage" });
    expect(link.getAttribute("href")).toBe("/tasks?view=triage&focus=triage");
  });

  it("says nothing about triage at zero", async () => {
    mockServer();
    show();
    await screen.findByRole("list");
    expect(screen.queryByText(/to triage/)).toBeNull();
  });

  it("counts dates and files it could not read", async () => {
    answer({ bad_dates: 2, unreadable: 1 });
    show();
    expect(await screen.findByText("2 dates could not be read and counted as No date.")).toBeTruthy();
    expect(screen.getByText("1 file could not be read and skipped.")).toBeTruthy();
  });

  it("keeps the last numbers when a refresh fails, then recovers", async () => {
    let calls = 0;
    mockServer({
      "/tasks/summary": () =>
        ++calls === 2 ? failure(500, "failed", "Broke.") : json({ ...summary, open: 11 + calls }),
    });
    show();
    await screen.findByRole("list");
    fireEvent.focus(window);
    expect(await screen.findByText(/Could not refresh/)).toBeTruthy();
    expect(stat("Open").textContent).toBe("Open12");
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await screen.findByText("14", { selector: "dd" });
    expect(screen.queryByText(/Could not refresh/)).toBeNull();
  });

  it("shows the message when the first load fails", async () => {
    mockServer({ "/tasks/summary": () => failure(500, "failed", "Broke.") });
    show();
    expect(await screen.findByText("Broke.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
  });

  it("shows the streak and the week, and nothing when it is off", async () => {
    const hows = ["good", "grew", "quiet", "good", "ahead", "ahead", "ahead"] as const;
    const week = hows.map((how, i) => ({ day: `2026-12-${21 + i}`, how, closed: 0 }));
    answer({ streak: { on: true, problem: null, streak: 1, closed_this_week: 3, week } });
    const { unmount } = show();
    const list = await screen.findByRole("list", { name: "This week" });
    expect(within(list).getAllByRole("listitem")).toHaveLength(7);
    expect(screen.getByText("1 day").parentElement!.textContent).toBe(
      "Streak 1 day, 3 closed this week",
    );
    unmount();
    answer({ streak: { on: false } });
    show();
    await screen.findByRole("list");
    expect(screen.queryByText(/Streak/)).toBeNull();
  });
});
