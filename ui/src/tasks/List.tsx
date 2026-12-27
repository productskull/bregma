import { useState } from "react";
import type { Task } from "../api/taskTypes";
import { usePage } from "./context";
import { cellId, DropCell, TaskDnd } from "./dnd";
import { groupTasks, sortTasks } from "./logic";
import { TaskItem } from "./TaskItem";

export function List({ tasks, onDragging }: { tasks: Task[]; onDragging: (on: boolean) => void }) {
  const { screen, today } = usePage();
  const [folded, setFolded] = useState<Set<string>>(new Set());
  const triage = screen.filters.focus === "triage";
  const groups = groupTasks(tasks, screen.group, today, screen.filters.tag).map((bucket) => ({
    ...bucket,
    id: cellId(bucket.key),
    tasks: sortTasks(bucket.tasks, screen.sort, today, triage),
  }));
  const cells = new Map(groups.map((g) => [g.id, g.tasks.map((task) => task.name)]));
  const toggle = (key: string) => {
    const next = new Set(folded);
    if (!next.delete(key)) next.add(key);
    setFolded(next);
  };
  return (
    <TaskDnd cells={cells} tasks={tasks} group={screen.group} onDragging={onDragging}>
      <div className="list">
        {groups.map((group) => {
          const names = cells.get(group.id)!;
          const shut = folded.has(group.key);
          return (
            <DropCell key={group.id} id={group.id} names={shut ? [] : names} label={group.label} className="group">
              {screen.group !== "none" && (
                <h2 className="group-head">
                  <button type="button" aria-expanded={!shut} onClick={() => toggle(group.key)}>
                    {group.label} <span className="count">{group.tasks.length}</span>
                  </button>
                </h2>
              )}
              {!shut && (
                <ul className="items">
                  {group.tasks.map((task) => (
                    <TaskItem key={task.name} task={task} cellId={group.id} names={names} />
                  ))}
                </ul>
              )}
            </DropCell>
          );
        })}
      </div>
    </TaskDnd>
  );
}
