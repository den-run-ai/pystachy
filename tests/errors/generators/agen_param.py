# error: AsyncIterator, AsyncIterable and AsyncGenerator are supported as an async generator function's return annotation, not here
# a parameter annotated AsyncIterator[int], for an async generator's object, which leaves no async
# for: iterate the call where it is made
from collections.abc import AsyncIterator


async def consume(g: AsyncIterator[int]) -> None:
    async for x in g:
        print(x)
