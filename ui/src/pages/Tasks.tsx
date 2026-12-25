import { useApp } from "../app/context";
import { PageHeading } from "../components/PageHeading";

export function Tasks() {
  const { boot } = useApp();
  const path = boot.workspace.folders.find((folder) => folder.key === "tasks")?.path ?? "tasks";
  return (
    <>
      <PageHeading title="Tasks" />
      <p className="empty">
        Tasks are not built yet. For now they stay in the files in <code>{path}</code>.
      </p>
    </>
  );
}
