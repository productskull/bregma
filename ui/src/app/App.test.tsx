import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { bootstrap, failure, json, mockServer } from "../test/fixtures";
import { renderApp } from "../test/render";
import { App } from "./App";

const start = () =>
  render(
    <MemoryRouter>
      <App />
    </MemoryRouter>,
  );

describe("app frame", () => {
  it("titles the page and marks the current place", async () => {
    mockServer();
    await renderApp("/");
    await waitFor(() => expect(document.title).toBe("Home · Garden"));
    expect(screen.getByRole("link", { name: "Home" }).getAttribute("aria-current")).toBe("page");
    expect(document.activeElement).toBe(document.body);
    expect(screen.getByRole("link", { name: "Skip to the page" })).toBeTruthy();
  });

  it("moves focus to the heading on navigation", async () => {
    mockServer();
    await renderApp("/");
    fireEvent.click(screen.getByRole("link", { name: "Settings" }));
    const heading = screen.getByRole("heading", { level: 1, name: "Settings" });
    await waitFor(() => expect(document.activeElement).toBe(heading));
    expect(document.title).toBe("Settings · Garden");
  });

  it("collapses the menu, keeps the names and remembers it", async () => {
    mockServer();
    const first = await renderApp("/");
    expect(document.documentElement.dataset.menu).toBe("open");
    fireEvent.click(screen.getByRole("button", { name: "Collapse the menu" }));
    expect(document.documentElement.dataset.menu).toBe("shut");
    const menu = screen.getByRole("navigation", { name: "Main" });
    expect(within(menu).getByRole("link", { name: "Tasks" })).toBeTruthy();
    first.unmount();
    await renderApp("/");
    fireEvent.click(screen.getByRole("button", { name: "Open the menu" }));
    expect(document.documentElement.dataset.menu).toBe("open");
  });

  it("has an icon for every place in the menu", async () => {
    mockServer();
    await renderApp("/");
    const links = within(screen.getByRole("navigation", { name: "Main" })).getAllByRole("link");
    expect(links.length).toBeGreaterThan(2);
    for (const link of links) expect(link.querySelector("svg.icon")).toBeTruthy();
  });

  it("has a page for an unknown address", async () => {
    mockServer();
    await renderApp("/nowhere");
    expect(screen.getByRole("heading", { name: "Page not found" })).toBeTruthy();
    await waitFor(() => expect(document.title).toBe("Page not found · Garden"));
  });

  it("asks for a restart when the server is older than the code, on every page", async () => {
    mockServer({ "/bootstrap": () => json({ ...bootstrap, app: { version: "1.2.3", updated: true } }) });
    await renderApp("/");
    expect(screen.getByText(/Bregma was updated, please restart it/)).toBeTruthy();
    fireEvent.click(screen.getByRole("link", { name: "Settings" }));
    expect(screen.getByText(/Bregma was updated, please restart it/)).toBeTruthy();
  });

  it("asks for a restart when the server is too old to know", async () => {
    mockServer({ "/bootstrap": () => json({ ...bootstrap, app: { version: "0.6.0" } }) });
    await renderApp("/");
    expect(screen.getByText(/Bregma was updated, please restart it/)).toBeTruthy();
  });

  it("says nothing about a restart otherwise", async () => {
    mockServer();
    await renderApp("/");
    expect(screen.queryByText(/Bregma was updated/)).toBeNull();
  });

  it("turns into the signed-out view on a 401 from any call", async () => {
    mockServer({ "/tasks/summary": () => failure(401, "signed_out", "Sign in.") });
    start();
    expect(await screen.findByRole("heading", { name: "Signed out" })).toBeTruthy();
    expect(screen.getByText("bregma open")).toBeTruthy();
    expect(screen.queryByRole("navigation")).toBeNull();
  });

  it("offers to try again when the first load fails", async () => {
    let down = true;
    const fetch = mockServer();
    const answer = fetch.getMockImplementation()!;
    fetch.mockImplementation(async (url, init) =>
      down ? failure(500, "failed", "Broke.") : answer(url, init),
    );
    start();
    expect((await screen.findByRole("alert")).textContent).toContain("Broke.");
    down = false;
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("navigation", { name: "Main" })).toBeTruthy();
  });
});
