from pathlib import Path

from bregma import theme

SEEDS = [*theme.BASES, *range(0, 360, 15)]
TEXT_PAIRS = [(fg, bg) for fg in ("text", "muted") for bg in ("bg", "surface", "surface_2", "nav_bg")] + [
    (f"{s}", f"{s}_soft") for s in ("ok", "warn", "critical")
]


def test_every_base_and_hue_is_readable_in_both_modes():
    for seed in SEEDS:
        cfg = {"base": seed} if isinstance(seed, str) else {"base": "custom", "hue": seed}
        look = theme.resolve(cfg)
        assert look.problems == []
        for mode in ("light", "dark"):
            tokens = look.tokens(mode)
            assert theme.check(tokens, mode) == []
            for fg, bg in TEXT_PAIRS:
                assert theme.contrast(tokens[fg], tokens[bg]) >= 4.5, f"{mode} {fg} on {bg}"


def test_the_css_follows_the_mode_and_keeps_the_variable_names():
    system = theme.resolve().css()
    assert "prefers-color-scheme: dark" in system and "data-mode" not in system
    for name in ("--bg", "--surface", "--surface-2", "--accent", "--critical", "--on-accent"):
        assert f"{name}:#" in system
    light = theme.resolve({"mode": "light"}).css()
    assert "prefers-color-scheme" not in light and "zoom" not in light


def test_options_give_each_base_an_accent_per_mode():
    bases = theme.options()["bases"]
    assert [b["name"] for b in bases] == list(theme.BASES)
    assert all(b["light"].startswith("#") and b["light"] != b["dark"] for b in bases)


def test_the_logo_takes_both_accents_whatever_the_mode():
    drawing = (Path(__file__).parents[1] / "ui/public/favicon.svg").read_text("utf-8")
    for mode in theme.MODES:
        look = theme.resolve({"base": "blue", "mode": mode})
        logo = look.logo(drawing)
        assert look.light["accent"] in logo and look.dark["accent"] in logo
        assert not any(tone in logo for tone in theme.LOGO)


def test_one_tone_of_the_logo_is_clear_on_any_tab():
    for seed in SEEDS:
        cfg = {"base": seed} if isinstance(seed, str) else {"base": "custom", "hue": seed}
        look = theme.resolve(cfg)
        assert theme.contrast(look.light["accent"], "#ffffff") >= 4.5
        assert theme.contrast(look.dark["accent"], "#202124") >= 4.5
