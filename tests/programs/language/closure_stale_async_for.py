# A closure tests a variable that its owner binds again, then loops; an async for over an object
# whose __anext__ awaits suspends it, and the owner sets the variable to None meanwhile. The read
# at the loop's next start tests the variable again: CPython's TypeError, caught in the loop.
import asyncio


class Ticks:
    def __init__(self, n: int) -> None:
        self.n = n

    def __aiter__(self) -> "Ticks":
        return self

    async def __anext__(self) -> int:
        if self.n == 0:
            raise StopAsyncIteration
        self.n -= 1
        await asyncio.sleep(0)
        return self.n


async def main() -> None:
    x: int | None = 5

    async def inner() -> None:
        if x is not None:
            for k in range(2):
                try:
                    print(k, x + 1)
                except TypeError as e:
                    print(k, "TypeError", e)
                async for _ in Ticks(1):
                    pass

    t = asyncio.create_task(inner())
    await asyncio.sleep(0)
    x = None
    await t


asyncio.run(main())
