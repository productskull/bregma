"""What the task library raises. The words are for the person."""


class TaskError(Exception):
    pass


class Changed(TaskError):
    """The file is not what the change was made on. `task` is the file as it is now, or None."""

    def __init__(self, message: str = "The file has changed since. Nothing was written.", task=None):
        super().__init__(message)
        self.task = task


class Missing(TaskError):
    def __init__(self, message: str = "There is no such task."):
        super().__init__(message)


class Invalid(TaskError):
    pass


class NotEditable(TaskError):
    def __init__(self, message: str = "This file can be read but not changed."):
        super().__init__(message)


class Gone(TaskError):
    def __init__(self, message: str = "That can no longer be undone."):
        super().__init__(message)
