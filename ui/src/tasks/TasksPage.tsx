// The one Tasks page: views, the filter line, the list or board and the open task.
import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router";
import { useApp } from "../app/context";
import { useOnScreen } from "../app/onScreen";
import type { TaskList, View } from "../api/taskTypes";
import { PageHeading } from "../components/PageHeading";
import { useMedia } from "../hooks/useMedia";
import { AddTask } from "./AddTask";
import { Asks } from "./Asks";
import { Board } from "./Board";
import { PageContext } from "./context";
import { BriefsLine } from "./BriefsLine";
import { Details } from "./Details";
import { FilterLine } from "./FilterLine";
import { List } from "./List";
import { select, valuesOf } from "./logic";
import { SyncLine, SyncTrouble } from "./SyncLine";
import { UndoLine } from "./UndoLine";
import { useActions } from "./useActions";
import { useAddress } from "./useAddress";
import type { Briefs } from "./useBriefs";
import { useKeys } from "./useKeys";
import type { Sync } from "./useSync";
import type { TaskStore } from "./useTasks";
import type { useViews } from "./useViews";
import { ViewChips } from "./ViewChips";
import { filtersInUse, MAX_VIEWS, sameScreen, viewId } from "./views";

interface Props {
  store: TaskStore;
  data: TaskList;
  views: ReturnType<typeof useViews>;
  saved: View[];
  sync: Sync;
  briefs: Briefs;
}

export function TasksPage({ store, data, views, saved: all, sync, briefs }: Props) {
  const { boot } = useApp();
  const { today, tasks, finished, folder, bad_dates, unreadable } = data;
  const address = useAddress(all);
  const { screen, saved, task: openName } = address;
  const actions = useActions(store, today);
  const narrow = useMedia("(max-width:719px)");
  const [dragging, setDragging] = useState(false);
  const search = useRef<HTMLInputElement>(null);
  const adding = useRef<HTMLInputElement>(null);

  const everything = [...tasks, ...finished];
  const listed = everything.find((task) => task.name === openName);
  const shown = select(screen, tasks, finished, today);
  const board = screen.layout === "board" && screen.filters.focus !== "triage";
  const changed = !sameScreen(screen, saved);
  useOnScreen("tasks", {
    view: saved.name,
    layout: board ? "board" : "list",
    filters: filtersInUse(screen),
    total: shown.length,
    open: openName,
  });

  // Opened without an address: nothing to triage is no reason to start on an empty page.
  const [params] = useSearchParams();
  const plain = useRef(params.size === 0);
  useEffect(() => {
    if (!plain.current) return;
    plain.current = false;
    const next = all[1];
    if (screen.filters.focus === "triage" && shown.length === 0 && next) address.show(next, true);
  });

  const close = () => {
    const name = openName;
    address.openTask(null);
    // Once the panel is gone, back to the row it was opened from.
    setTimeout(() => {
      const rows = [...document.querySelectorAll<HTMLElement>("[data-task]")];
      rows.find((row) => row.dataset.task === name)?.focus();
    });
  };
  /** A finished task moves to a file of another name; the open one is followed. */
  const act: typeof actions.act = async (task, set, order) => {
    const outcome = await actions.act(task, set, order);
    const now = outcome.task?.name;
    if (now && now !== task.name && openName === task.name) address.openTask(now, true);
    return outcome;
  };

  useKeys({
    openName,
    dragging,
    search: () => search.current?.focus(),
    add: () => adding.current?.focus(),
    back: close,
    done: (name) => {
      const task = everything.find((other) => other.name === name);
      if (task && task.editable && task.status !== "done") void act(task, { status: "done" });
    },
  });

  const saveViews = (next: View[]) => {
    views.save(next);
    // Naming the view in the address keeps it chosen when the first one changes.
    if (next.some((view) => view.id === saved.id)) address.setScreen(screen, true);
    else address.show(next[0]!, true);
  };
  const saveAs = (name: string) => {
    if (all.length >= MAX_VIEWS) return;
    const view = { ...screen, id: viewId(name, all), name };
    views.save([...all, view]);
    address.show(view);
  };
  const save = () => {
    views.save(all.map((view) => (view.id === saved.id ? screen : view)));
    address.show(screen, true);
  };

  const page = {
    screen,
    today,
    twoDates: data.two_dates,
    projects: valuesOf(everything, "project"),
    people: valuesOf(everything, "person"),
    tags: valuesOf(tasks, "tag"),
    store,
    briefs,
    act,
    openName,
    open: (name: string) => address.openTask(name),
    narrow,
  };

  return (
    <PageContext.Provider value={page}>
      <div className={openName ? "tasks-page has-details" : "tasks-page"}>
        <div className="tasks-main">
          <div className="tasks-head">
            <PageHeading title="Tasks" />
            {folder.exists && (
              <AddTask screen={screen} today={today} add={store.add} inputRef={adding} />
            )}
            <SyncLine sync={sync} />
          </div>
          <SyncTrouble sync={sync} />
          {!folder.exists ? (
            <p className="empty">No tasks folder found in this workspace.</p>
          ) : (
            <>
              <ViewChips views={all} defaults={views.defaults} currentId={saved.id} tasks={tasks}
                today={today} onSave={saveViews} onSaveAs={saveAs}
                onChoose={(id) => address.show(all.find((view) => view.id === id)!)} />
              <FilterLine screen={screen} tasks={everything} changed={changed}
                full={all.length >= MAX_VIEWS} searchRef={search} onScreen={address.setScreen}
                onSave={save} onSaveAs={saveAs} onReset={() => address.show(saved)} />
              {screen.filters.focus === "today" && <BriefsLine briefs={briefs} />}
              {store.error && (
                <div className="alert" role="status">
                  <p>Could not refresh. These are the last tasks.</p>
                  <button type="button" className="btn" onClick={store.retry}>Try again</button>
                </div>
              )}
              {views.error && <p className="alert" role="alert">{views.error}</p>}
              {store.problem && (
                <div className="alert" role="alert">
                  <p>{store.problem}</p>
                  <button type="button" className="btn" onClick={store.clearProblem}>OK</button>
                </div>
              )}
              {shown.length === 0 ? (
                <p className="empty">No tasks here.</p>
              ) : board ? (
                <Board key={saved.id} tasks={shown} onDragging={setDragging} />
              ) : (
                <List key={saved.id} tasks={shown} onDragging={setDragging} />
              )}
              {bad_dates > 0 && <p className="note">Dates that could not be read: {bad_dates}.</p>}
              {unreadable > 0 && (
                <p className="note">Files that could not be read and were skipped: {unreadable}.</p>
              )}
            </>
          )}
        </div>
        {openName && (
          <Details name={openName} listed={listed}
            folder={`${boot.workspace.path}/${folder.path}`} onClose={close} />
        )}
        <UndoLine notice={store.notice} />
        {actions.ask && <Asks ask={actions.ask} today={today} twoDates={data.two_dates} onAnswer={actions.answer} />}
      </div>
    </PageContext.Provider>
  );
}
