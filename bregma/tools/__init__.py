"""Tools of a workspace: a folder each, with a description and usually a script. docs/TOOLS.md."""


class ToolError(Exception):
    """Something that cannot be done. The words are for the person."""


class NoTool(ToolError):
    """There is no such tool."""


class NotAllowed(ToolError):
    """New or changed, and nobody has said yes to it yet."""
