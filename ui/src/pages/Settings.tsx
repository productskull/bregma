import { NavLink } from "react-router";
import { useApp } from "../app/context";
import { PageHeading } from "../components/PageHeading";
import { StatusPage } from "../status/StatusPage";
import { ThemeForm } from "./ThemeForm";
import { UpdateCheck } from "./UpdateCheck";

export function Settings({ tab = "look" }: { tab?: "look" | "status" }) {
  return (
    <div className="settings">
      <PageHeading title="Settings" />
      <nav className="tabs" aria-label="Settings">
        <NavLink to="/settings" end>
          Look
        </NavLink>
        <NavLink to="/settings/status">Status</NavLink>
      </nav>
      {tab === "status" ? <StatusPage /> : <Look />}
    </div>
  );
}

function Look() {
  const { boot } = useApp();
  const { workspace, problems } = boot;
  return (
    <>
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
        <dd>
          <UpdateCheck />
        </dd>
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
    </>
  );
}
