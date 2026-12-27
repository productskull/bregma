// Tells the server what this window shows, so that an agent beside it can be asked about "this one".
// docs/NOW.md says what is sent, and what never is.
import { useEffect } from "react";
import { useLocation } from "react-router";
import { putNow, type OnScreen, type TasksOnScreen } from "../api/now";

export const SETTLE_MS = 400;
export const SIGN_OF_LIFE_MS = 60_000;

/** As many names as the server takes. */
const MOST_NAMES = 200;

/** After a click a group may be folded, which changes what is seen and nothing else. */
const EVENTS = ["focus", "blur", "pageshow", "click"];

interface Parts {
  /** The names of the tasks are read from the page, which has them in the order that is seen. */
  tasks: Omit<TasksOnScreen, "shown"> | null;
  editing: boolean;
}

const nothing: Parts = { tasks: null, editing: false };
const parts: Parts = { ...nothing };
const listeners = new Set<() => void>();
/** A new name with every load. The old window says goodbye by itself. */
const name = Array.from(crypto.getRandomValues(new Uint8Array(8)), (n) => (n % 36).toString(36)).join("");

function set<K extends keyof Parts>(key: K, value: Parts[K]) {
  parts[key] = value;
  listeners.forEach((listener) => listener());
}

/** A part of the page says what it shows, for as long as it is there. */
export function useOnScreen<K extends keyof Parts>(key: K, value: Parts[K]) {
  const words = JSON.stringify(value);
  useEffect(() => set(key, JSON.parse(words) as Parts[K]), [key, words]);
  useEffect(() => () => set(key, nothing[key]), [key]);
}

function namesOnPage(): string[] {
  const rows = [...document.querySelectorAll<HTMLElement>("main [data-task]")];
  return rows.slice(0, MOST_NAMES).map((row) => row.dataset.task!);
}

/** The path as a person would write it. */
function plain(path: string): string {
  try {
    return decodeURI(path);
  } catch {
    return path;
  }
}

/** Once, in the frame. A report that fails is dropped: the next one says it all again. */
export function useReport(token: string) {
  const { pathname, search } = useLocation();
  const address = plain(pathname) + search;
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    const send = (closed = false) => {
      clearTimeout(timer);
      const said: OnScreen = {
        window: name,
        address: address.slice(0, 4000),
        heading: (document.querySelector("main h1")?.textContent ?? "").slice(0, 300),
        active: document.hasFocus(),
        closed,
        editing: parts.editing,
        tasks: parts.tasks && { ...parts.tasks, shown: namesOnPage() },
      };
      putNow(said, token).catch(() => {});
    };
    const soon = () => {
      clearTimeout(timer);
      timer = setTimeout(send, SETTLE_MS);
    };
    const bye = () => send(true);
    soon();
    listeners.add(soon);
    const life = setInterval(send, SIGN_OF_LIFE_MS);
    for (const event of EVENTS) window.addEventListener(event, soon);
    window.addEventListener("pagehide", bye);
    return () => {
      clearTimeout(timer);
      clearInterval(life);
      listeners.delete(soon);
      for (const event of EVENTS) window.removeEventListener(event, soon);
      window.removeEventListener("pagehide", bye);
    };
  }, [address, token]);
}
