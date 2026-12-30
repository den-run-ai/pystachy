# pystachy: dynamic-any
# A coroutine of a module that opts in to dynamic Any returns Any values: await gives each one
# as its own type, and so does StopIteration.value.
from typing import Any


async def pick(flag: bool) -> Any:
    if flag:
        return 1
    return "one"


async def both() -> list[Any]:
    return [await pick(True), await pick(False)]


c = both()
try:
    c.send(None)
except StopIteration as e:
    print(e.value)
