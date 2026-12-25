export interface BarItem {
  label: string;
  value: number;
  critical?: boolean;
  title?: string;
}

/** Horizontal bars on one baseline, scaled to the largest value. Zero keeps its row. */
export function BarList({ caption, items }: { caption: string; items: BarItem[] }) {
  const largest = Math.max(1, ...items.map((item) => item.value));
  return (
    <figure className="bars">
      <figcaption>{caption}</figcaption>
      <ul aria-label={caption}>
        {items.map(({ label, value, critical, title }) => (
          <li key={label} className="bar-row" title={title}>
            <span className="bar-name">{label}</span>
            <span className="bar-track" aria-hidden="true">
              {value > 0 && (
                <span
                  className={critical ? "bar is-critical" : "bar"}
                  style={{ width: `${(value / largest) * 100}%` }}
                />
              )}
            </span>
            <span className="bar-count">{value}</span>
          </li>
        ))}
      </ul>
    </figure>
  );
}
