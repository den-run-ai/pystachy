# error: Coroutine[Y, S, R] is supported with None (or Any) as Y and S
from collections.abc import Coroutine


async def answer() -> int:
    return 42


c: Coroutine[int, None, int] = answer()
