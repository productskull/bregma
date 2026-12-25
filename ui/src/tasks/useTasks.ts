// The task list and every change to it: shown at once, sent one after the other, undoable.
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "../api/client";
import { addTask, changeTask, getTasks, putOrder, tickCheck, undoChange } from "../api/tasks";
import type { Changed, Task, TaskFields, TaskList } from "../api/taskTypes";
import { useRefresh } from "../hooks/useRefresh";
import { applyOrder, applySet, type OrderMove } from "./changes";
import { isFinished } from "./logic";

export const UNDO_MS = 10_000;

export interface Notice {
  id: number;
  text: string;
  undo: (() => void) | null;
}

export interface Outcome {
  task: Task | null;
  /** Set when the file had changed: it is what the file says now, or `null` if it is gone. */
  conflict?: Task | null;
  failed?: boolean;
}

export const CHANGED_TEXT =
  "This file was changed elsewhere, so nothing was saved. This is what it says now.";

const messageOf = (failure: unknown) =>
  failure instanceof Error ? failure.message : "Something went wrong.";

function place(list: TaskList, task: Task | null, name: string): TaskList {
  const at = list.tasks.findIndex((other) => other.name === name);
  const tasks = list.tasks.filter((other) => other.name !== name && other.name !== task?.name);
  const finished = list.finished.filter(
    (other) => other.name !== name && other.name !== task?.name,
  );
  if (task && isFinished(task)) finished.unshift(task);
  else if (task) tasks.splice(at < 0 ? tasks.length : at, 0, task);
  return { ...list, tasks, finished };
}

export function useTasks(token: string) {
  const generation = useRef(0);
  const pending = useRef(0);
  const load = useCallback(async (signal: AbortSignal) => {
    const at = generation.current;
    return { list: await getTasks(signal), at };
  }, []);
  const server = useRefresh(load);

  const current = useRef<TaskList | null>(null);
  const [data, setData] = useState<TaskList | null>(null);
  const update = useCallback((change: (list: TaskList) => TaskList) => {
    if (!current.current) return;
    current.current = change(current.current);
    setData(current.current);
  }, []);

  useEffect(() => {
    const answer = server.data;
    // An answer asked for before the last change would bring old content back.
    if (!answer || answer.at !== generation.current || pending.current > 0) return;
    current.current = answer.list;
    setData(answer.list);
  }, [server.data]);

  const [notice, setNotice] = useState<Notice | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const count = useRef(0);
  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(null), UNDO_MS);
    return () => clearTimeout(timer);
  }, [notice]);
  const say = useCallback((text: string, undo: (() => void) | null = null) => {
    setNotice({ id: ++count.current, text, undo });
  }, []);

  // Our own writes move a file on: from the version a change was made on to the one it is now.
  const moved = useRef(new Map<string, { name: string; version: string }>());
  const latest = (name: string, version: string) => {
    let now = { name, version };
    for (let next = moved.current.get(version); next; next = moved.current.get(now.version)) {
      now = next;
    }
    return now;
  };

  const queue = useRef<Promise<unknown>>(Promise.resolve());
  const enqueue = useCallback(
    <T,>(run: () => Promise<T>): Promise<T> => {
      pending.current++;
      generation.current++;
      const done = queue.current.then(run).finally(() => {
        pending.current--;
        generation.current++;
      });
      queue.current = done.catch(() => undefined);
      return done;
    },
    [],
  );

  const { retry } = server;
  const fail = useCallback(
    (failure: unknown, name: string): Outcome => {
      if (failure instanceof ApiError && failure.code === "changed") {
        const task = (failure.body as { task?: Task | null } | null)?.task ?? null;
        update((list) => place(list, task, name));
        setProblem(CHANGED_TEXT);
        return { task, conflict: task };
      }
      setProblem(`Not saved. ${messageOf(failure)}`);
      return { task: null, failed: true };
    },
    [update],
  );

  const undo = useCallback(
    (id: string, name: string) => () => {
      setNotice(null);
      void enqueue(async () => {
        try {
          const { task } = await undoChange(id, token);
          moved.current.clear();
          update((list) => place(list, task, name));
          say("Undone");
        } catch (failure) {
          setProblem(`Not undone. ${messageOf(failure)}`);
        }
      }).then(retry);
    },
    [enqueue, retry, say, token, update],
  );

  /** Sends one write for a task and takes over its answer. */
  const send = useCallback(
    (
      task: Task,
      call: (name: string, version: string) => Promise<Changed>,
      text: string,
      before: Task | null,
    ) =>
      enqueue(async (): Promise<Outcome> => {
        const from = latest(task.name, task.version);
        try {
          const answer = await call(from.name, from.version);
          if (answer.task.version !== from.version) {
            moved.current.set(from.version, answer.task);
          }
          update((list) => place(list, answer.task, from.name));
          setProblem(null);
          say(text, undo(answer.undo, answer.task.name));
          return { task: answer.task };
        } catch (failure) {
          if (before) update((list) => place(list, before, from.name));
          const outcome = fail(failure, from.name);
          retry();
          return outcome;
        }
      }),
    [enqueue, fail, retry, say, undo, update],
  );

  const change = useCallback(
    (task: Task, body: { set?: TaskFields; note?: string }, text = "Saved") => {
      const list = current.current;
      const before =
        [...(list?.tasks ?? []), ...(list?.finished ?? [])].find((t) => t.name === task.name) ??
        null;
      if (body.set && before) {
        update((now) => place(now, applySet(before, body.set!, now.today), task.name));
      }
      return send(
        task,
        (name, version) => changeTask(name, { version, ...body }, token),
        text,
        before,
      );
    },
    [send, token, update],
  );

  const check = useCallback(
    (task: Task, line: number, text: string, checked: boolean) =>
      send(
        task,
        (name, version) => tickCheck(name, { version, line, text, checked }, token),
        checked ? "Ticked" : "Unticked",
        null,
      ),
    [send, token],
  );

  const order = useCallback(
    function reorder(
      move: OrderMove,
      text: string | null = "Moved",
      back?: OrderMove | null,
    ): Promise<void> {
      const places = new Map(current.current?.tasks.map((t) => [t.name, t.place]));
      update((list) => ({ ...list, tasks: applyOrder(list.tasks, move) }));
      return enqueue(async () => {
        try {
          await putOrder(move, token);
          if (text) say(text, back ? () => void reorder(back, "Undone") : null);
        } catch (failure) {
          update((list) => ({
            ...list,
            tasks: list.tasks.map((t) => ({ ...t, place: places.get(t.name) ?? null })),
          }));
          setProblem(`Not moved. ${messageOf(failure)}`);
        }
      });
    },
    [enqueue, say, token, update],
  );

  const add = useCallback(
    (fields: TaskFields & { title: string }, shows: (task: Task) => boolean = () => true) =>
      enqueue(async (): Promise<Task | null> => {
        try {
          const answer = await addTask(fields, token);
          update((list) => place(list, answer.task, answer.task.name));
          setProblem(null);
          const hidden = shows(answer.task) ? "" : ". This view does not show it";
          say(`Added "${answer.task.title}"${hidden}`, undo(answer.undo, answer.task.name));
          return answer.task;
        } catch (failure) {
          setProblem(`Not added. ${messageOf(failure)}`);
          return null;
        }
      }),
    [enqueue, say, token, undo, update],
  );

  return {
    data,
    error: server.error,
    retry,
    notice,
    say,
    problem,
    clearProblem: () => setProblem(null),
    change,
    check,
    order,
    add,
  };
}

export type TaskStore = ReturnType<typeof useTasks>;
