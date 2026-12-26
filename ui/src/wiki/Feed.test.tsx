import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { failure, json } from "../test/fixtures";
import { renderApp } from "../test/render";
import { entry, sent, serveWiki, state } from "../test/wiki";

const ID = "20300310T091500-s-1a2b3c4d";
const button = (name: string) => screen.getByRole("button", { name });
const click = (name: string) => fireEvent.click(button(name));
const loaded = () => screen.findByRole("article", { name: "Spring meeting" });

describe("Wiki feed", () => {
  it("shows an entry with every part", async () => {
    serveWiki();
    await renderApp("/wiki");
    const article = within(await loaded());
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(article.getByText("From Robin, dated 09.03.2030, processed 10.03.2030")).toBeTruthy();
    expect(article.getByText("One tree was lost.")).toBeTruthy();
    expect(article.getAllByRole("link", { name: "projects/orchard.md" })[0]).toBeTruthy();
    expect(article.getByText("Eight trees are planted.").closest("del")).toBeTruthy();
    expect(article.getByText("Seven trees stand")).toBeTruthy();
    expect(article.getByText("Two days are named.")).toBeTruthy();
    expect(article.getByText("Seed list")).toBeTruthy();
    expect(article.getByText("not a web address").closest("a")).toBeNull();
    expect(article.getByText("The number is not there.")).toBeTruthy();
    expect(article.getByText('"mulsh" read as "mulch"')).toBeTruthy();
    expect(article.getByText("Left out (1)").closest("details")!.open).toBe(false);
  });

  it("filters to what needs the person", async () => {
    const fetch = serveWiki({ "/wiki/feed?needs=1": () => json({ entries: [], more: false }) });
    await renderApp("/wiki");
    await loaded();
    click("Needs you");
    expect(await screen.findByText("Nothing needs you.")).toBeTruthy();
    expect(button("Needs you").getAttribute("aria-pressed")).toBe("true");
    expect(fetch.mock.calls.some(([url]) => url === "/api/v1/wiki/feed?needs=1")).toBe(true);
  });

  it("loads older entries", async () => {
    serveWiki({
      "/wiki/feed": () => json({ entries: [entry()], more: true }),
      [`/wiki/feed?before=${ID}`]: () =>
        json({ entries: [entry({ id: "old", source: { ...entry().source, title: "Older" } })], more: false }),
    });
    await renderApp("/wiki");
    await loaded();
    click("Show older");
    expect(await screen.findByRole("article", { name: "Older" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Show older" })).toBeNull();
  });

  it("undoes one change and keeps it, marked", async () => {
    const after = entry();
    after.changes = [{ ...after.changes[0]!, undone: true }, after.changes[1]!];
    const fetch = serveWiki({ [`/wiki/feed/${ID}/undo`]: () => json(after) });
    await renderApp("/wiki");
    await loaded();
    click("Undo: Seven trees are planted.");
    expect(await screen.findByText("Undone")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Undo: Seven trees are planted." })).toBeNull();
    expect(screen.getByText("Seven trees are planted.")).toBeTruthy();
    expect(button("Undo: The hedge is cut.")).toBeTruthy();
    expect(sent(fetch, `/wiki/feed/${ID}/undo`)).toEqual([{ change: 1 }]);
    expect(document.activeElement?.className).toContain("change");
  });

  it("undoes all of an entry", async () => {
    const after = entry();
    after.changes = after.changes.map((c) => ({ ...c, undone: true }));
    const fetch = serveWiki({ [`/wiki/feed/${ID}/undo`]: () => json(after) });
    await renderApp("/wiki");
    await loaded();
    click("Undo all: Spring meeting");
    await waitFor(() => expect(screen.getAllByText("Undone")).toHaveLength(2));
    expect(screen.queryByRole("button", { name: /^Undo/ })).toBeNull();
    expect(sent(fetch, `/wiki/feed/${ID}/undo`)).toEqual([{ change: null }]);
  });

  it("shows why an undo did not work, beside the change", async () => {
    serveWiki({ [`/wiki/feed/${ID}/undo`]: () => failure(409, "gone", "Neither line is there.") });
    await renderApp("/wiki");
    await loaded();
    click("Undo: The hedge is cut.");
    const error = await screen.findByRole("alert");
    expect(error.textContent).toBe("Neither line is there.");
    expect(error.closest("li")!.textContent).toContain("The hedge is cut.");
  });

  it("sends a correction with its page and line", async () => {
    const fetch = serveWiki({ "/wiki/correct": () => json(state()) });
    await renderApp("/wiki");
    await loaded();
    click("Correct change: Seven trees are planted.");
    fireEvent.change(screen.getByLabelText("What is right"), { target: { value: "Six." } });
    click("Send");
    expect(await screen.findByText(/Correction sent/)).toBeTruthy();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(sent(fetch, "/wiki/correct")).toEqual([
      { text: "Six.", page: "projects/orchard.md", line: "Seven trees are planted." },
    ]);
  });

  it("adds a pasted text and shows a refusal in the dialog", async () => {
    let tries = 0;
    const fetch = serveWiki({
      "/wiki/add": () =>
        ++tries === 1
          ? failure(400, "too_long", "Too long.")
          : json(state({ waiting: [{ name: "beans.md", failed: false }] })),
    });
    await renderApp("/wiki");
    await loaded();
    click("Add");
    const text = screen.getByLabelText("Text");
    expect(document.activeElement).toBe(text);
    fireEvent.change(text, { target: { value: "Beans are sown." } });
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Beans" } });
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Add" }));
    expect(await screen.findByText("Too long.")).toBeTruthy();
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Add" }));
    expect(await screen.findByText("beans.md")).toBeTruthy();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(sent(fetch, "/wiki/add")[1]).toEqual({
      text: "Beans are sown.", title: "Beans", from: "", date: "", link: "",
    });
  });

  it("follows a run and keeps what is typed", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const running = { name: "spring.md", done: 0, total: 2, since: "2030-03-10T09:15:00+01:00" };
    let now = state({ running });
    const fetch = serveWiki({ "/wiki": () => json(now) });
    const feeds = () => fetch.mock.calls.filter(([url]) => url === "/api/v1/wiki/feed").length;
    await renderApp("/wiki");
    await loaded();
    expect(await screen.findByText(/Processing spring.md, 2 left/)).toBeTruthy();
    expect(button("Process now").getAttribute("aria-disabled")).toBe("true");
    click("Add");
    fireEvent.change(screen.getByLabelText("Text"), { target: { value: "Half a thought" } });
    const before = feeds();
    now = state({ running: { ...running, done: 1 } });
    await act(() => vi.advanceTimersByTimeAsync(2100));
    await waitFor(() => expect(feeds()).toBeGreaterThan(before));
    expect(screen.getByText(/1 left/)).toBeTruthy();
    const after = feeds();
    now = state({ last: "2030-03-10T09:20:00+01:00" });
    await act(() => vi.advanceTimersByTimeAsync(2100));
    await waitFor(() => expect(feeds()).toBeGreaterThan(after));
    expect(screen.queryByText(/Processing/)).toBeNull();
    expect((screen.getByLabelText("Text") as HTMLTextAreaElement).value).toBe("Half a thought");
    expect(document.activeElement).toBe(screen.getByLabelText("Text"));
  });

  it("accepts and dismisses a place, and settles a conflict", async () => {
    const answered = entry();
    answered.places = [{ ...answered.places[0]!, state: "accepted" }];
    const settled = { ...answered, conflicts: [{ ...answered.conflicts[0]!, settled: true }] };
    const fetch = serveWiki({
      [`/wiki/feed/${ID}/place`]: () => json(answered),
      [`/wiki/feed/${ID}/settle`]: () => json(settled),
    });
    await renderApp("/wiki");
    await loaded();
    click("Accept: Seed list");
    expect(await screen.findByText("Accepted")).toBeTruthy();
    click("Settle: Two days are named.");
    expect(await screen.findByText("Settled")).toBeTruthy();
    expect(sent(fetch, `/wiki/feed/${ID}/place`)).toEqual([{ place: 0, take: true }]);
    expect(sent(fetch, `/wiki/feed/${ID}/settle`)).toEqual([{ conflict: 0 }]);
  });

  it("asks about lines that are no longer in the document", async () => {
    const lines = ["Seven trees are planted.", "The hedge is cut."];
    const open = lines.map((line) => ({
      page: "projects/orchard.md", line, quote: "", state: "open" as const,
    }));
    const kept = [{ ...open[0]!, state: "kept" as const }, open[1]!];
    const out = [kept[0]!, { ...open[1]!, state: "out" as const }];
    let answers = 0;
    const fetch = serveWiki({
      "/wiki/feed": () => json({ entries: [entry({ gone: open })], more: false }),
      [`/wiki/feed/${ID}/gone`]: () => json(entry({ gone: ++answers === 1 ? kept : out })),
    });
    await renderApp("/wiki");
    await loaded();
    expect(screen.getByRole("heading", { name: "No longer in the document" })).toBeTruthy();
    click("Keep: Seven trees are planted.");
    expect(await screen.findByText("Kept")).toBeTruthy();
    expect(document.activeElement?.tagName).toBe("LI");
    click("Take out: The hedge is cut.");
    expect(await screen.findByText("Taken out")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /^(Keep|Take out):/ })).toBeNull();
    expect(sent(fetch, `/wiki/feed/${ID}/gone`)).toEqual([
      { gone: 0, keep: true },
      { gone: 1, keep: false },
    ]);
  });

  it("dismisses a place", async () => {
    const answered = entry();
    answered.places = [{ ...answered.places[0]!, state: "dismissed" }];
    const fetch = serveWiki({ [`/wiki/feed/${ID}/place`]: () => json(answered) });
    await renderApp("/wiki");
    await loaded();
    click("Dismiss: Seed list");
    expect(await screen.findByText("Dismissed")).toBeTruthy();
    expect(sent(fetch, `/wiki/feed/${ID}/place`)).toEqual([{ place: 0, take: false }]);
  });

  it("offers to try a failed source again", async () => {
    const failed = entry({ state: "failed", why: "It could not be read.", changes: [] });
    const fetch = serveWiki({
      "/wiki/feed": () => json({ entries: [failed], more: false }),
      [`/wiki/feed/${ID}/again`]: () => json(state()),
    });
    await renderApp("/wiki");
    await loaded();
    expect(screen.getByText("Failed. It could not be read.")).toBeTruthy();
    click("Try again: Spring meeting");
    await waitFor(() => expect(sent(fetch, `/wiki/feed/${ID}/again`)).toEqual([{}]));
  });

  it("opens the source as plain text and gives the focus back", async () => {
    serveWiki();
    await renderApp("/wiki");
    await loaded();
    button("Spring meeting").focus();
    click("Spring meeting");
    expect(await screen.findByText("Seven trees stand <b>here</b>")).toBeTruthy();
    click("Close the source");
    expect(document.activeElement).toBe(button("Spring meeting"));
  });

  it("shows the run's problem", async () => {
    serveWiki({
      "/wiki": () =>
        json(state({ problem: { message: "Claude Code is not signed in.", at: "2030-03-10T09:15:00+01:00" } })),
    });
    await renderApp("/wiki");
    expect(await screen.findByText(/Claude Code is not signed in/)).toBeTruthy();
  });
});
