// `/` search, `n` new task, up and down between tasks, `d` done, Esc back.
import { useEffect, useRef } from "react";

export interface KeyHandlers {
  search: () => void;
  add: () => void;
  done: (name: string) => void;
  back: () => void;
  openName: string | null;
  /** While a task is being dragged the arrows belong to the drag. */
  dragging: boolean;
}

const typing = (at: Element) =>
  at.matches("input, textarea, select, [contenteditable]") || at.closest(".pop, .dialog") !== null;

export function useKeys(handlers: KeyHandlers) {
  const latest = useRef(handlers);
  latest.current = handlers;

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const { search, add, done, back, openName, dragging } = latest.current;
      if (event.defaultPrevented || dragging) return;
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      const at = document.activeElement ?? document.body;
      if (event.key === "Escape") {
        if (at.closest(".pop, .dialog") || !openName) return;
        // Leaving a field first saves what is in it.
        (at as HTMLElement).blur();
        return back();
      }
      if (typing(at)) return;
      if (event.key === "/") {
        event.preventDefault();
        search();
      } else if (event.key === "n") {
        event.preventDefault();
        add();
      } else if (event.key === "d") {
        const name = at.closest<HTMLElement>("[data-item]")?.dataset.item;
        const target = name ?? (at === document.body || at.closest(".details") ? openName : null);
        if (target) done(target);
      } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        if (at !== document.body && !at.closest(".list, .board")) return;
        const all = [...document.querySelectorAll<HTMLElement>("[data-task]")];
        if (all.length === 0) return;
        event.preventDefault();
        const here = all.indexOf(
          at.closest("[data-item]")?.querySelector<HTMLElement>("[data-task]") as HTMLElement,
        );
        const step = event.key === "ArrowDown" ? 1 : -1;
        const next = here < 0 ? 0 : Math.max(0, Math.min(all.length - 1, here + step));
        all[next]!.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
}
