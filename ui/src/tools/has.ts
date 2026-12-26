import type { Bootstrap } from "../api/types";

export const hasTools = (boot: Bootstrap) =>
  boot.workspace.folders.some((folder) => folder.key === "tools" && folder.exists);
