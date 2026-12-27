import { DragOverlay } from "@dnd-kit/core";
import type { Task } from "../api/taskTypes";
import { usePage } from "./context";
import { Meta } from "./Meta";

/** What hangs on the pointer during a drag. The task itself stays, dimmed, where it was or would land. */
export function DragCopy({ task }: { task: Task | undefined }) {
  const card = usePage().screen.layout === "board";
  // The overlay is placed in measured pixels, which the theme's zoom would scale once more.
  const zoom = (document.documentElement as { currentCSSZoom?: number }).currentCSSZoom ?? 1;
  return (
    <DragOverlay dropAnimation={null} transition="none" style={{ zoom: 1 / zoom }}>
      {task && (
        <div className={card ? "item is-card is-dragged" : "item is-row is-dragged"} style={{ zoom }}
          aria-hidden="true">
          <div className="item-main">
            <span className="item-title">{task.title}</span>
            <Meta task={task} />
          </div>
        </div>
      )}
    </DragOverlay>
  );
}
