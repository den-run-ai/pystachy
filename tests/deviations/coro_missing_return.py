# Documented deviation (compatibility.md, missing return): a coroutine whose return type cannot
# hold None and that reaches its end raises RuntimeError, as such a function does, where CPython's
# returns None. Here an async with's __aexit__ suppresses what its block raises, so the code after
# the block, the coroutine's end, runs.
from types import TracebackType


class Quiet:
    async def __aenter__(self) -> None:
        return None

    async def __aexit__(self, t: type[BaseException] | None, v: BaseException | None, tb: TracebackType | None) -> bool:
        return True


async def value(flag: bool) -> int:
    async with Quiet():
        if flag:
            raise ValueError("suppressed")
        return 1


for flag in [False, True]:
    c = value(flag)
    try:
        c.send(None)
    except StopIteration as e:
        print("value", e.value)
    except RuntimeError as e:
        print("RuntimeError", e)
