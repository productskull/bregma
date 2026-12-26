// One task, as a row of the list or a card of the board.
import type { Task } from "../api/taskTypes";
import { Popover } from "../components/Popover";
import { dropPosition, moveBack } from "./changes";
import { usePage } from "./context";
import { useDragItem } from "./dnd";
import { Fields } from "./Fields";
import { dateTexts, formatDate } from "./format";
import { PRIORITY_NAMES, STATUS_NAMES } from "./logic";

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
  if (drag.dragging) classes.push("is-dragged");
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
          !card && task.status !== "done" && (
            <button type="button" className="btn is-hover" disabled={!task.editable}
              onClick={() => void act(task, { status: "done" })}>
              Done
            </button>
          )
        )}
        <More task={task} names={names} />
      </div>
    </li>
  );
}

function Meta({ task }: { task: Task }) {
  const { screen, today, briefs } = usePage();
  const show = new Set(screen.show);
  const parts: { key: string; text: string; tone?: string }[] = [];
  const add = (key: string, text: string, tone?: string) => parts.push({ key, text, tone });
  if (show.has("status") && (task.status !== "open" || task.status_raw)) {
    add("status", task.status_raw ?? STATUS_NAMES[task.status]);
  }
  if (show.has("priority")) add("priority", PRIORITY_NAMES[task.shown_priority]);
  if (show.has("due") && task.status === "done") {
    if (task.due) add("due", formatDate(task.due));
  } else if (show.has("due")) {
    for (const { key, text, late } of dateTexts(task, today)) add(key, text, late ? "is-critical" : undefined);
  }
  if (show.has("project") && task.project) add("project", task.project);
  if (show.has("person") && task.assignee.length) add("person", task.assignee.join(", "));
  if (show.has("waiting_on") && task.waiting_on) {
    add("waiting", `waiting on ${task.waiting_on}`, "is-cut");
  }
  if (show.has("checks") && task.checks.total) {
    add("checks", `${task.checks.done}/${task.checks.total} ticked`);
  }
  const { verdict, last_day } = briefs.state?.briefs[task.name] ?? {};
  if (last_day && !task.due && task.status !== "done") {
    add("last-day", `names a last day, ${formatDate(last_day)}`, "is-brief");
  }
  if (task.status !== "done" && verdict === "brief") add("brief", "has a brief", "is-brief");
  if (task.status !== "done" && verdict === "ask") add("brief", "has a question", "is-brief");
  if (parts.length === 0) return null;
  return (
    <span className="meta">
      {parts.map(({ key, text, tone }) => (
        <span key={key} className={tone} title={tone === "is-cut" ? text : undefined}>
          {text}
        </span>
      ))}
    </span>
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
    <Popover label="More" name={`More for ${task.title}`} className="btn is-hover">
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
