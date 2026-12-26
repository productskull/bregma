// What a tool said last. All of it is outside text and stays plain.
import type { CardData, Tool } from "../api/tools";
import { whenText } from "../status/words";

export function Result({ tool }: { tool: Tool }) {
  const { last, running } = tool;
  return (
    <div aria-busy={running}>
      {running && <p role="status">Running</p>}
      {last && !last.ok && <p className="is-critical">It did not work: {last.why}</p>}
      {last?.card && <Said card={last.card} />}
      <p className="note">
        {last ? `${last.ok ? "As of " : "Last try "}${whenText(last.at, new Date())}` : "Not run yet"}
      </p>
    </div>
  );
}

function Said({ card }: { card: CardData }) {
  const sections = card.sections ?? [];
  return (
    <>
      {!!card.numbers?.length && (
        <dl className="stats">
          {card.numbers.map(([name, value], i) => (
            <div key={i} className="stat">
              <dt>{name}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      )}
      {!!card.block?.length && <pre className="tool-block">{card.block.join("\n")}</pre>}
      {sections.map((section, i) => (
        <section key={i} className="tool-section">
          {section.title && <h3>{section.title}</h3>}
          <ul>
            {(section.rows ?? []).map((row, n) => (
              <li key={n}>
                {row.number ? `${row.number}. ` : ""}
                {row.text}
                {!!row.about?.length && <span className="note"> {row.about.join(", ")}</span>}
                {row.lines?.map((line, at) => (
                  <span key={at} className="note tool-line">
                    {line}
                  </span>
                ))}
              </li>
            ))}
          </ul>
          {!!section.more && <p className="note">and {section.more} more</p>}
        </section>
      ))}
      {sections.length === 0 && card.empty && <p>{card.empty}</p>}
      {card.footer && <p className="note">{card.footer}</p>}
    </>
  );
}
