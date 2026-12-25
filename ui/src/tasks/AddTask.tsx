import { useState, type RefObject } from "react";
import type { View } from "../api/taskTypes";
import { inherited } from "./changes";
import { matches } from "./logic";
import type { TaskStore } from "./useTasks";

interface Props {
  screen: View;
  today: string;
  add: TaskStore["add"];
  inputRef: RefObject<HTMLInputElement | null>;
}

export function AddTask({ screen, today, add, inputRef }: Props) {
  const [title, setTitle] = useState("");
  return (
    <form className="add" onSubmit={async (event) => {
      event.preventDefault();
      const typed = title.trim();
      if (!typed) return;
      setTitle("");
      const task = await add({ title: typed, ...inherited(screen.filters) }, (made) =>
        matches(made, screen.filters, today),
      );
      if (!task) setTitle((now) => now || typed);
    }}>
      <input ref={inputRef} aria-label="Add a task" placeholder="Add a task..." value={title}
        onChange={(e) => setTitle(e.target.value)} />
    </form>
  );
}
