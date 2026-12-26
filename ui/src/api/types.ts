export type Mode = "system" | "light" | "dark";
export type Density = "compact" | "comfortable" | "spacious";

export interface Theme {
  base: string;
  hue: number | null;
  mode: Mode;
  density: Density;
  zoom: number;
}

export interface Folder {
  key: string;
  path: string;
  exists: boolean;
}

export interface Bootstrap {
  /** `updated`: the server runs older code than the one on disk. A server from before 0.7.0 leaves it out. */
  app: { version: string; updated?: boolean };
  token: string;
  workspace: { name: string; path: string; folders: Folder[] };
  theme: Theme;
  options: {
    bases: { name: string; light: string; dark: string }[];
    modes: Mode[];
    densities: Density[];
    zooms: number[];
  };
  problems: string[];
}

export interface StreakDay {
  day: string;
  /** Something closed and no growth, more open than before, neither, or still to come. */
  how: "good" | "grew" | "quiet" | "ahead";
  closed: number;
}

/** `on: false` alone when it is switched off; without days when `problem` is set. */
export interface Streak {
  on: boolean;
  problem?: string | null;
  streak?: number;
  week?: StreakDay[];
  closed_this_week?: number;
}

export interface TasksSummary {
  /** Left out by a server from before 0.10.0. */
  streak?: Streak;
  folder: { path: string; exists: boolean };
  today: string;
  open: number;
  overdue: number;
  due_soon: number;
  waiting: number;
  /** Left out of all the other numbers. */
  untriaged: number;
  due: { overdue: number; today: number; week: number; later: number; none: number };
  bad_dates: number;
  unreadable: number;
}
