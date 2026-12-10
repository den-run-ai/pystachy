# error: dict[str,int] does not implement P.get() here: its parameter 'default' has a default value, which a call that leaves it out would pass to dict[str,int].get(), where CPython passes nothing and the callee takes its own default (making the table of dict[str,int] as P (for get), converted at tests/errors/classes/protocol_builtin_default.py:9)
from typing import Protocol


class P(Protocol):
    def get(self, key: str, default: int = 0, /) -> int | None: ...


p: P = {"a": 1}
print(p.get("b"))  # CPython: None, dict.get's own default
