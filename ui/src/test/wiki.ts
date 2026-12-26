// Invented garden wiki answers.
import type { WikiEntry, WikiPage, WikiState } from "../api/wiki";
import { bootstrap, json, mockServer } from "./fixtures";

export const wikiBoot = {
  ...bootstrap,
  workspace: {
    ...bootstrap.workspace,
    folders: [...bootstrap.workspace.folders, { key: "wiki", path: "wiki", exists: true }],
  },
};

export const state = (patch: Partial<WikiState> = {}): WikiState => ({
  folder: { path: "wiki", exists: true },
  waiting: [],
  running: null,
  problem: null,
  last: "2030-03-10T09:15:00+01:00",
  needs: 0,
  pages: 2,
  ...patch,
});

export const source = {
  id: "s-1a2b3c4d",
  title: "Spring meeting",
  date: "2030-03-09",
  from: "Robin",
  link: "",
  kind: "document" as const,
  name: "spring.md",
};

const change = {
  id: 1,
  page: "projects/orchard.md",
  section: "Status",
  kind: "replaced" as const,
  old: "Eight trees are planted.",
  new: "Seven trees are planted.",
  quote: "Seven trees stand",
  undone: false,
};

export const entry = (patch: Partial<WikiEntry> = {}): WikiEntry => ({
  id: "20300310T091500-s-1a2b3c4d",
  at: "2030-03-10T09:15:00+01:00",
  state: "done",
  why: "",
  source,
  summary: "One tree was lost.",
  changes: [
    change,
    { ...change, id: 2, kind: "added", old: "", new: "The hedge is cut.", quote: "Hedge done" },
  ],
  not_taken: [{ page: "projects/orchard.md", line: "Nine pots.", why: "The number is not there." }],
  left_out: [{ what: "Talk about lunch", why: "Not lasting." }],
  heard: [{ heard: "mulsh", meant: "mulch" }],
  conflicts: [{ page: "projects/orchard.md", text: "Two days are named.", settled: false }],
  places: [
    {
      name: "Seed list",
      link: "not a web address",
      answers: "What is in stock",
      in_charge_of: "Seeds",
      state: "suggested",
    },
  ],
  seconds: 41,
  ...patch,
});

export const page: WikiPage = {
  path: "projects/orchard.md",
  title: "Orchard",
  about: "The fruit trees behind the shed.",
  as_of: "2030-03-09",
  sections: [
    {
      title: "Status",
      lines: [
        { text: "Seven trees are planted.", sources: ["s-1a2b3c4d"] },
        { text: "**Mulch**: cut bark.", sources: ["s-99aabbcc", "s-1a2b3c4d"] },
      ],
    },
  ],
  sources: {
    "s-1a2b3c4d": source,
    "s-99aabbcc": { ...source, id: "s-99aabbcc", title: "Autumn notes" },
  },
};

type Handlers = Parameters<typeof mockServer>[0];

export const serveWiki = (handlers: Handlers = {}) =>
  mockServer({
    "/bootstrap": () => json(wikiBoot),
    "/wiki": () => json(state()),
    "/wiki/feed": () => json({ entries: [entry()], more: false }),
    "/wiki/source?id=s-1a2b3c4d": () =>
      json({ source, folder: "sources/2030/03/spring", text: "Seven trees stand <b>here</b>" }),
    ...handlers,
  });

/** The JSON bodies sent to one address. */
export const sent = (fetch: ReturnType<typeof mockServer>, address: string) =>
  fetch.mock.calls
    .filter(([url, init]) => url === `/api/v1${address}` && init?.method === "POST")
    .map(([, init]) => JSON.parse(String(init!.body)));
