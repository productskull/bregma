import { describe, expect, it } from "vitest";
import { firstViews, view } from "../test/tasks";
import { fromParams, moveView, restoreViews, sameScreen, toParams, viewId } from "./views";

const saved = view("house", {}, { project: ["house"] });

describe("address", () => {
  it("holds only the view when nothing differs", () => {
    expect(toParams(saved, saved, null).toString()).toBe("view=house");
  });

  it("goes there and back with every kind of change", () => {
    const screen = view(
      "house",
      { layout: "board", group: "due", lanes: "person", sort: "title", show: ["checks"] },
      { project: ["", "pond"], text: "a b", focus: "week", status: ["waiting"] },
    );
    const back = fromParams(toParams(screen, saved, "x.md"), [saved]);
    expect(back.screen).toEqual(screen);
    expect(back.task).toBe("x.md");
    expect(sameScreen(back.screen, back.saved)).toBe(false);
  });

  it("remembers that a filter and the shown fields were emptied", () => {
    const screen = view("house", { show: [] });
    const back = fromParams(toParams(screen, saved, null), [saved]);
    expect(back.screen.filters.project).toEqual([]);
    expect(back.screen.show).toEqual([]);
  });

  it("falls back to the first view", () => {
    expect(fromParams(new URLSearchParams("view=gone"), [saved]).saved).toBe(saved);
  });
});

describe("views", () => {
  it("makes an id from the name, unique and short", () => {
    expect(viewId("Gärden & Pond", [])).toBe("garden-pond");
    expect(viewId("House", [saved])).toBe("house-2");
    expect(viewId("***", [])).toBe("view");
    expect(viewId("x".repeat(60), [])).toHaveLength(36);
  });

  it("moves left and right, not past the ends", () => {
    const [a, b] = [view("a"), view("b")];
    expect(moveView([a, b], "b", -1)).toEqual([b, a]);
    expect(moveView([a, b], "a", -1)).toEqual([a, b]);
  });

  it("restores the missing first views and touches no others", () => {
    const mine = view("all", { name: "Everything" });
    const restored = restoreViews([mine], firstViews);
    expect(restored[0]).toBe(mine);
    expect(restored.map((v) => v.id)).toEqual(["all", "triage", "house", "week"]);
  });
});
