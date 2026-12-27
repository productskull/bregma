// The one place for icons. docs/UI.md says when to use one and how a new one is drawn.

/** Each is one line drawn on a 24 grid. Colour, thickness and corners come from `.icon` in components.css. */
export const ICONS = {
  home: "M4 11 12 4l8 7v9h-6v-6h-4v6H4z",
  tasks: "M4 4h16v16H4zM8 12l3 3 5-6",
  wiki: "M12 6 9 4H3v14h6l3 2 3-2h6V4h-6zM12 6v13",
  tools: "M3 8h18v12H3zM8 8V4h8v4M3 13h6M15 13h6M9 11h6v4H9z",
  settings: "M10.1 5.3L10.4 2.5L13.6 2.5L13.9 5.3L15.5 5.9L17.5 4.2L19.8 6.5L18.1 8.5L18.7 10.1L21.5 10.4L21.5 13.6L18.7 13.9L18.1 15.5L19.8 17.5L17.5 19.8L15.5 18.1L13.9 18.7L13.6 21.5L10.4 21.5L10.1 18.7L8.5 18.1L6.5 19.8L4.2 17.5L5.9 15.5L5.3 13.9L2.5 13.6L2.5 10.4L5.3 10.1L5.9 8.5L4.2 6.5L6.5 4.2L8.5 5.9ZM9.2 12a2.8 2.8 0 1 0 5.6 0a2.8 2.8 0 1 0-5.6 0z",
  collapse: "M3 4h18v16H3zM9 4v16M16.5 9.5 14 12l2.5 2.5",
  expand: "M3 4h18v16H3zM9 4v16M14 9.5l2.5 2.5-2.5 2.5",
  sync: "M19.5 10A8 8 0 0 0 5.6 7.2L4 9M4 4v5h5M4.5 14a8 8 0 0 0 13.9 2.8L20 15M20 20v-5h-5",
  close: "m6 6 12 12M18 6 6 18",
  filter: "M3 5h18l-7 8v5l-4 2v-7z",
  sort: "M7 5v14M3.5 15.5 7 19l3.5-3.5M14 6h7M14 12h5M14 18h2.5",
  group: "M4 4h16v6H4zM4 14h16v6H4z",
  list: "M9 6h11M9 12h11M9 18h11M4 6h.5M4 12h.5M4 18h.5",
  board: "M3.5 4H8v16H3.5zM10 4h4.5v10H10zM16.5 4H21v13h-4.5z",
  fields: "M2 12c3-5 6.5-7 10-7s7 2 10 7c-3 5-6.5 7-10 7s-7-2-10-7zM9 12a3 3 0 1 0 6 0a3 3 0 1 0-6 0z",
  done: "m5 12.5 4.5 4.5L19 7",
  more: "M5 12h.5M11.75 12h.5M18.5 12h.5",
  add: "M12 5v14M5 12h14",
};

export type IconName = keyof typeof ICONS;

/** Only the picture. What it means has to be said by the control around it, see IconButton. */
export function Icon({ name }: { name: IconName }) {
  return (
    <svg className={name === "more" ? "icon is-dots" : "icon"} viewBox="0 0 24 24" aria-hidden="true">
      <path d={ICONS[name]} />
    </svg>
  );
}
