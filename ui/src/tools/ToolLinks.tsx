import { NavLink } from "react-router";
import { useTools } from "./useTools";

/** Under Tools in the menu: the tools with a page of their own. The others are on Home and in the list. */
export function ToolLinks() {
  const { state } = useTools();
  const paged = state?.tools.filter((tool) => tool.page) ?? [];
  if (paged.length === 0) return null;
  return (
    <div className="nav-sub" role="group" aria-label="Tools with a page">
      <span className="nav-title" aria-hidden="true">Tools</span>
      {paged.map((tool) => (
        <NavLink key={tool.id} to={`/tools/${tool.id}`} className="nav-link">
          {tool.name}
        </NavLink>
      ))}
    </div>
  );
}
