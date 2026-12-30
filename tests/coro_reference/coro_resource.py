"""An imported module's class with async methods (tests/programs/generators/coro_imported_class.py):
an asynchronous context manager and a coroutine method."""

from types import TracebackType


class Resource:
    def __init__(self, name: str) -> None:
        self.name = name
        self.log: list[str] = []

    async def __aenter__(self) -> "Resource":
        self.log.append("enter " + self.name)
        return self

    async def __aexit__(self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None) -> None:
        self.log.append("exit " + self.name)

    async def fetch(self, n: int) -> int:
        self.log.append("fetch " + str(n))
        return n * 2
