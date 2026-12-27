import { useState } from "react";
import type { Status, Task } from "../api/taskTypes";
import { usePage } from "./context";
import { cellId, DropCell, TaskDnd } from "./dnd";
import { COLUMNS, groupTasks, sortTasks, STATUS_NAMES } from "./logic";
import { TaskItem } from "./TaskItem";

export const CARDS_PER_CELL = 20;

export function Board({ tasks, onDragging }: { tasks: Task[]; onDragging: (on: boolean) => void }) {
  const { screen, today, narrow } = usePage();
  const [folded, setFolded] = useState<Set<string>>(new Set());
  const [whole, setWhole] = useState<Set<string>>(new Set());
  const [tab, setTab] = useState<Status>("open");
  const columns = narrow ? [tab] : COLUMNS;
  const shown = tasks.filter((task) => COLUMNS.includes(task.status));
  const lanes = groupTasks(shown, screen.lanes, today, screen.filters.tag);
  const cells = new Map<string, string[]>();
  const content = lanes.map((lane) => ({
    ...lane,
    columns: columns.map((column) => {
      const id = cellId(lane.key, column);
      const all = sortTasks(
        lane.tasks.filter((task) => task.status === column),
        screen.sort,
        today,
      );
      const visible = whole.has(id) ? all : all.slice(0, CARDS_PER_CELL);
      cells.set(id, visible.map((task) => task.name));
      return { id, column, visible, more: all.length - visible.length };
    }),
  }));
  const total = (column: Status) => shown.filter((task) => task.status === column).length;
  const flip = (set: Set<string>, key: string) => {
    const next = new Set(set);
    if (!next.delete(key)) next.add(key);
    return next;
  };

  return (
    <TaskDnd cells={cells} tasks={shown} group={screen.lanes} onDragging={onDragging}>
      <div className="board">
        {narrow ? (
          <div className="tabs" role="tablist" aria-label="Column">
            {COLUMNS.map((column) => (
              <button key={column} type="button" role="tab" className="tab"
                aria-selected={tab === column} onClick={() => setTab(column)}>
                {STATUS_NAMES[column]} <span className="count">{total(column)}</span>
              </button>
            ))}
          </div>
        ) : (
          <div className="columns" aria-hidden="true">
            {COLUMNS.map((column) => (
              <div key={column} className="column-head">
                {STATUS_NAMES[column]} <span className="count">{total(column)}</span>
              </div>
            ))}
          </div>
        )}
        {content.map((lane) => {
          const shut = folded.has(lane.key);
          return (
            <section key={lane.key} className="lane">
              {screen.lanes !== "none" && (
                <h2 className="group-head">
                  <button type="button" aria-expanded={!shut}
                    onClick={() => setFolded(flip(folded, lane.key))}>
                    {lane.label} <span className="count">{lane.tasks.length}</span>
                  </button>
                </h2>
              )}
              {!shut && (
                <div className={narrow ? "cells is-narrow" : "cells"}>
                  {lane.columns.map(({ id, column, visible, more }) => (
                    <DropCell key={id} id={id} names={cells.get(id)!} className="cell"
                      label={`${lane.label}, ${STATUS_NAMES[column]}`}>
                      <ul className="items">
                        {visible.map((task) => (
                          <TaskItem key={task.name} task={task} cellId={id}
                            names={cells.get(id)!} card />
                        ))}
                      </ul>
                      {more > 0 && (
                        <button type="button" className="btn is-quiet"
                          onClick={() => setWhole(flip(whole, id))}>
                          Show {more} more
                        </button>
                      )}
                    </DropCell>
                  ))}
                </div>
              )}
            </section>
          );
        })}
      </div>
    </TaskDnd>
  );
}
