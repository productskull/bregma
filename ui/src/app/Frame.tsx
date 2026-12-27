import { useEffect, useRef, type ReactNode } from "react";
import { NavLink, Route, Routes, useLocation } from "react-router";
import type { Bootstrap } from "../api/types";
import { Icon, type IconName } from "../components/Icon";
import { Mark } from "../components/Mark";
import { Tip } from "../components/Tip";
import { Home } from "../pages/Home";
import { NotFound } from "../pages/NotFound";
import { Settings } from "../pages/Settings";
import { Tasks } from "../pages/Tasks";
import { hasTools } from "../tools/has";
import { ToolLinks } from "../tools/ToolLinks";
import { ToolPage } from "../tools/ToolPage";
import { Tools } from "../tools/Tools";
import { hasWiki } from "../wiki/words";
import { Wiki } from "../wiki/Wiki";
import { useApp } from "./context";
import { useReport } from "./onScreen";
import { useMenu } from "./useMenu";

interface Place {
  to: string;
  label: string;
  icon: IconName;
  only?: (boot: Bootstrap) => boolean;
  under?: () => ReactNode;
}

const PLACES: Place[] = [
  { to: "/", label: "Home", icon: "home" },
  { to: "/tasks", label: "Tasks", icon: "tasks" },
  { to: "/wiki", label: "Wiki", icon: "wiki", only: hasWiki },
  { to: "/tools", label: "Tools", icon: "tools", only: hasTools, under: ToolLinks },
];
const FOOT: Place = { to: "/settings", label: "Settings", icon: "settings" };

/** A place in the menu. Collapsed, its name shows beside the icon on hover and focus. */
function PlaceLink({ to, label, icon, under: Under }: Place) {
  return (
    <div className="nav-group">
      <NavLink to={to} end={to === "/"} className="nav-link">
        <Icon name={icon} />
        <span className="nav-name">{label}</span>
      </NavLink>
      {Under && <Under />}
    </div>
  );
}

/** Puts the focus on the new page's heading after a navigation, not on first load. */
function useFocusOnNavigation() {
  const { pathname } = useLocation();
  const previous = useRef(pathname);
  useEffect(() => {
    if (previous.current === pathname) return;
    previous.current = pathname;
    document.querySelector<HTMLElement>("main h1")?.focus();
  }, [pathname]);
}

/** The pages are new, the server behind them is not: some of them would find nothing. */
function RestartNote() {
  return (
    <div className="alert" role="status">
      <p>
        Bregma was updated, please restart it. Press Ctrl-C in the terminal it runs in, then run{" "}
        <code>bregma open</code> again.
      </p>
    </div>
  );
}

export function Frame() {
  const { boot } = useApp();
  const menu = useMenu();
  useFocusOnNavigation();
  useReport(boot.token);
  return (
    <>
      <div className="accent-line" />
      <a className="skip" href="#main">
        Skip to the page
      </a>
      <header className="sidebar">
        <div className="mark">
          <Mark />
          <span className="mark-name nav-name">{boot.workspace.name}</span>
        </div>
        <nav className="nav" aria-label="Main">
          {PLACES.filter((place) => !place.only || place.only(boot)).map((place) => (
            <PlaceLink key={place.to} {...place} />
          ))}
          <button type="button" className="nav-link nav-fold" onClick={menu.toggle}
            aria-label={menu.shut ? "Open the menu" : "Collapse the menu"}>
            <Icon name={menu.shut ? "expand" : "collapse"} />
            <span className="nav-name">{menu.shut ? "Open the menu" : "Collapse"}</span>
          </button>
          <PlaceLink {...FOOT} />
        </nav>
      </header>
      <div className="column">
        <main id="main" tabIndex={-1}>
          {boot.app.updated !== false && <RestartNote />}
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/tasks" element={<Tasks />} />
            <Route path="/wiki" element={<Wiki tab="feed" />} />
            <Route path="/wiki/pages/*" element={<Wiki tab="pages" />} />
            <Route path="/tools" element={<Tools />} />
            <Route path="/tools/:id" element={<ToolPage />} />
            <Route path="/settings" element={<Settings />} />
            <Route path="/settings/status" element={<Settings tab="status" />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </main>
      </div>
      <Tip />
    </>
  );
}
