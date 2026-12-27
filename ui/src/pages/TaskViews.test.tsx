import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { failure, json } from "../test/fixtures";
import { currentAddress, firstViews, gardenServer, openTasks } from "../test/tasks";

const chips = () => screen.getByRole("navigation", { name: "Views" });
const chip = (name: RegExp) => within(chips()).getByRole("button", { name });
const row = (title: string) => screen.getByRole("button", { name: title }).closest("li")!;
const pick = (label: string, value: string) =>
  fireEvent.change(screen.getByRole("combobox", { name: label }), { target: { value } });
const button = (name: string) => screen.getByRole("button", { name });
const type = (label: string, value: string) => {
  const input = screen.getByRole("textbox", { name: label });
  fireEvent.change(input, { target: { value } });
  return input;
};

describe("Tasks page views and filters", () => {
  it("shows the views with counts and the list by priority", async () => {
    gardenServer();
    await openTasks();
    expect(chip(/^All/).textContent).toBe("All 4");
    expect(chip(/^Triage/).textContent).toBe("Triage 1");
    expect(screen.getByRole("button", { name: /^Critical 1/ })).toBeTruthy();
    expect(screen.getByRole("button", { name: /^Prioritized 3/ })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "New seeds mail" })).toBeNull();
    expect(row("Oil tools").textContent).toContain("due Mon 28.12.2026");
  });

  it("chooses a view through the address", async () => {
    gardenServer();
    await openTasks();
    fireEvent.click(chip(/^House/));
    expect(currentAddress()).toBe("/tasks?view=house");
    expect(screen.queryByRole("button", { name: "Prune apples" })).toBeNull();
    expect(button("Remove filter Project: house")).toBeTruthy();
  });

  it("puts a filter in the address and takes it from there", async () => {
    gardenServer();
    await openTasks();
    fireEvent.click(button("Add a filter"));
    fireEvent.click(button("Project"));
    fireEvent.click(screen.getByRole("checkbox", { name: "orchard" }));
    expect(currentAddress()).toBe("/tasks?view=all&project=orchard");
    expect(screen.queryByRole("button", { name: "Fix gate" })).toBeNull();
    fireEvent.click(button("Remove filter Project: orchard"));
    expect(currentAddress()).toBe("/tasks?view=all");
  });

  it("opens an address with unsaved changes as it was", async () => {
    gardenServer();
    await openTasks("/tasks?view=all&project=house&group=none&q=gate");
    expect(screen.getByRole("searchbox").getAttribute("value")).toBe("gate");
    expect(screen.getByRole("button", { name: "Fix gate" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Order seeds" })).toBeNull();
    expect(screen.getByText("Changed:")).toBeTruthy();
  });

  it("saves the changes into the view", async () => {
    const { calls } = gardenServer();
    await openTasks();
    expect(screen.queryByText("Changed:")).toBeNull();
    pick("Group", "project");
    fireEvent.click(button("Save"));
    await waitFor(() => expect(calls.at(-1)?.path).toBe("/views"));
    expect(calls.at(-1)?.body).toMatchObject({ version: "v1" });
    expect((calls.at(-1)?.body.views as { group: string }[])[0]?.group).toBe("project");
    expect(currentAddress()).toBe("/tasks?view=all");
    expect(screen.queryByText("Changed:")).toBeNull();
  });

  it("resets to the saved view", async () => {
    gardenServer();
    await openTasks();
    pick("Sort", "title");
    fireEvent.click(button("Reset"));
    expect(currentAddress()).toBe("/tasks?view=all");
  });

  it("saves the screen as a new view", async () => {
    const { state } = gardenServer();
    await openTasks("/tasks?view=all&project=house");
    fireEvent.click(button("Save as a new view"));
    type("Name", "Indoors");
    fireEvent.click(button("Save view"));
    expect(currentAddress()).toBe("/tasks?view=indoors");
    await waitFor(() => expect(state.views).toHaveLength(5));
    expect(state.views[4]?.filters.project).toEqual(["house"]);
    expect(state.views[0]?.filters.project).toEqual([]);
  });

  it("renames, moves, removes and restores a view", async () => {
    const { state } = gardenServer();
    await openTasks();
    fireEvent.click(button("Options for All"));
    type("Name", "Everything");
    fireEvent.click(button("Rename"));
    await waitFor(() => expect(state.views[0]?.name).toBe("Everything"));
    fireEvent.click(button("Options for Everything"));
    fireEvent.click(button("Move right"));
    await waitFor(() => expect(state.views[1]?.id).toBe("all"));
    fireEvent.click(button("Remove"));
    await waitFor(() => expect(state.views).toHaveLength(3));
    expect(currentAddress()).toBe("/tasks?view=triage");
    fireEvent.click(button("Options for Triage"));
    fireEvent.click(button("Restore the first views"));
    await waitFor(() => expect(state.views.map((v) => v.id).at(-1)).toBe("all"));
  });

  it("reloads the views when they were changed elsewhere", async () => {
    gardenServer(undefined, {
      handlers: {
        "/views": (init) =>
          init.method === "PUT"
            ? failure(409, "changed", "Changed.")
            : json({ version: "v1", views: firstViews, defaults: firstViews }),
      },
    });
    await openTasks();
    fireEvent.click(button("Options for All"));
    fireEvent.click(button("Move right"));
    expect(await screen.findByText(/views were changed elsewhere/)).toBeTruthy();
    expect(chips().textContent?.startsWith("All")).toBe(true);
  });
});
