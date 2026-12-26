// What the page of a tool gets as `bregma`. The page has no address and no sign-in: it can only ask the
// page around it, and that answers for this one tool (see tools/ToolPage.tsx).
import { createRoot, type Root } from "react-dom/client";
import type { CardData } from "../api/tools";
import { CardView } from "../components/CardView";
import "../styles/tokens.css";
import "../styles/base.css";
import "../styles/components.css";
import "../styles/tasks.css";
import "../styles/tools.css";
import "./kit.css";

type Answer = { bregma: 1; id: number; ok: boolean; answer: unknown };
type News = { bregma: 1; event: "changed" };

const waiting = new Map<number, { resolve: (value: unknown) => void; reject: (error: Error) => void }>();
const listeners = new Set<() => void>();
const roots = new Map<Element, Root>();
let last = 0;

const tell = (message: object) => parent.postMessage({ bregma: 1, ...message }, "*");

const ask = (what: string, inputs?: Record<string, unknown>) =>
  new Promise<unknown>((resolve, reject) => {
    waiting.set(++last, { resolve, reject });
    tell({ id: last, ask: what, inputs });
  });

addEventListener("message", (event: MessageEvent<Answer | News>) => {
  if (event.source !== parent || event.data?.bregma !== 1) return;
  if ("event" in event.data) return listeners.forEach((listener) => listener());
  const { id, ok, answer } = event.data;
  const one = waiting.get(id);
  waiting.delete(id);
  if (ok) one?.resolve(answer);
  else one?.reject(new Error(String(answer)));
});

const show = (element: Element, card: CardData, title = true) => {
  if (!roots.has(element)) roots.set(element, createRoot(element));
  roots.get(element)!.render(
    <section className="card is-short tool">
      {title && <h2 className="card-title">{card.title}</h2>}
      <CardView card={card} />
    </section>,
  );
};

const bregma = {
  /** The last card of this tool, or null. */
  last: () => ask("last"),
  /** Runs this tool and gives its new card. Fails with what the tool said. */
  run: (inputs: Record<string, unknown> = {}) => ask("run", inputs),
  /** What the tool wrote into data/page.json, or null. */
  data: () => ask("data"),
  /** Calls back when there is a new result. */
  onChange: (listener: () => void) => void listeners.add(listener),
  /** Draws a card the way Home does. */
  show,
};
Object.assign(window, { bregma });

addEventListener("DOMContentLoaded", () => {
  const still = document.getElementById("still-card");
  if (still) return show(document.getElementById("still")!, JSON.parse(still.textContent!) as CardData);
  new ResizeObserver(() => tell({ height: document.documentElement.scrollHeight })).observe(document.body);
});
