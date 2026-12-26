// A card as a tool hands it over. All of it is outside text and stays plain. The same component draws it on
// Home, on the page of a tool and in the still image for a chat.
import type { CardData } from "../api/tools";
import { BarList } from "./BarList";

export function CardView({ card }: { card: CardData }) {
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
      {card.bars?.map(({ title, items }, i) => (
        <BarList
          key={i}
          caption={title}
          items={items.map(({ name, value, critical }) => ({ label: name, value, critical }))}
        />
      ))}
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
