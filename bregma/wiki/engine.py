"""Claude Code for the wiki: it may read and write files in the copy it is given."""

from pathlib import Path

from .. import engine
from . import Failed, Stop


def ask(folder: Path, model: str, prompt: str, schema: dict) -> dict:
    """Lets the model work in `folder`. Its answer in the shape of `schema`."""
    try:
        return engine.ask(folder, model, prompt, schema, engine.FILES)
    except engine.Stop as err:
        raise Stop(str(err)) from err
    except engine.Failed as err:
        raise Failed(str(err)) from err
