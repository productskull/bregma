import { useState } from "react";

/** A whole number from 0 to 359, saved on Enter or when the field loses focus. */
export function HueField({ hue, onSave }: { hue: number; onSave: (hue: number) => void }) {
  const [text, setText] = useState(String(hue));
  const [invalid, setInvalid] = useState(false);

  const save = () => {
    const value = Number(text);
    const valid = /^\d+$/.test(text.trim()) && value <= 359;
    setInvalid(!valid);
    if (valid && value !== hue) onSave(value);
  };

  return (
    <div className="field">
      <label htmlFor="hue">Hue, 0 to 359</label>
      <input
        id="hue"
        type="number"
        min={0}
        max={359}
        step={1}
        value={text}
        aria-invalid={invalid}
        aria-describedby={invalid ? "hue-error" : undefined}
        onChange={(event) => setText(event.target.value)}
        onBlur={save}
        onKeyDown={(event) => {
          if (event.key === "Enter") {
            event.preventDefault();
            save();
          }
        }}
      />
      {invalid && (
        <span id="hue-error" className="note" role="alert">
          Enter a whole number from 0 to 359.
        </span>
      )}
    </div>
  );
}
