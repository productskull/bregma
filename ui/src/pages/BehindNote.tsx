import { getSetup } from "../api/update";
import { useRefresh } from "../hooks/useRefresh";

/** One quiet line when this Bregma brings newer skills than the workspace has. */
export function BehindNote() {
  const { data } = useRefresh(getSetup);
  if (!data?.behind) return null;
  return (
    <p className="note">
      Newer skills and templates are ready. Run in a terminal: <code>{data.command}</code>
    </p>
  );
}
