"""What /api/v1 answers about the workspace, and with which handler."""

from collections.abc import Callable

from starlette.routing import Route

from . import (
    briefs_api,
    status_api,
    sync_api,
    tasks_api,
    tools_api,
    update_api,
    week_api,
    wiki_api,
)


def workspace(signed_in: Callable) -> list[Route]:
    """`signed_in(handler, write)` puts the checks of the session in front."""

    def read(path: str, handler: Callable) -> Route:
        return Route(f"/api/v1{path}", signed_in(handler))

    def write(method: str, path: str, handler: Callable) -> Route:
        return Route(f"/api/v1{path}", signed_in(handler, write=True), methods=[method])

    return [
        read("/tasks/summary", tasks_api.tasks_summary),
        read("/tasks", tasks_api.task_list),
        write("POST", "/tasks", tasks_api.task_create),
        write("PUT", "/tasks/order", tasks_api.order_put),
        read("/tasks/{name}", tasks_api.task_get),
        write("PATCH", "/tasks/{name}", tasks_api.task_change),
        write("POST", "/tasks/{name}/check", tasks_api.task_check),
        write("POST", "/undo/{id}", tasks_api.undo),
        read("/views", tasks_api.views_get),
        write("PUT", "/views", tasks_api.views_put),
        read("/briefs", briefs_api.state),
        write("POST", "/briefs/today", briefs_api.today),
        read("/briefs/{name}", briefs_api.one),
        write("POST", "/briefs/{name}", briefs_api.make),
        read("/week", week_api.state),
        write("POST", "/week/check", week_api.check),
        read("/status", status_api.state),
        read("/setup", update_api.setup_state),
        write("POST", "/update/check", update_api.check),
        read("/sync", sync_api.state),
        write("POST", "/sync", sync_api.start),
        write("POST", "/sync/answers", sync_api.answer),
        read("/wiki", wiki_api.state),
        write("POST", "/wiki/run", wiki_api.run),
        write("POST", "/wiki/add", wiki_api.add),
        write("POST", "/wiki/correct", wiki_api.correct),
        read("/wiki/feed", wiki_api.entries),
        write("POST", "/wiki/feed/{id}/undo", wiki_api.undo),
        write("POST", "/wiki/feed/{id}/settle", wiki_api.settle),
        write("POST", "/wiki/feed/{id}/place", wiki_api.take_place),
        write("POST", "/wiki/feed/{id}/gone", wiki_api.gone),
        write("POST", "/wiki/feed/{id}/again", wiki_api.again),
        read("/wiki/pages", wiki_api.pages),
        read("/wiki/page", wiki_api.page),
        read("/wiki/source", wiki_api.source),
        read("/tools", tools_api.state),
        read("/tools/{id}/data", tools_api.data),
        write("POST", "/tools/{id}/run", tools_api.run),
        write("POST", "/tools/{id}/allow", tools_api.allow),
    ]
