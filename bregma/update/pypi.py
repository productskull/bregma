"""Asks PyPI for the newest version. Only for a person who asked: `bregma update` or the button in Settings.

One fixed address, no redirects, a limit on time and size. The request says nothing about the person or
the workspace. Of the answer only the version is used, and only when it looks like one.
"""

import json
import time
import urllib.error
import urllib.request

from .. import versions

ADDRESS = "https://pypi.org/pypi/bregma/json"
NOTES = "https://github.com/productskull/bregma/releases"
SECONDS = 10
MAX_BYTES = 4 * 1024 * 1024


class NoAnswer(Exception):
    """The newest version is not known. The words are for the person."""


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _open(request: urllib.request.Request):
    return urllib.request.build_opener(_Stay).open(request, timeout=SECONDS)


def _read(answer) -> bytes:
    """All of it, or NoAnswer once it is too long or takes too long."""
    end, data = time.monotonic() + SECONDS, bytearray()
    while chunk := answer.read1(65536):
        data += chunk
        if len(data) > MAX_BYTES or time.monotonic() > end:
            raise NoAnswer("The answer of PyPI was too long or too slow.")
    return bytes(data)


def newest() -> str:
    """The newest released version, such as 0.14.0."""
    request = urllib.request.Request(ADDRESS, headers={"Accept": "application/json", "User-Agent": "Bregma"})
    try:
        with _open(request) as answer:
            data = json.loads(_read(answer))
    except urllib.error.HTTPError as err:
        err.close()
        if err.code == 404:
            raise NoAnswer("PyPI does not know Bregma.") from None
        raise NoAnswer(f"PyPI did not give an answer ({err.code}).") from None
    except (ValueError, RecursionError):
        raise NoAnswer("The answer of PyPI could not be read.") from None
    except OSError:
        raise NoAnswer("PyPI could not be reached.") from None
    info = data.get("info") if isinstance(data, dict) else None
    version = info.get("version") if isinstance(info, dict) else None
    if versions.parts(version) is None:
        raise NoAnswer("The answer of PyPI could not be read.")
    return version
