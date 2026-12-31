# error: AsyncIterator, AsyncIterable and AsyncGenerator are supported as an async generator function's return annotation, not here
# a field that holds an async generator's object (an AsyncIterator[int] parameter it takes):
# iterate the call where it is made
from collections.abc import AsyncIterator


class Holder:
    def __init__(self, g: AsyncIterator[int]) -> None:
        self.g = g

    async def run(self) -> None:
        async for x in self.g:
            print(x)
