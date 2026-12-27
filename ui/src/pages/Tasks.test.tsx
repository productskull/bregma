import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { failure, json } from "../test/fixtures";
import { currentAddress, gardenServer, openTasks, task, TODAY } from "../test/tasks";

const row = (title: string) => screen.getByRole("button", { name: title }).closest("li")!;
const inRow = (title: string, name: string) => within(row(title)).getByRole("button", { name });
const press = (key: string) => fireEvent.keyDown(document.activeElement ?? document.body, { key });
const pick = (label: string, value: string) =>
  fireEvent.change(screen.getByRole("combobox", { name: label }), { target: { value } });
const button = (name: string) => screen.getByRole("button", { name });
const type = (label: string, value: string) => {
  const input = screen.getByRole("textbox", { name: label });
  fireEvent.change(input, { target: { value } });
  return input;
};

describe("Tasks page", () => {
  it("adds a task with what the view filters by", async () => {
    const { calls } = gardenServer();
    await openTasks("/tasks?view=house");
    const input = type("Add a task", "Paint the shed");
    fireEvent.submit(input.closest("form")!);
    expect(await screen.findByText('Added "Paint the shed"')).toBeTruthy();
    expect(calls[0]).toMatchObject({
      method: "POST",
      body: { title: "Paint the shed", project: "house", priority: "backlog" },
    });
    fireEvent.click(button("Undo"));
    await waitFor(() => expect(screen.queryByRole("button", { name: "Paint the shed" })).toBeNull());
  });

  it("marks done at once, offers Undo and undoes", async () => {
    const { calls } = gardenServer();
    await openTasks();
    fireEvent.click(inRow("Fix gate", "Done"));
    expect(screen.queryByRole("button", { name: "Fix gate" })).toBeNull();
    expect(await screen.findByText("Marked done")).toBeTruthy();
    expect(calls[0]).toMatchObject({
      method: "PATCH",
      path: "/tasks/fix-gate.md",
      body: { version: "fix-gate-1", set: { status: "done" } },
    });
    fireEvent.click(button("Undo"));
    expect(await screen.findByText("Undone")).toBeTruthy();
    expect(calls[1]?.path).toBe("/undo/u-1");
  });

  it("removes the Undo line after ten seconds", async () => {
    gardenServer();
    await openTasks();
    vi.useFakeTimers({ shouldAdvanceTime: true });
    fireEvent.click(inRow("Fix gate", "Done"));
    await screen.findByText("Marked done");
    await act(async () => {}); // the timer starts in an effect
    act(() => void vi.advanceTimersByTime(10_000));
    expect(screen.queryByText("Marked done")).toBeNull();
  });

  it("rolls back when a change fails", async () => {
    gardenServer(undefined, {
      handlers: { "/tasks/fix-gate.md": () => failure(500, "failed", "Broke.") },
    });
    await openTasks();
    fireEvent.click(inRow("Fix gate", "Done"));
    expect(await screen.findByText("Not saved. Broke.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Fix gate" })).toBeTruthy();
  });

  it("shows the file as it is now on a 409 and keeps what was typed", async () => {
    const now = task("fix-gate", { title: "Fix the back gate", version: "other" });
    gardenServer(undefined, {
      handlers: {
        "/tasks/fix-gate.md": (init) =>
          init.method === "PATCH"
            ? json({ error: { code: "changed", message: "Changed." }, task: now }, 409)
            : json({ ...task("fix-gate"), note: "", other: [] }),
      },
    });
    await openTasks("/tasks?view=all&task=fix-gate.md");
    const project = screen.getByRole<HTMLInputElement>("combobox", { name: "Project" });
    fireEvent.change(project, { target: { value: "pond" } });
    fireEvent.blur(project);
    expect(await screen.findByText(/changed elsewhere/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Fix the back gate" })).toBeTruthy();
    expect(project.value).toBe("pond");
    expect(await screen.findByText("Now: empty")).toBeTruthy();
  });

  it("sends a second change on the version the first one made", async () => {
    const { calls } = gardenServer();
    await openTasks("/tasks?view=all&task=fix-gate.md");
    pick("Priority", "critical");
    pick("Status", "in-progress");
    await waitFor(() => expect(calls).toHaveLength(2));
    expect(calls[1]?.body.version).toBe("fix-gate-1+");
  });

  it("asks for a later date or none when a lifted task goes to Backlog", async () => {
    const { calls } = gardenServer();
    await openTasks("/tasks?view=all&task=oil-tools.md");
    pick("Priority", "critical");
    pick("Priority", "backlog");
    const dialog = screen.getByRole("dialog", { name: "The date keeps it up" });
    expect(dialog.textContent).toContain("Mon 28.12.2026");
    fireEvent.click(within(dialog).getByRole("button", { name: "No date" }));
    await waitFor(() => expect(calls).toHaveLength(2));
    expect(calls[1]?.body.set).toEqual({ priority: "backlog", due: null });
  });

  it("changes nothing when that question is cancelled", async () => {
    const { calls } = gardenServer([task("a", { due: TODAY })]);
    await openTasks("/tasks?view=all&task=a.md");
    pick("Priority", "backlog");
    fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(calls).toHaveLength(0);
  });

  it("asks whom and when for Waiting", async () => {
    const { calls } = gardenServer();
    await openTasks("/tasks?view=all&task=fix-gate.md");
    pick("Status", "waiting");
    const dialog = screen.getByRole("dialog", { name: "Waiting" });
    fireEvent.change(within(dialog).getByLabelText("On whom"), { target: { value: "the smith" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Save" }));
    await waitFor(() => expect(calls).toHaveLength(1));
    expect(calls[0]?.body.set).toEqual({ status: "waiting", waiting_on: "the smith" });
  });

  it("triages with one press", async () => {
    const { calls } = gardenServer();
    await openTasks("/tasks?view=triage");
    fireEvent.click(inRow("New seeds mail", "Prioritize"));
    await waitFor(() => expect(calls[0]?.body.set).toEqual({ priority: "prioritized" }));
    expect(screen.queryByRole("group", { name: "Layout" })).toBeNull();
    expect(await screen.findByText("No tasks here.")).toBeTruthy();
  });

  it("moves a task with More", async () => {
    const { calls } = gardenServer();
    await openTasks();
    fireEvent.click(button("More for Order seeds"));
    fireEvent.click(button("Move up"));
    await waitFor(() => expect(calls[0]?.path).toBe("/tasks/order"));
    expect(calls[0]?.body).toEqual({ name: "order-seeds.md", above: ["oil-tools.md"], before: "fix-gate.md" });
    expect(await screen.findByText("Moved")).toBeTruthy();
  });

  it("drags with the keyboard", async () => {
    const { calls } = gardenServer([task("one"), task("two"), task("three", { place: 9 })]);
    await openTasks();
    // jsdom lays nothing out, so each row gets a box by its position.
    const rows = () => [...document.querySelectorAll("li.item")];
    vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element) {
      const at = rows().indexOf(this.closest("li.item")!);
      const top = at < 0 ? 0 : at * 40;
      return new DOMRect(0, top, 300, at < 0 ? 0 : 40);
    });
    const grip = button("Move Three");
    grip.focus();
    const key = async (code: string) => {
      fireEvent.keyDown(document.activeElement!, { code, key: code });
      await act(() => new Promise((done) => setTimeout(done, 20)));
    };
    await key("Space");
    await key("ArrowDown");
    await key("Space");
    await waitFor(() => expect(calls[0]?.path).toBe("/tasks/order"));
    expect(calls[0]?.body).toEqual({ name: "three.md", above: ["one.md"], before: "two.md" });
  });

  it("opens details, shows the note and closes with Esc back to the row", async () => {
    gardenServer(undefined, { note: "Some **bold** words" });
    await openTasks();
    fireEvent.click(button("Fix gate"));
    expect(currentAddress()).toBe("/tasks?view=all&task=fix-gate.md");
    expect(await screen.findByText("bold")).toBeTruthy();
    expect(screen.getByRole("complementary", { name: "Task details" })).toBeTruthy();
    press("Escape");
    expect(currentAddress()).toBe("/tasks?view=all");
    await waitFor(() => expect(document.activeElement).toBe(button("Fix gate")));
  });

  it("saves the note as plain text", async () => {
    const { calls } = gardenServer(undefined, { note: "Old words" });
    await openTasks("/tasks?view=all&task=fix-gate.md");
    fireEvent.click(await screen.findByRole("button", { name: "Edit note" }));
    type("Note text", "New words");
    fireEvent.click(button("Save note"));
    await waitFor(() => expect(calls[0]?.body).toEqual({ version: "fix-gate-1", note: "New words" }));
  });

  it("finds, moves between, opens and finishes with the keyboard", async () => {
    const { calls } = gardenServer();
    await openTasks();
    press("/");
    expect(document.activeElement).toBe(screen.getByRole("searchbox"));
    press("n");
    expect(document.activeElement).toBe(screen.getByRole("searchbox"));
    (document.activeElement as HTMLElement).blur();
    press("n");
    expect(document.activeElement).toBe(screen.getByRole("textbox", { name: "Add a task" }));
    (document.activeElement as HTMLElement).blur();
    press("ArrowDown");
    expect(document.activeElement?.textContent).toBe("Prune apples");
    press("ArrowDown");
    press("d");
    await waitFor(() => expect(calls[0]?.body.set).toEqual({ status: "done" }));
    expect(calls[0]?.path).not.toBe("/tasks/prune-apples.md");
  });

  it("shows the board with its columns and twenty cards to a cell", async () => {
    const many = Array.from({ length: 25 }, (_, i) => task(`bed-${String(i).padStart(2, "0")}`));
    gardenServer(many);
    await openTasks("/tasks?view=all&layout=board");
    const cell = screen.getByRole("group", { name: "All, To do" });
    expect(within(cell).getAllByRole("listitem")).toHaveLength(20);
    fireEvent.click(within(cell).getByRole("button", { name: "Show 5 more" }));
    expect(within(cell).getAllByRole("listitem")).toHaveLength(25);
    expect(screen.getByRole("group", { name: "All, Done" })).toBeTruthy();
  });

  it("lets a copy of the card follow the pointer while it is dragged", async () => {
    gardenServer();
    await openTasks("/tasks?view=all&layout=board");
    const card = screen.getByRole("button", { name: "Fix gate" }).closest("li")!;
    fireEvent.mouseDown(card, { button: 0, clientX: 10, clientY: 10 });
    fireEvent.mouseMove(document, { clientX: 40, clientY: 10 });
    await waitFor(() => expect(document.querySelector(".is-dragged")?.textContent).toContain("Fix gate"));
    expect(card.className).toContain("is-lifted");
    fireEvent.keyDown(document, { code: "Escape", key: "Escape" });
    await waitFor(() => expect(document.querySelector(".is-dragged")).toBeNull());
    expect(card.className).not.toContain("is-lifted");
    // The library swallows a click right after a drag.
    await new Promise((next) => setTimeout(next, 60));
  });

  it("finishes a task from its card", async () => {
    const { calls } = gardenServer();
    await openTasks("/tasks?view=all&layout=board");
    fireEvent.click(inRow("Fix gate", "Done"));
    await waitFor(() => expect(calls[0]?.body.set).toEqual({ status: "done" }));
  });

  it("folds a group", async () => {
    gardenServer();
    await openTasks();
    fireEvent.click(screen.getByRole("button", { name: /^Critical/ }));
    expect(screen.queryByRole("button", { name: "Prune apples" })).toBeNull();
  });

  it("says when there is no tasks folder", async () => {
    gardenServer([], {
      handlers: {
        "/tasks": () =>
          json({
            today: TODAY,
            folder: { path: "beds", exists: false },
            tasks: [],
            finished: [],
            bad_dates: 0,
            unreadable: 0,
          }),
      },
    });
    void openTasks().catch(() => undefined);
    expect(await screen.findByText("No tasks folder found in this workspace.")).toBeTruthy();
  });
});
