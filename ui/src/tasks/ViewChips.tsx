// The saved views in one row, the menu of the current one, and saving a new one.
import { useEffect, useRef, useState, type FormEvent } from "react";
import type { Task, View } from "../api/taskTypes";
import { Popover } from "../components/Popover";
import { countView } from "./logic";
import { MAX_VIEWS, moveView, restoreViews } from "./views";

export function NameForm(props: { initial?: string; action: string; onName: (name: string) => void }) {
  const [name, setName] = useState(props.initial ?? "");
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (name.trim()) props.onName(name.trim());
  };
  return (
    <form className="name-form" onSubmit={submit}>
      <label className="control">
        <span>Name</span>
        <input value={name} maxLength={40} onChange={(e) => setName(e.target.value)} />
      </label>
      <button type="submit" className="btn" disabled={!name.trim()}>
        {props.action}
      </button>
    </form>
  );
}

interface Props {
  views: View[];
  defaults: View[];
  currentId: string;
  tasks: Task[];
  today: string;
  onChoose: (id: string) => void;
  onSave: (views: View[]) => void;
  onSaveAs: (name: string) => void;
}

export function ViewChips(props: Props) {
  const { views, defaults, currentId, tasks, today, onChoose, onSave } = props;
  const restorable = restoreViews(views, defaults).length > views.length;
  const row = useRef<HTMLElement>(null);
  // On a narrow screen the chosen view may be out of sight.
  useEffect(() => {
    row.current?.querySelector(".is-current")?.scrollIntoView?.({ block: "nearest", inline: "nearest" });
  }, [currentId]);
  return (
    <div className="chips-line">
      <nav className="chips" aria-label="Views" ref={row}>
        {views.map((view, index) => {
          const { total, due } = countView(view, tasks, today);
          const current = view.id === currentId;
          return (
            <span key={view.id} className={current ? "chip is-current" : "chip"}>
              <button type="button" className="chip-name" aria-current={current || undefined}
                onClick={() => onChoose(view.id)}>
                {view.name} <span className="count">{total}{due > 0 && `, ${due} due`}</span>
              </button>
              {current && (
                <Popover icon="more" name={`Options for ${view.name}`} tip="Options" className="chip-menu">
                  {(close) => (
                    <div className="menu">
                      <NameForm initial={view.name} action="Rename"
                        onName={(name) => {
                          close();
                          onSave(views.map((v) => (v.id === view.id ? { ...v, name } : v)));
                        }} />
                      <button type="button" className="btn" disabled={index === 0}
                        onClick={() => onSave(moveView(views, view.id, -1))}>
                        Move left
                      </button>
                      <button type="button" className="btn" disabled={index === views.length - 1}
                        onClick={() => onSave(moveView(views, view.id, 1))}>
                        Move right
                      </button>
                      <button type="button" className="btn" disabled={views.length === 1}
                        onClick={() => onSave(views.filter((v) => v.id !== view.id))}>
                        Remove
                      </button>
                      <button type="button" className="btn" disabled={!restorable}
                        onClick={() => {
                          close();
                          onSave(restoreViews(views, defaults));
                        }}>
                        Restore the first views
                      </button>
                    </div>
                  )}
                </Popover>
              )}
            </span>
          );
        })}
      </nav>
      {views.length < MAX_VIEWS && (
        <Popover icon="add" name="Save as a new view" className="btn is-bare">
          {(close) => (
            <div className="menu">
              <p className="note">Save what is on screen as a view.</p>
              <NameForm action="Save view"
                onName={(name) => {
                  close();
                  props.onSaveAs(name);
                }} />
            </div>
          )}
        </Popover>
      )}
    </div>
  );
}
