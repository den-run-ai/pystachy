# An unannotated __aiter__ returning its own object, which async for and an asynchronous
# comprehension take as an iterator whose __anext__ gives the items, as __iter__ is (#2298).
import asyncio


class Count:
    def __init__(self, n: int) -> None:
        self.n = n

    def __aiter__(self):
        return self

    async def __anext__(self) -> int:
        if self.n <= 0:
            raise StopAsyncIteration
        self.n -= 1
        return self.n


class Items:
    def __init__(self) -> None:
        self.i = 0

    async def __anext__(self):
        self.i += 1
        if self.i > 2:
            raise StopAsyncIteration
        return str(self.i)


class Box:
    def __aiter__(self):
        return Items()


async def main() -> None:
    print([v async for v in Count(3)])
    async for v in Count(2):
        print("item", v)
    print([s async for s in Box()])
    c = Count(1)
    print(c.__aiter__() is c)


asyncio.run(main())
