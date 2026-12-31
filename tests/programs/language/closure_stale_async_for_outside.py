# As closure_stale_async_for.py, with the TypeError caught outside the loop: the read at the
# loop's next start, after the async for suspended the closure, tests the variable again.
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
        try:
            if x is not None:
                for k in range(2):
                    print(k, x + 1)
                    async for _ in Ticks(1):
                        pass
        except TypeError as e:
            print("TypeError", e)

    t = asyncio.create_task(inner())
    await asyncio.sleep(0)
    x = None
    await t


asyncio.run(main())
