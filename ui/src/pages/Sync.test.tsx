import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { SyncState } from "../api/sync";
import { agoText } from "../tasks/SyncLine";
import { FOLLOW_MS } from "../tasks/useSync";
import { json } from "../test/fixtures";
import { garden, gardenServer, openTasks, task } from "../test/tasks";

const quiet: SyncState = { on: true, running: false, last: null, problem: null, questions: [] };
const question = {
  id: "q1", name: "fix-gate.md", title: "Fix gate", field: "due",
  here: "2026-12-28", there: "", both: false,
};
const noteQuestion = { ...question, id: "q2", field: "note", here: "ours\n", there: "theirs\n", both: true };

/** A server whose sync state the test sets. */
function syncServer(first: Partial<SyncState>) {
  const now = { state: { ...quiet, ...first } as SyncState };
  const sent: { path: string; body: unknown }[] = [];
  const answer = (path: string) => (init: RequestInit) => {
    if (init.method === "POST") sent.push({ path, body: JSON.parse(String(init.body)) });
    return json(now.state);
  };
  const server = gardenServer(garden(), {
    handlers: { "/sync": answer("/sync"), "/sync/answers": answer("/sync/answers") },
  });
  return { now, sent, server };
}
const button = (name: string) => screen.getByRole("button", { name });

describe("Syncing", () => {
  it("shows nothing while it is off", async () => {
    const { sent } = syncServer({ on: false });
    await openTasks();
    expect(sent).toEqual([{ path: "/sync", body: { asked: false } }]);
    expect(screen.queryByRole("button", { name: "Sync now" })).toBeNull();
  });

  it("starts on opening and on coming back, and says when it was", async () => {
    const { sent } = syncServer({ last: new Date(Date.now() - 5 * 60_000).toISOString() });
    await openTasks();
    expect(await screen.findByText("Synced 5 minutes ago")).toBeTruthy();
    fireEvent.focus(window);
    await waitFor(() => expect(sent.length).toBe(2));
    fireEvent.click(button("Sync now"));
    await waitFor(() => expect(sent[2]?.body).toEqual({ asked: true }));
  });

  it("follows a sync and shows what came in", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const { now, server } = syncServer({ running: true });
    await openTasks();
    expect(await screen.findByText("Syncing")).toBeTruthy();
    server.state.tasks.push(task("from-elsewhere"));
    now.state = { ...quiet, last: new Date().toISOString() };
    await act(() => vi.advanceTimersByTimeAsync(FOLLOW_MS));
    expect(await screen.findByRole("button", { name: "From elsewhere" })).toBeTruthy();
    expect(screen.getByText("Synced just now")).toBeTruthy();
    vi.useRealTimers();
  });

  it("says what is wrong and names the files", async () => {
    const problem = { code: "blocked", message: "Files are in the way.", files: ["notes/beds.md"] };
    syncServer({ problem });
    await openTasks();
    const alert = (await screen.findByText("Files are in the way.")).closest<HTMLElement>(".alert")!;
    expect(within(alert).getByText("notes/beds.md")).toBeTruthy();
    expect(screen.getByText("Not synced")).toBeTruthy();
  });

  it("asks which one to keep and sends all answers together", async () => {
    const { sent } = syncServer({ questions: [question, noteQuestion] });
    await openTasks();
    fireEvent.click(await screen.findByRole("button", { name: "Choose" }));
    const date = screen.getByRole("group", { name: "Fix gate: Date" });
    expect(within(date).getByText("Mon 28.12.2026")).toBeTruthy();
    expect(within(date).queryByText("Keep both")).toBeNull();
    fireEvent.click(within(date).getByRole("radio", { name: /The other copy.*Empty/ }));
    expect((button("Use these") as HTMLButtonElement).disabled).toBe(true);
    const note = screen.getByRole("group", { name: "Fix gate: Note" });
    fireEvent.click(within(note).getByRole("radio", { name: "Keep both" }));
    fireEvent.click(button("Use these"));
    await waitFor(() => expect(sent.at(-1)?.path).toBe("/sync/answers"));
    expect(sent.at(-1)?.body).toEqual({
      answers: [{ id: "q1", take: "there" }, { id: "q2", take: "both" }],
    });
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("words the time", () => {
    const at = (minutes: number) => agoText("2026-12-25T12:00:00Z", Date.parse("2026-12-25T12:00:00Z") + minutes * 60_000);
    expect([0, 1, 59, 60, 180, 1440, 4400].map(at)).toEqual([
      "just now", "1 minute ago", "59 minutes ago", "1 hour ago", "3 hours ago", "yesterday", "3 days ago",
    ]);
  });
});
