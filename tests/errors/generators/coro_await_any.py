# error: await of an Any value is not supported
# pystachy: dynamic-any
from typing import Any


async def run(x: Any) -> None:
    await x


run(1).send(None)
