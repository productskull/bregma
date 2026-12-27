"""Colours from one base hue.

The colours are generated in OKLCH: each token is a lightness and a chroma at the base hue, with the
chroma clipped into the sRGB gamut. The accent family is then checked against WCAG AA and nudged
until it passes; a base that cannot be fixed falls back to slate. Status colours are the same for
every base, so red always means the same thing.

Works from plain dicts: `resolve` reads the `theme` mapping of the settings and never fails,
`validate` checks what the settings page sends.
"""

import math
from dataclasses import dataclass, field
from functools import cache

DEFAULT = "slate"
MODES = ("system", "light", "dark")
DENSITIES = ("compact", "comfortable", "spacious")
ZOOMS = (90, 100, 110, 125)
# name -> (OKLCH hue, chroma multiplier)
BASES = {
    "slate": (250, 0.35),
    "skull-green": (155, 1),
    "teal": (195, 1),
    "blue": (255, 1),
    "indigo": (275, 1),
    "olive": (115, 1),
    "violet": (300, 1),
    "magenta": (335, 1),
    "rose": (5, 1),
    "red": (27, 1),
    "orange": (50, 1),
    "amber": (75, 1),
}
# token: (lightness, chroma, neutral); a neutral's chroma is not scaled by the base's multiplier.

SPEC = {
    "light": {
        "bg": (0.972, 0.008, 1),
        "surface": (0.997, 0.002, 1),
        "surface_2": (0.945, 0.012, 1),
        "border": (0.895, 0.014, 1),
        "text": (0.22, 0.015, 1),
        "muted": (0.49, 0.02, 1),
        "nav_bg": (0.952, 0.026, 1),
        "nav_active_bg": (0.905, 0.055, 1),
        "nav_active_fg": (0.32, 0.10, 0),
        "rail_bg": (0.962, 0.018, 1),
        "accent": (0.50, 0.16, 0),
        "accent_soft": (0.93, 0.05, 0),
        "accent_text": (0.46, 0.14, 0),
    },
    "dark": {
        "bg": (0.165, 0.008, 1),
        "surface": (0.205, 0.010, 1),
        "surface_2": (0.255, 0.014, 1),
        "border": (0.30, 0.016, 1),
        "text": (0.93, 0.010, 1),
        "muted": (0.72, 0.018, 1),
        "nav_bg": (0.19, 0.022, 1),
        "nav_active_bg": (0.30, 0.05, 1),
        "nav_active_fg": (0.88, 0.10, 0),
        "rail_bg": (0.185, 0.015, 1),
        "accent": (0.78, 0.14, 0),
        "accent_soft": (0.33, 0.06, 0),
        "accent_text": (0.80, 0.12, 0),
    },
}
SHADOW = {"light": "0 8px 24px rgb(0 0 0 / .12)", "dark": "0 8px 24px rgb(0 0 0 / .5)"}
# Status colours are fixed per mode, each with a soft background. The light green is one step
# darker than a plain design value (#2b7a30 is 4.45:1 on its soft colour, AA needs 4.5).
STATUS = {
    "light": {
        "ok": "#297930",
        "ok_soft": "#ddefde",
        "warn": "#9a5b00",
        "warn_soft": "#fbeacb",
        "critical": "#b0261f",
        "critical_soft": "#f8dcd9",
    },
    "dark": {
        "ok": "#80cb84",
        "ok_soft": "#18321d",
        "warn": "#efb35a",
        "warn_soft": "#392a11",
        "critical": "#f2847b",
        "critical_soft": "#3c1916",
    },
}
# Colour maths ---------------------------------------------------------------------------------


def _rgb(hex_: str) -> tuple[float, float, float]:
    return tuple(int(hex_[i : i + 2], 16) / 255 for i in (1, 3, 5))


def _lin(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hex_: str) -> float:
    r, g, b = (_lin(c) for c in _rgb(hex_))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def mix(a: str, b: str, t: float) -> str:
    ra, rb = _rgb(a), _rgb(b)
    return "#" + "".join(f"{round((x + (y - x) * t) * 255):02x}" for x, y in zip(ra, rb, strict=True))


def lab2rgb(lightness: float, chroma: float, hue: float) -> list[float]:
    """Linear sRGB of an OKLCH colour (may lie outside 0..1)."""
    r = math.radians(hue)
    a, b = chroma * math.cos(r), chroma * math.sin(r)
    ll = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (lightness - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return [
        4.0767416621 * ll - 3.3077115913 * m + 0.2309699292 * s,
        -1.2684380046 * ll + 2.6097574011 * m - 0.3413193965 * s,
        -0.0041960863 * ll - 0.7034186147 * m + 1.7076147010 * s,
    ]


def _in_gamut(rgb) -> bool:
    return all(-1e-4 <= v <= 1.0001 for v in rgb)


def hex_of(lightness: float, chroma: float, hue: float) -> str:
    """#rrggbb of an OKLCH colour, with the chroma reduced until it fits the sRGB gamut."""
    rgb = lab2rgb(lightness, chroma, hue)
    if not _in_gamut(rgb):
        lo, hi = 0.0, chroma
        for _ in range(22):
            mid = (lo + hi) / 2
            if _in_gamut(lab2rgb(lightness, mid, hue)):
                lo = mid
            else:
                hi = mid
        rgb = lab2rgb(lightness, lo, hue)
    out = []
    for v in rgb:
        v = min(1.0, max(0.0, v))
        v = 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055
        out.append(f"{round(v * 255):02x}")
    return "#" + "".join(out)


def oklch_of(hex_: str) -> tuple[float, float, float]:
    """(lightness, chroma, hue in degrees) of a #rrggbb colour."""
    r, g, b = (_lin(c) for c in _rgb(hex_))
    ll = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    big_l = 0.2104542553 * ll + 0.7936177850 * m - 0.0040720468 * s
    a = 1.9779984951 * ll - 2.4285922050 * m + 0.4505937099 * s
    bb = 0.0259040371 * ll + 0.7827717662 * m - 0.8086757660 * s
    return big_l, math.hypot(a, bb), math.degrees(math.atan2(bb, a)) % 360


# The two tones the logo is drawn in, in `ui/public/favicon.svg`: the lower plates and the upper one.
LOGO = ("#116530", "#A3EBB1")

STEPS = 14  # nudges of the accent family's lightness before giving up


def _on(accent: str) -> str:
    return "#ffffff" if contrast(accent, "#ffffff") >= contrast(accent, "#111111") else "#111111"


def _nudge(color, lightness, chroma, hue, mode, ok):
    """Move the lightness away from the page (darker in light mode, lighter in dark mode) until
    `ok(color)` holds. Returns (color, passed)."""
    x, ll = color, lightness
    for _ in range(STEPS):
        if ok(x):
            return x, True
        ll += -0.02 if mode == "light" else 0.02
        x = hex_of(ll, chroma, hue)
    return x, ok(x)


def generate(hue: float, c: float, mode: str) -> tuple[dict, list[str]]:
    """The neutral and accent tokens of one mode for a base hue and chroma multiplier. Returns the
    tokens (with `on_accent`) and the fix-ups that could not be met (empty when all is well)."""
    spec = SPEC[mode]
    t = {k: hex_of(ll, ch * c, hue) for k, (ll, ch, _) in spec.items()}
    fails = []
    ll, ch, _ = spec["accent"]
    t["accent"], ok = _nudge(t["accent"], ll, ch * c, hue, mode, lambda x: contrast(_on(x), x) >= 4.5)
    if not ok:
        fails.append("text on the accent")
    t["on_accent"] = _on(t["accent"])
    ll, ch, _ = spec["accent_text"]
    t["accent_text"], ok = _nudge(
        t["accent_text"],
        ll,
        ch * c,
        hue,
        mode,
        lambda x: contrast(x, t["accent_soft"]) >= 4.5 and contrast(x, t["surface"]) >= 4.5,
    )
    if not ok:
        fails.append("accent text")
    return t, fails


def check(tokens: dict, mode: str) -> list[str]:
    """WCAG AA problems of a token set (the pairs the page relies on)."""
    out = []
    for fg, bg, need in (
        ("on_accent", "accent", 4.5),
        ("accent", "bg", 3.0),
        ("accent", "surface", 3.0),
        ("accent_text", "surface", 4.5),
        ("accent_text", "accent_soft", 4.5),
        ("nav_active_fg", "nav_active_bg", 4.5),
    ):
        got = contrast(tokens[fg], tokens[bg])
        if got < need:
            out.append(f"{mode}: {fg} on {bg} is {got:.2f}:1, needs {need:g}")
    return out


# The theme ------------------------------------------------------------------------------------


@dataclass
class Theme:
    base: str  # a name from BASES, or "custom"
    hue: int | None  # only with "custom"
    mode: str
    density: str
    zoom: int
    light: dict
    dark: dict
    problems: list = field(default_factory=list)

    def settings(self) -> dict:
        return {k: getattr(self, k) for k in ("base", "hue", "mode", "density", "zoom")}

    def tokens(self, mode: str) -> dict:
        """Every colour token of one mode, status and overlay shadow included."""
        return {
            **(self.light if mode == "light" else self.dark),
            **STATUS[mode],
            "shadow_overlay": SHADOW[mode],
        }

    def logo(self, svg: str) -> str:
        """The logo in the accent of the workspace. Always both tones, the deep and the bright one: how
        dark a tab is, the browser decides, and one of the two is clear on any."""
        return svg.replace(LOGO[0], self.light["accent"]).replace(LOGO[1], self.dark["accent"])

    def css(self) -> str:
        def block(mode: str) -> str:
            body = "".join(f"--{k.replace('_', '-')}:{v};" for k, v in self.tokens(mode).items())
            return body + f"color-scheme:{mode};"

        if self.mode == "system":
            dark = f"@media (prefers-color-scheme: dark){{:root{{{block('dark')}}}}}"
            root = f":root{{{block('light')}}}{dark}"
        else:
            root = f":root{{{block(self.mode)}}}"
        zoom = f":root{{zoom:{self.zoom / 100:g}}}" if self.zoom != 100 else ""
        return root + zoom


class ThemeError(ValueError):
    """A value from the settings page that is not allowed. The words are for the person."""


def _is_base(value) -> bool:
    return isinstance(value, str) and (value == "custom" or value in BASES)


def _is_hue(value) -> bool:
    return type(value) is int and 0 <= value <= 359


def _is_zoom(value) -> bool:
    return type(value) is int and value in ZOOMS


def validate(posted: dict) -> dict:
    """The keys to save from what the settings page sent. A bad value raises `ThemeError`."""
    keys = ("base", "hue", "mode", "density", "zoom")
    if set(posted) != set(keys):
        raise ThemeError(f"The look needs exactly these values: {', '.join(keys)}.")
    base, hue = posted["base"], posted["hue"]
    if not _is_base(base):
        raise ThemeError(f"base must be one of {', '.join(BASES)} or custom.")
    if base == "custom" and not _is_hue(hue):
        raise ThemeError("hue must be a whole number from 0 to 359.")
    if base != "custom" and hue is not None:
        raise ThemeError("hue must be empty unless the base is custom.")
    if posted["mode"] not in MODES:
        raise ThemeError(f"mode must be one of {', '.join(MODES)}.")
    if posted["density"] not in DENSITIES:
        raise ThemeError(f"density must be one of {', '.join(DENSITIES)}.")
    if not _is_zoom(posted["zoom"]):
        raise ThemeError(f"zoom must be one of {', '.join(map(str, ZOOMS))}.")
    return {k: posted[k] for k in keys if not (k == "hue" and hue is None)}


def build(hue: float, c: float, problems: list) -> tuple[dict, dict]:
    """Both modes; a mode whose fix-ups fail falls back to slate."""
    sets = []
    for mode in ("light", "dark"):
        tokens, fails = generate(hue, c, mode)
        if fails:
            problems.append(f"The colour cannot be made readable in {mode} mode, slate is used.")
            tokens, _ = generate(*BASES[DEFAULT], mode)
        sets.append(tokens)
    return sets[0], sets[1]


def resolve(cfg: object = None) -> Theme:
    """The theme for the `theme` value of the settings. Bad values are ignored and named."""
    problems = []
    if cfg is not None and not isinstance(cfg, dict):
        problems.append("theme is not a group of settings and is ignored.")
    cfg = cfg if isinstance(cfg, dict) else {}

    def pick(key, default, ok):
        value = cfg.get(key, default)
        if ok(value):
            return value
        problems.append(f"theme.{key} is not an allowed value, {default} is used.")
        return default

    base = pick("base", DEFAULT, _is_base)
    hue = None
    if base == "custom":
        hue = cfg.get("hue")
        if not _is_hue(hue):
            problems.append(f"theme.hue must be a whole number from 0 to 359, {DEFAULT} is used.")
            base, hue = DEFAULT, None
    mode = pick("mode", "system", lambda v: v in MODES)
    density = pick("density", "comfortable", lambda v: v in DENSITIES)
    zoom = pick("zoom", 100, _is_zoom)
    seed = (hue, 1.0) if base == "custom" else BASES[base]
    light, dark = build(*seed, problems)
    return Theme(base, hue, mode, density, zoom, light, dark, problems)


@cache
def _base_accents() -> tuple:
    out = []
    for name, seed in BASES.items():
        light, dark = build(*seed, [])
        out.append((name, light["accent"], dark["accent"]))
    return tuple(out)


def options() -> dict:
    """What the settings page can choose from."""
    return {
        "bases": [{"name": n, "light": light, "dark": dark} for n, light, dark in _base_accents()],
        "modes": list(MODES),
        "densities": list(DENSITIES),
        "zooms": list(ZOOMS),
    }
