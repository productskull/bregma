"""The one place that calls the Claude API. The `anthropic` package is imported on first use."""

import json
import os

from . import Stop

MAX_TOKENS = 4000


class Failed(Exception):
    """This mail could not be read now. The next run tries again."""

    def __init__(self, reason: str, tokens: tuple[int, int] = (0, 0)):
        super().__init__(reason)
        self.tokens = tokens


def _package():
    try:
        import anthropic
    except ImportError:
        raise Stop("The anthropic package is missing. Install it with: pip install 'bregma[mail]'") from None
    return anthropic


class Model:
    def __init__(self, name: str, effort: str, client=None):
        self.name, self.effort, self._client = name, effort, client

    def ready(self) -> None:
        """Says what is missing before any mail is touched."""
        if self._client is None:
            anthropic = _package()
            if not os.environ.get("ANTHROPIC_API_KEY"):
                raise Stop("ANTHROPIC_API_KEY is not set.")
            self._client = anthropic.Anthropic()

    def ask(self, system: str, user: str, schema: dict) -> tuple[dict, tuple[int, int]]:
        """The answer as a dict, and tokens in and out."""
        anthropic = _package()
        self.ready()
        try:
            response = self._client.messages.create(
                model=self.name,
                max_tokens=MAX_TOKENS,
                system=system,
                messages=[{"role": "user", "content": user}],
                output_config={"effort": self.effort, "format": {"type": "json_schema", "schema": schema}},
            )
        except anthropic.AuthenticationError:
            raise Stop("The API did not accept the key in ANTHROPIC_API_KEY.") from None
        except anthropic.PermissionDeniedError:
            raise Stop(f"This key may not use the model {self.name}.") from None
        except anthropic.NotFoundError:
            raise Stop(f"The model {self.name} is not known. Check mail.model.") from None
        except anthropic.APIStatusError as err:
            if err.status_code == 402:
                raise Stop("The API account has a billing problem.") from None
            raise Failed(f"api error {err.status_code}") from None
        except anthropic.APIConnectionError:
            raise Failed("network fault") from None
        except anthropic.APIError:
            raise Failed("unreadable answer from the API") from None
        except TypeError as err:
            if "output_config" in str(err):
                raise Stop("The anthropic package is too old. Version 0.84 or newer is needed.") from None
            raise
        usage = (response.usage.input_tokens, response.usage.output_tokens)
        if response.stop_reason != "end_turn":
            raise Failed(
                {"refusal": "refused", "max_tokens": "answer cut off"}.get(
                    response.stop_reason, f"stopped: {response.stop_reason}"
                ),
                usage,
            )
        texts = [block.text for block in response.content if block.type == "text"]
        try:
            answer = json.loads(texts[-1])
            _fits(answer, schema)
        except (IndexError, ValueError, RecursionError):
            raise Failed("unreadable answer", usage) from None
        return answer, usage


def _fits(answer, schema: dict) -> None:
    """The fields asked for, with their types. Anything more is dropped by the caller."""
    kinds = {"string": str, "array": list, "integer": int}
    if not isinstance(answer, dict):
        raise ValueError
    for name, wanted in schema["properties"].items():
        value = answer.get(name)
        if not isinstance(value, kinds[wanted["type"]]):
            raise ValueError
        if "enum" in wanted and value not in wanted["enum"]:
            raise ValueError
