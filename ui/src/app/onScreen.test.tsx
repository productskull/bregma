import { act, fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it } from "vitest";
import type { OnScreen } from "../api/now";
import { json } from "../test/fixtures";
import { gardenServer, openTasks } from "../test/tasks";

function listen() {
  const said: OnScreen[] = [];
  gardenServer(undefined, {
    note: "Ask Robin",
    handlers: {
      "/now": (init) => {
        said.push(JSON.parse(String(init.body)));
        return json({ ok: true });
      },
    },
  });
  return said;
}

const LATER = { timeout: 3000 };

it("says which view is shown, with its tasks in their order, and which one is open", async () => {
  const said = listen();
  await openTasks("/tasks?view=house&task=order-seeds.md");
  await waitFor(() => expect(said.at(-1)?.tasks?.open).toBe("order-seeds.md"), LATER);
  const last = said.at(-1)!;
  expect(last.address).toBe("/tasks?view=house&task=order-seeds.md");
  expect(last.heading).toBe("Tasks");
  expect(last.tasks).toMatchObject({
    view: "House",
    layout: "list",
    filters: { project: ["house"] },
    shown: ["fix-gate.md", "order-seeds.md"],
    total: 2,
  });
});

it("has the names as they are seen: by group, and without a folded one", async () => {
  const said = listen();
  await openTasks("/tasks?view=all");
  const seen = () => [...document.querySelectorAll<HTMLElement>("[data-task]")].map((row) => row.dataset.task);
  await waitFor(() => expect(said.at(-1)?.tasks?.shown).toEqual(seen()), LATER);
  expect(said.at(-1)!.tasks!.shown[0]).toBe("prune-apples.md");
  fireEvent.click(screen.getByRole("button", { name: /^Critical/ }));
  await waitFor(() => expect(said.at(-1)?.tasks?.shown).not.toContain("prune-apples.md"), LATER);
  expect(said.at(-1)!.tasks!.total).toBe(4);
});

it("says that a note is being edited, and never what is typed", async () => {
  const said = listen();
  await openTasks("/tasks?view=house&task=order-seeds.md");
  fireEvent.click(await screen.findByRole("button", { name: "Edit note" }));
  fireEvent.change(screen.getByLabelText("Note text"), { target: { value: "Secret plan" } });
  await waitFor(() => expect(said.at(-1)?.editing).toBe(true), LATER);
  expect(JSON.stringify(said)).not.toContain("Secret");
  fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
  await waitFor(() => expect(said.at(-1)?.editing).toBe(false), LATER);
});

it("forgets the tasks on another page and says goodbye", async () => {
  const said = listen();
  await openTasks("/tasks?view=house");
  await waitFor(() => expect(said.at(-1)?.tasks?.view).toBe("House"), LATER);
  fireEvent.click(screen.getByRole("link", { name: "Settings" }));
  await waitFor(() => expect(said.at(-1)).toMatchObject({ address: "/settings", tasks: null }), LATER);
  act(() => void window.dispatchEvent(new Event("pagehide")));
  expect(said.at(-1)?.closed).toBe(true);
});
