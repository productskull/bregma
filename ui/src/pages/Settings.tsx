import { useApp } from "../app/context";
import { PageHeading } from "../components/PageHeading";
import { ThemeForm } from "./ThemeForm";

export function Settings() {
  const { boot } = useApp();
  const { workspace, app, problems } = boot;
  return (
    <div className="settings">
      <PageHeading title="Settings" />
      <ThemeForm />
      <h2>Workspace</h2>
      <dl className="kv">
        <dt>Name</dt>
        <dd>{workspace.name}</dd>
        <dt>Path</dt>
        <dd>
          <code>{workspace.path}</code>
        </dd>
        <dt>Folders</dt>
        <dd>
          <ul>
            {workspace.folders.map((folder) => (
              <li key={folder.key}>
                <code>{folder.path}</code> {folder.exists ? "found" : "missing"}
              </li>
            ))}
          </ul>
        </dd>
        <dt>Version</dt>
        <dd>{app.version}</dd>
      </dl>
      {problems.length > 0 && (
        <>
          <h2>Problems</h2>
          {problems.map((problem) => (
            <div key={problem} className="alert">
              <p>{problem}</p>
            </div>
          ))}
        </>
      )}
    </div>
  );
}
