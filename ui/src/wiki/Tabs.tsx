import { NavLink } from "react-router";

export const Tabs = () => (
  <nav className="tabs" aria-label="Wiki">
    <NavLink to="/wiki" end>
      Feed
    </NavLink>
    <NavLink to="/wiki/pages">Pages</NavLink>
  </nav>
);
