// One line: search, filters, grouping, sort, layout, the fields shown. And "Changed".
import type { RefObject } from "react";
import type { Filters, Group, Lanes, ShowField, Sort, Task, View } from "../api/taskTypes";
import { Icon } from "../components/Icon";
import { IconButton } from "../components/IconButton";
import { Popover } from "../components/Popover";
import { FILTER_NAMES, FilterPicker, valueName, type FieldKey } from "./FilterPicker";
import { NameForm } from "./ViewChips";

const GROUPS: [Group, string][] = [
  ["priority", "Priority"], ["status", "Status"], ["project", "Project"],
  ["person", "Person"], ["tag", "Tag"], ["due", "Date"], ["none", "None"],
];
const LANES: [Lanes, string][] = [
  ["priority", "Priority"], ["project", "Project"], ["person", "Person"], ["tag", "Tag"],
  ["none", "None"],
];
const SORTS: [Sort, string][] = [
  ["order", "My order"], ["due", "Date"], ["title", "Title"], ["newest", "Newest"],
];
const SHOWN: [ShowField, string][] = [
  ["status", "Status"], ["priority", "Priority"], ["due", "Date"], ["project", "Project"],
  ["person", "Person"], ["waiting_on", "Waiting on"], ["tag", "Tags"], ["checks", "Checkboxes"],
];

interface Props {
  screen: View;
  tasks: Task[];
  changed: boolean;
  full: boolean;
  searchRef: RefObject<HTMLInputElement | null>;
  onScreen: (screen: View, replace?: boolean) => void;
  onSave: () => void;
  onSaveAs: (name: string) => void;
  onReset: () => void;
}

export function FilterLine(props: Props) {
  const { screen, tasks, onScreen } = props;
  const { filters } = screen;
  const triage = filters.focus === "triage";
  const board = screen.layout === "board" && !triage;
  const filter = (patch: Partial<Filters>) =>
    onScreen({ ...screen, filters: { ...filters, ...patch } });
  const used = (Object.keys(FILTER_NAMES) as FieldKey[]).filter((field) =>
    field === "focus" ? filters.focus !== null : filters[field].length > 0,
  );
  const words = (field: FieldKey) => {
    const values: string[] = field === "focus" ? [filters.focus!] : filters[field];
    return `${FILTER_NAMES[field]}: ${values.map((v) => valueName(field, v)).join(", ")}`;
  };

  return (
    <div className="filter-area">
      <div className="filter-line">
        <input type="search" className="search" ref={props.searchRef} aria-label="Search"
          placeholder="Search" maxLength={200} value={filters.text}
          onChange={(e) =>
            onScreen({ ...screen, filters: { ...filters, text: e.target.value } }, true)
          } />
        <Popover icon="filter" name="Add a filter">
          {() => <FilterPicker filters={filters} tasks={tasks} onChange={filter} />}
        </Popover>
        {used.map((field) => (
          <span key={field} className="filter-chip">
            <Popover label={words(field)} className="filter-words">
              {() => (
                <FilterPicker filters={filters} tasks={tasks} start={field} onChange={filter} />
              )}
            </Popover>
            <IconButton icon="close" label={`Remove filter ${words(field)}`} bare
              onClick={() => filter(field === "focus" ? { focus: null } : { [field]: [] })} />
          </span>
        ))}
        <span className="filter-end">
          <label className="pick" data-tip={board ? "Lanes" : "Group"}>
            <Icon name="group" />
            <select aria-label={board ? "Lanes" : "Group"} value={board ? screen.lanes : screen.group}
              onChange={(e) =>
                onScreen(
                  board
                    ? { ...screen, lanes: e.target.value as Lanes }
                    : { ...screen, group: e.target.value as Group },
                )
              }>
              {(board ? LANES : GROUPS).map(([value, label]) => (
                <option key={value} value={value}>{label}</option>
              ))}
            </select>
          </label>
          <label className="pick" data-tip="Sort">
            <Icon name="sort" />
            <select aria-label="Sort" value={screen.sort}
              onChange={(e) => onScreen({ ...screen, sort: e.target.value as Sort })}>
              {SORTS.map(([value, label]) => (
                <option key={value} value={value}>{label}</option>
              ))}
            </select>
          </label>
          {!triage && (
            <span className="switch" role="group" aria-label="Layout">
              {(["list", "board"] as const).map((layout) => (
                <IconButton key={layout} icon={layout} label={layout === "list" ? "List" : "Board"} bare
                  aria-pressed={screen.layout === layout}
                  onClick={() => onScreen({ ...screen, layout })} />
              ))}
            </span>
          )}
          <Popover icon="fields" name="Fields on a task">
            {() => (
              <fieldset className="choices">
                <legend>Fields on a task</legend>
                {SHOWN.map(([value, label]) => (
                  <label key={value} className="choice">
                    <input type="checkbox" checked={screen.show.includes(value)}
                      onChange={(e) =>
                        onScreen({
                          ...screen,
                          show: e.target.checked
                            ? [...screen.show, value]
                            : screen.show.filter((other) => other !== value),
                        })
                      } />
                    {label}
                  </label>
                ))}
              </fieldset>
            )}
          </Popover>
        </span>
      </div>
      {props.changed && (
        <div className="changed">
          <span>Changed:</span>
          <button type="button" className="link" onClick={props.onSave}>Save</button>
          {!props.full && (
            <Popover label="Save as new" className="link">
              {(close) => (
                <div className="menu">
                  <NameForm action="Save view"
                    onName={(name) => {
                      close();
                      props.onSaveAs(name);
                    }} />
                </div>
              )}
            </Popover>
          )}
          <button type="button" className="link" onClick={props.onReset}>Reset</button>
        </div>
      )}
    </div>
  );
}
