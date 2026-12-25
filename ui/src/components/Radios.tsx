import type { ReactNode } from "react";

interface Props<T extends string | number> {
  legend: string;
  name: string;
  value: T;
  options: { value: T; label: string; extra?: ReactNode }[];
  onChange: (value: T) => void;
}

export function Radios<T extends string | number>(props: Props<T>) {
  const { legend, name, value, options, onChange } = props;
  return (
    <fieldset className="radios">
      <legend>{legend}</legend>
      <div className="radio-options">
        {options.map((option) => (
          <label key={option.value} className="radio-option">
            <input
              type="radio"
              name={name}
              checked={option.value === value}
              onChange={() => onChange(option.value)}
            />
            {option.extra}
            {option.label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
