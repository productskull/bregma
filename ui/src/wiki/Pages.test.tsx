import { fireEvent, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { json, mockServer } from "../test/fixtures";
import { renderApp } from "../test/render";
import { page, serveWiki } from "../test/wiki";

const info = {
  path: page.path,
  title: page.title,
  about: page.about,
  as_of: page.as_of,
  lines: 2,
  hits: [],
};
const glossary = { ...info, path: "glossary.md", title: "Glossary" };

const serve = () =>
  serveWiki({
    "/wiki/pages": () => json({ pages: [info, glossary] }),
    "/wiki/pages?q=mulch": () => json({ pages: [{ ...glossary, hits: ["**Mulch**: cut bark."] }] }),
    "/wiki/page?path=projects%2Forchard.md": () => json(page),
    "/wiki/feed?page=projects%2Forchard.md": () => json({ entries: [], more: false }),
  });

const inMenu = () =>
  within(screen.getByRole("navigation", { name: "Main" })).queryByRole("link", { name: "Wiki" });

describe("Wiki pages", () => {
  it("lists pages by folder and searches them", async () => {
    serve();
    await renderApp("/wiki/pages");
    expect(await screen.findByRole("region", { name: "Projects" })).toBeTruthy();
    expect(screen.getByRole("region", { name: "General" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Orchard" }).getAttribute("href")).toBe(
      "/wiki/pages/projects/orchard.md",
    );
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "mulch" } });
    expect((await screen.findByText("Mulch")).tagName).toBe("STRONG");
    expect(screen.queryByRole("link", { name: "Orchard" })).toBeNull();
  });

  it("shows a page with numbered sources that open the source", async () => {
    serve();
    await renderApp("/wiki/pages/projects/orchard.md");
    expect(await screen.findByRole("heading", { level: 1, name: "Orchard" })).toBeTruthy();
    expect(screen.getByText("As of 09.03.2030")).toBeTruthy();
    expect(screen.getByText("Mulch").tagName).toBe("STRONG");
    expect(inMenu()!.getAttribute("aria-current")).toBe("page");
    const numbers = screen.getAllByRole("button", { name: /^Source / });
    expect(numbers.map((n) => n.textContent)).toEqual(["1", "2", "1"]);
    fireEvent.click(numbers[0]!);
    const panel = within(await screen.findByRole("complementary", { name: "Source" }));
    expect(await panel.findByText("sources/2030/03/spring")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Correct: Mulch: cut bark." }));
    expect(screen.getByRole("dialog").textContent).toContain("projects/orchard.md");
  });

  it("is in the menu only when there is a wiki folder", async () => {
    serve();
    await renderApp("/");
    expect(inMenu()).toBeTruthy();
  });

  it("is not in the menu without one, and a direct visit says how to get it", async () => {
    const fetch = mockServer();
    await renderApp("/wiki/pages");
    expect(inMenu()).toBeNull();
    expect(screen.getByText("bregma setup")).toBeTruthy();
    expect(fetch.mock.calls.some(([url]) => url.startsWith("/api/v1/wiki"))).toBe(false);
  });
});
