import type { Notice } from "./useTasks";

/** Always there, so that a screen reader hears what is put into it. */
export function UndoLine({ notice }: { notice: Notice | null }) {
  return (
    <div className="undo-place" role="status">
      {notice && (
        <div className="undo" key={notice.id}>
          <span>{notice.text}</span>
          {notice.undo && (
            <button type="button" className="btn" onClick={notice.undo}>
              Undo
            </button>
          )}
        </div>
      )}
    </div>
  );
}
