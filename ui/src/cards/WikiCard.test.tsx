import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { json, mockServer } from "../test/fixtures";
import { renderApp } from "../test/render";
import { serveWiki, state } from "../test/wiki";

describe("Wiki card", () => {
  it("shows what waits, what needs the person and the last run", async () => {
    serveWiki({
      "/wiki": () => json(state({ waiting: [{ name: "a.md", failed: false }], needs: 2 })),
    });
    await renderApp("/");
    const card = within(await screen.findByRole("region", { name: "Wiki" }));
    expect(await card.findByText("1 waiting")).toBeTruthy();
    expect(card.getByRole("link", { name: "2 need you" }).getAttribute("href")).toBe("/wiki?needs=1");
    expect(card.getByText("Last run 10.03.2030")).toBeTruthy();
  });

  it("is not there without a wiki, and asks nothing", async () => {
    const fetch = mockServer();
    await renderApp("/");
    await screen.findByRole("list", { name: "When open tasks come up" });
    expect(screen.queryByRole("region", { name: "Wiki" })).toBeNull();
    expect(fetch.mock.calls.some(([url]) => url === "/api/v1/wiki")).toBe(false);
  });
});
