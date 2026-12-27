import type { ButtonHTMLAttributes } from "react";
import { Icon, type IconName } from "./Icon";

interface Props extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "aria-label" | "children"> {
  icon: IconName;
  /** What it does, in a few words. Read aloud, and shown on hover and focus. */
  label: string;
  /** Without a border, for a button inside something that has one. */
  bare?: boolean;
}

/** A button that is only an icon. It cannot be made without a name. */
export function IconButton({ icon, label, bare = false, className = "", ...rest }: Props) {
  const classes = ["btn is-icon", bare && "is-bare", className].filter(Boolean).join(" ");
  return (
    <button type="button" {...rest} className={classes} aria-label={label} data-tip={label}>
      <Icon name={icon} />
    </button>
  );
}
