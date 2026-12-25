interface Props {
  label: string;
  value: number;
  critical?: boolean;
}

/** One number with its name. Goes inside a <dl className="stats">. */
export function Stat({ label, value, critical = false }: Props) {
  return (
    <div className={critical ? "stat is-critical" : "stat"}>
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}
