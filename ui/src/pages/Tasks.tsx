import { PageHeading } from "../components/PageHeading";
import { useApp } from "../app/context";
import { TasksPage } from "../tasks/TasksPage";
import { useBriefs } from "../tasks/useBriefs";
import { useSync } from "../tasks/useSync";
import { useTasks } from "../tasks/useTasks";
import { useViews } from "../tasks/useViews";

export function Tasks() {
  const { boot } = useApp();
  const store = useTasks(boot.token);
  const views = useViews(boot.token);
  const briefs = useBriefs(boot.token);
  const sync = useSync(boot.token, () => {
    store.retry();
    views.refresh();
  });
  if (store.data && views.views) {
    return (
      <TasksPage store={store} data={store.data} views={views} saved={views.views} sync={sync}
        briefs={briefs} />
    );
  }
  const error = store.error ?? views.error;
  return (
    <>
      <PageHeading title="Tasks" />
      {error ? (
        <div className="alert" role="alert">
          <p>{error}</p>
          <button type="button" className="btn" onClick={() => {
            store.retry();
            views.retry();
          }}>
            Try again
          </button>
        </div>
      ) : (
        <p className="muted" role="status">Loading</p>
      )}
    </>
  );
}
