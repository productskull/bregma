// Dragging, shared by the list and the board. The result is worked out in changes.ts.
import {
  DndContext,
  KeyboardSensor,
  MouseSensor,
  TouchSensor,
  useDroppable,
  useSensor,
  useSensors,
  type Announcements,
  type DragEndEvent,
} from "@dnd-kit/core";
import {
  SortableContext,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { useState, type ReactNode } from "react";
import type { Status, Task } from "../api/taskTypes";
import { dropResult, type Cell } from "./changes";
import { usePage } from "./context";
import { DragCopy } from "./DragCopy";
import { dropTarget } from "./dropTarget";

export const cellId = (group: string, column: Status | null = null) =>
  JSON.stringify([group, column]);
const cellOf = (id: string): Cell => {
  const [group, column] = JSON.parse(id) as [string, Status | null];
  return { group, column };
};
const itemId = (cell: string, name: string) => `${cell}\n${name}`;
const parts = (id: string) => {
  const [cell, name] = id.split("\n") as [string, string?];
  return { cell, name: name ?? null };
};

interface Props {
  /** The names shown per cell id. */
  cells: Map<string, string[]>;
  tasks: Task[];
  group: Parameters<typeof dropResult>[0]["group"];
  onDragging: (dragging: boolean) => void;
  children: ReactNode;
}

export function TaskDnd({ cells, tasks, group, onDragging, children }: Props) {
  const { screen, act, store } = usePage();
  const [held, setHeld] = useState<string | null>(null);
  const hold = (name: string | null) => {
    setHeld(name);
    onDragging(name !== null);
  };
  const sensors = useSensors(
    useSensor(MouseSensor, { activationConstraint: { distance: 6 } }),
    useSensor(TouchSensor, { activationConstraint: { delay: 200, tolerance: 6 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );
  const title = (id: string | number) =>
    tasks.find((task) => task.name === parts(String(id)).name)?.title ?? "the group";
  const announcements: Announcements = {
    onDragStart: ({ active }) => `Lifted ${title(active.id)}.`,
    onDragOver: ({ over }) => (over ? `Over ${title(over.id)}.` : ""),
    onDragEnd: ({ active, over }) => (over ? `Dropped ${title(active.id)}.` : "Not moved."),
    onDragCancel: () => "Not moved.",
  };

  const end = ({ active, over }: DragEndEvent) => {
    hold(null);
    if (!over) return;
    const from = parts(String(active.id));
    const to = parts(String(over.id));
    const task = tasks.find((other) => other.name === from.name);
    if (!task) return;
    const result = dropResult({
      task,
      group,
      from: cellOf(from.cell),
      to: cellOf(to.cell),
      names: cells.get(to.cell) ?? [],
      over: to.name,
      ownOrder: screen.sort === "order",
    });
    if (!result) return;
    if (result.unsorted) store.say("Sort by my order to move tasks.");
    else if (Object.keys(result.set).length) void act(task, result.set, result.order);
    else if (result.order) void store.order(result.order, "Moved", result.back);
  };

  return (
    <DndContext
      sensors={sensors}
      collisionDetection={dropTarget}
      accessibility={{
        announcements,
        screenReaderInstructions: {
          draggable: "Press space to lift, arrows to move, space to drop, escape to cancel.",
        },
      }}
      onDragStart={({ active }) => hold(parts(String(active.id)).name)}
      onDragCancel={() => hold(null)}
      onDragEnd={end}
    >
      {children}
      <DragCopy task={tasks.find((task) => task.name === held)} />
    </DndContext>
  );
}

export function DropCell(props: {
  id: string;
  names: string[];
  className: string;
  label: string;
  children: ReactNode;
}) {
  const { setNodeRef, isOver } = useDroppable({ id: props.id });
  return (
    <SortableContext
      items={props.names.map((name) => itemId(props.id, name))}
      strategy={verticalListSortingStrategy}
    >
      <div
        ref={setNodeRef}
        className={isOver ? `${props.className} is-over` : props.className}
        role="group"
        aria-label={props.label}
      >
        {props.children}
      </div>
    </SortableContext>
  );
}

export function useDragItem(cell: string, name: string, enabled: boolean) {
  const sortable = useSortable({ id: itemId(cell, name), disabled: !enabled });
  const { listeners = {}, attributes } = sortable;
  const { onMouseDown, ...handle } = listeners;
  return {
    ref: sortable.setNodeRef,
    handleRef: sortable.setActivatorNodeRef,
    style: {
      transform: CSS.Translate.toString(sortable.transform),
      transition: sortable.transition,
    },
    row: enabled ? { onMouseDown: onMouseDown as React.MouseEventHandler | undefined } : {},
    handle: enabled
      ? { ...handle, "aria-describedby": attributes["aria-describedby"] }
      : null,
    dragging: sortable.isDragging,
    over: sortable.isOver && !sortable.isDragging,
  };
}
