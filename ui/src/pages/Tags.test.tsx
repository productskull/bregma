import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { json } from "../test/fixtures";
import { firstViews, gardenServer, openTasks, task, view } from "../test/tasks";

const button = (name: string | RegExp) => screen.getByRole("button", { name });
const groom = view("grooming", { group: "tag" }, { tag: ["groom/now", "groom/drop"] });
const tagged = () => [
  task("fix-gate", { tags: ["groom/now", "own"] }),
  task("oil-tools", { tags: ["groom/drop"] }),
  task("rake", { status: "done", tags: ["old"] }),
  task("prune"),
];

describe("tags on the page", () => {
  it("shows the groups of a view and saves typed tags", async () => {
    const { calls } = gardenServer(tagged(), { views: [groom, ...firstViews] });
    await openTasks("/tasks?view=grooming");
    expect(button(/^groom\/now 1/)).toBeTruthy();
    expect(button(/^groom\/drop 1/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /^own 1/ })).toBeNull();
    expect(screen.getByText("#groom/now #own")).toBeTruthy();
    fireEvent.click(button("More for Fix gate"));
    const input = screen.getByRole("combobox", { name: "Tags" });
    fireEvent.change(input, { target: { value: "#Quick wins, own" } });
    fireEvent.blur(input);
    await waitFor(() => expect(calls.at(-1)?.body.set).toEqual({ tags: ["quick-wins", "own"] }));
  });

  it("offers only tags of open tasks as a filter", async () => {
    gardenServer(tagged());
    await openTasks();
    fireEvent.click(button("Add a filter"));
    fireEvent.click(button("Tag"));
    const names = within(screen.getByRole("group", { name: "Tag" }))
      .getAllByRole("checkbox")
      .map((box) => box.closest("label")!.textContent);
    expect(names).toEqual(["groom/drop", "groom/now", "own", "No tag"]);
  });

  it("shows a view made by an agent, and drops it when it is cleared", async () => {
    let made = false;
    gardenServer(tagged(), {
      handlers: {
        "/views": () =>
          json({
            version: made ? "v2" : "v1",
            views: made ? [...firstViews, groom] : firstViews,
            defaults: firstViews,
          }),
      },
    });
    await openTasks();
    const chip = () => screen.queryByRole("button", { name: /^Grooming/ });
    expect(chip()).toBeNull();
    made = true;
    fireEvent(window, new Event("focus"));
    await waitFor(() => expect(chip()).toBeTruthy());
    made = false;
    fireEvent(window, new Event("focus"));
    await waitFor(() => expect(chip()).toBeNull());
  });
});
