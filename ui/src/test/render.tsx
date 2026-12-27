import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { App } from "../app/App";

/** The whole app at one address, once the first load is done. */
export async function renderApp(path = "/") {
  const view = render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
  await screen.findByRole("navigation", { name: "Main" });
  return view;
}
