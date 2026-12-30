# Asynchronous comprehensions (PEP 530) in a coroutine: async for clauses, first or later, mixed
# with for and if clauses, and await in the element and the conditions; list, set and dict
# comprehensions. Their variables are their own, as any comprehension's.
from collections.abc import Generator


class Pause:
    def __await__(self) -> Generator[None, None, None]:
        yield


class Count:
    def __init__(self, n: int) -> None:
        self.n = n
        self.i = 0

    def __aiter__(self) -> "Count":
        return self

    async def __anext__(self) -> int:
        await Pause()
        if self.i >= self.n:
            raise StopAsyncIteration
        self.i += 1
        return self.i


async def double(x: int) -> int:
    await Pause()
    return x * 2


async def even(x: int) -> bool:
    return x % 2 == 0


async def comps() -> str:
    x = "outer"
    a = [x * 10 async for x in Count(4) if x != 2]
    b = {x % 2 async for x in Count(5)}
    c = {x: await double(x) async for x in Count(3)}
    d = [(i, j) for i in range(2) async for j in Count(2)]
    e = [await double(x) for x in [5, 6] if await even(x)]
    f = [y async for x in Count(2) async for y in Count(x)]
    print(a, sorted(b), c, d, e, f)
    return x


c = comps()
steps = 0
try:
    while True:
        c.send(None)
        steps += 1
except StopIteration as stop:
    print("returned", stop.value, "after", steps, "steps")
