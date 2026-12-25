import type { ClientRect, DroppableContainer } from "@dnd-kit/core";
import { describe, expect, it } from "vitest";
import { dropTarget } from "./dropTarget";

const rect = (left: number, top: number, width: number, height: number): ClientRect => ({
  left, top, width, height, right: left + width, bottom: top + height,
});
// Three columns of 100: "a" with two cards, "b" empty, "c" with one card right beside "b".
const rects = new Map<string, ClientRect>([
  ["a", rect(0, 0, 100, 500)],
  ["a\none", rect(0, 0, 100, 80)],
  ["a\ntwo", rect(0, 80, 100, 80)],
  ["b", rect(110, 0, 100, 500)],
  ["c", rect(220, 0, 100, 500)],
  ["c\nthree", rect(220, 0, 100, 80)],
]);
const at = (x: number, y: number) => {
  const droppableContainers = [...rects].map(([id, value]) => ({
    id, key: id, disabled: false, data: { current: {} },
    node: { current: null }, rect: { current: value },
  })) as unknown as DroppableContainer[];
  const found = dropTarget({
    active: { id: "a\none" } as never,
    // The dragged card hangs to the right of the pointer, as when it was gripped on its left.
    collisionRect: rect(x - 5, y - 5, 100, 80),
    droppableRects: rects,
    droppableContainers,
    pointerCoordinates: { x, y },
  });
  return found[0]?.id;
};

describe("where a drag lands", () => {
  it("takes an empty column under the pointer, not a card beside it", () => {
    expect(at(200, 40)).toBe("b");
  });
  it("takes the nearest task in the column under the pointer", () => {
    expect(at(230, 30)).toBe("c\nthree");
    expect(at(90, 110)).toBe("a\ntwo");
  });
  it("takes the column itself below its last task", () => {
    expect(at(50, 400)).toBe("a");
  });
  it("still finds something between two columns", () => {
    expect(at(105, 40)).toBeDefined();
  });
});
