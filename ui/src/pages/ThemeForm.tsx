import { useApp } from "../app/context";
import { Radios } from "../components/Radios";
import { HueField } from "./HueField";

/** The hue offered first when "Custom hue" is picked: that of the slate base. */
const FIRST_HUE = 250;

const words = (name: string) => {
  const text = name.replace(/-/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
};

export function ThemeForm() {
  const { boot, theme, themeError, changeTheme } = useApp();
  const { bases, modes, densities, zooms } = boot.options;
  return (
    <form onSubmit={(event) => event.preventDefault()}>
      <h2>Look</h2>
      {themeError && (
        <div className="alert" role="alert">
          <p>Not saved. {themeError} Your choice is still shown; change a setting to try again.</p>
        </div>
      )}
      <Radios
        legend="Base colour"
        name="base"
        value={theme.base}
        onChange={(base) =>
          changeTheme({ base, hue: base === "custom" ? (theme.hue ?? FIRST_HUE) : null })
        }
        options={[
          ...bases.map(({ name, light, dark }) => ({
            value: name,
            label: words(name),
            extra: (
              <span className="swatch" aria-hidden="true">
                <span style={{ background: light }} />
                <span style={{ background: dark }} />
              </span>
            ),
          })),
          { value: "custom", label: "Custom hue" },
        ]}
      />
      {theme.base === "custom" && (
        <HueField hue={theme.hue ?? FIRST_HUE} onSave={(hue) => changeTheme({ hue })} />
      )}
      <Radios
        legend="Light or dark"
        name="mode"
        value={theme.mode}
        onChange={(mode) => changeTheme({ mode })}
        options={modes.map((value) => ({ value, label: words(value) }))}
      />
      <Radios
        legend="Density"
        name="density"
        value={theme.density}
        onChange={(density) => changeTheme({ density })}
        options={densities.map((value) => ({ value, label: words(value) }))}
      />
      <Radios
        legend="Zoom"
        name="zoom"
        value={theme.zoom}
        onChange={(zoom) => changeTheme({ zoom })}
        options={zooms.map((value) => ({ value, label: `${value}%` }))}
      />
    </form>
  );
}
