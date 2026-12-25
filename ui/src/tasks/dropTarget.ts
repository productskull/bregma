// Which cell or task a drag is over: first the cell under the pointer, then the nearest task in it.
import { closestCenter, closestCorners, pointerWithin, type CollisionDetection } from "@dnd-kit/core";

/** The id of a task is its cell's id, a line break and its name; a cell's id has no line break. */
const cellPart = (id: string | number) => String(id).split("\n")[0]!;
const isCell = (id: string | number) => !String(id).includes("\n");

export const dropTarget: CollisionDetection = (args) => {
  const pointer = args.pointerCoordinates;
  if (!pointer) return closestCorners(args); // the keyboard has none
  const under = pointerWithin(args);
  const hit = under.find(({ id }) => isCell(id)) ?? under[0];
  if (!hit) return closestCorners(args); // between two cells
  const cell = cellPart(hit.id);
  const items = args.droppableContainers.filter(({ id }) => !isCell(id) && cellPart(id) === cell);
  const lowest = Math.max(...items.map(({ id }) => args.droppableRects.get(id)?.bottom ?? -Infinity));
  if (pointer.y > lowest) return under.filter(({ id }) => id === cell); // the free space at the end
  // Measured from the pointer: a tall card must not reach into the next place by its size.
  const spot = { top: pointer.y, bottom: pointer.y, left: pointer.x, right: pointer.x, width: 0, height: 0 };
  return closestCenter({ ...args, collisionRect: spot, droppableContainers: items });
};
