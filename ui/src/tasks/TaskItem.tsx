// One task, as a row of the list or a card of the board.
import type { Task } from "../api/taskTypes";
import { IconButton } from "../components/IconButton";
import { Popover } from "../components/Popover";
import { dropPosition, moveBack } from "./changes";
import { usePage } from "./context";
import { useDragItem } from "./dnd";
import { Fields } from "./Fields";
import { Meta } from "./Meta";

interface Props {
  task: Task;
  cellId: string;
  /** The names shown in this cell, from the top. */
  names: string[];
  card?: boolean;
}

export function TaskItem({ task, cellId, names, card = false }: Props) {
  const { screen, openName, open, act, narrow } = usePage();
  const drag = useDragItem(cellId, task.name, !narrow && task.editable);
  const triage = screen.filters.focus === "triage";
  const classes = ["item", card ? "is-card" : "is-row"];
  if (openName === task.name) classes.push("is-open");
  if (drag.dragging) classes.push("is-lifted");
  if (drag.over) classes.push("is-over");
  return (
    <li ref={drag.ref} data-item={task.name} className={classes.join(" ")} style={drag.style} {...drag.row}>
      {drag.handle && (
        <button
          type="button"
          className="grip"
          aria-label={`Move ${task.title}`}
          ref={drag.handleRef}
          {...drag.handle}
        />
      )}
      <div className="item-main">
        <button type="button" className="item-title" data-task={task.name} onClick={() => open(task.name)}>
          {task.title}
        </button>
        <Meta task={task} />
      </div>
      <div className={triage ? "item-actions is-shown" : "item-actions"}>
        {triage ? (
          <>
            <button type="button" className="btn" disabled={!task.editable}
              onClick={() => void act(task, { priority: "prioritized" })}>
              Prioritize
            </button>
            <button type="button" className="btn" disabled={!task.editable}
              onClick={() => void act(task, { priority: "backlog" })}>
              Backlog
            </button>
            <button type="button" className="btn" disabled={!task.editable}
              onClick={() => void act(task, { status: "dropped" })}>
              Drop
            </button>
          </>
        ) : (
          task.status !== "done" && (
            <IconButton icon="done" label="Done" disabled={!task.editable}
              onClick={() => void act(task, { status: "done" })} />
          )
        )}
        <More task={task} names={names} />
      </div>
    </li>
  );
}

/** Everything dragging does, for keyboard and touch. */
function More({ task, names }: { task: Task; names: string[] }) {
  const { screen, act, store, projects, people } = usePage();
  const at = names.indexOf(task.name);
  const ownOrder = screen.sort === "order";
  const move = (over: string) => {
    const { above, before } = dropPosition(names, task.name, over);
    void store.order({ name: task.name, above, before }, "Moved", moveBack(names, task.name));
  };
  const moves = [
    { label: "Move up", over: names[at - 1] },
    { label: "Move down", over: names[at + 1] },
    { label: "To the top", over: at > 0 ? names[0] : undefined },
  ];
  return (
    <Popover icon="more" name={`More for ${task.title}`} tip="More">
      {(close) => (
        <div className="more">
          <Fields task={task} projects={projects} people={people} onSet={(set) => act(task, set)} />
          <div className="buttons">
            {moves.map(({ label, over }) => (
              <button key={label} type="button" className="btn"
                disabled={!ownOrder || over === undefined || task.status === "done"}
                onClick={() => {
                  close();
                  move(over!);
                }}>
                {label}
              </button>
            ))}
          </div>
          {!ownOrder && <p className="note">Sort by my order to move tasks.</p>}
        </div>
      )}
    </Popover>
  );
}
