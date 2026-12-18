# The classes of mypy/errors.py that an Iterable field keeps apart (#1404): ErrorInfo declares
# one, ErrorWatcher takes a callable of ErrorInfo, and Errors holds lists of both.
from __future__ import annotations

from typing import Callable, Iterable


class ErrorInfo:
    import_ctx: list[tuple[str, int]]
    line = 0
    severity = ""
    message = ""
    blocker = False
    module: str | None
    origin_span: Iterable[int]
    priority: int
    parent_error: ErrorInfo | None = None

    def __init__(
        self,
        *,
        import_ctx: list[tuple[str, int]],
        line: int,
        severity: str,
        message: str,
        blocker: bool,
        module: str | None,
        origin_span: Iterable[int] | None = None,
        priority: int = 0,
        parent_error: ErrorInfo | None = None,
    ) -> None:
        self.import_ctx = import_ctx
        self.module = module
        self.line = line
        self.severity = severity
        self.message = message
        self.blocker = blocker
        self.origin_span = origin_span or [line]
        self.priority = priority
        if parent_error is not None:
            assert severity == "note", "Only notes can specify parent errors"
        self.parent_error = parent_error

    def span(self) -> list[int]:
        return list(self.origin_span)


class Errors:
    def __init__(self) -> None:
        self.infos: list[ErrorInfo] = []
        self._watchers: list[ErrorWatcher] = []

    def report(self, line: int, message: str, origin_span: Iterable[int] | None = None, severity: str = "error") -> ErrorInfo:
        parent = self.infos[-1] if severity == "note" and self.infos else None
        info = ErrorInfo(import_ctx=[("m", line)], line=line, severity=severity, message=message, blocker=False, module=None, origin_span=origin_span, parent_error=parent)
        for w in self._watchers:
            if w.on_error("f", info):
                return info
        self.infos.append(info)
        return info

    def again(self, info: ErrorInfo) -> ErrorInfo:
        # (as mypy's does: the new record shares the first one's span)
        return self.report(info.line + 100, info.message, info.origin_span)


class ErrorWatcher:
    def __init__(self, errors: Errors, *, filter_errors: bool | Callable[[str, ErrorInfo], bool] = False) -> None:
        self.errors = errors
        self._filter = filter_errors

    def on_error(self, file: str, info: ErrorInfo) -> bool:
        if isinstance(self._filter, bool):
            return self._filter
        return self._filter(file, info)


class IterationErrorWatcher(ErrorWatcher):
    def __init__(self, errors: Errors, *, filter_errors: bool | Callable[[str, ErrorInfo], bool] = False) -> None:
        super().__init__(errors, filter_errors=filter_errors)
        self.seen = 0

    def on_error(self, file: str, info: ErrorInfo) -> bool:
        self.seen += 1
        return super().on_error(file, info)


def plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


class Origin:
    kind = "origin"

    def __init__(self, file: str) -> None:
        self.file = file

    def where(self) -> str:
        return self.file


class Located(Origin):
    # (its base declares no Iterable field: the class keeps it)
    lines: Iterable[int]

    def __init__(self, file: str, lines: Iterable[int]) -> None:
        super().__init__(file)
        self.lines = lines

    def where(self) -> str:
        return self.file + ":" + ",".join([str(n) for n in self.lines])
