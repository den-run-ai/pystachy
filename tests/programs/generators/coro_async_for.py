# async for (PEP 492): __aiter__() is called once, then __anext__() is awaited for each item
# until it raises StopAsyncIteration, which ends the loop as exhaustion does (its else block
# runs); break leaves past the else block and continue takes the next item. Only the await of
# __anext__() is guarded: what the body raises, a StopAsyncIteration too, goes on. Each await of
# __anext__() suspends the coroutine; an __anext__ that gives no awaitable raises CPython's
# TypeError.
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


class Pairs:
    def __init__(self, words: list[str]) -> None:
        self.words = words

    def __aiter__(self) -> "PairIter":
        return PairIter(self.words)


class PairIter:
    def __init__(self, words: list[str]) -> None:
        self.words = words
        self.at = 0

    async def __anext__(self) -> tuple[int, str]:
        if self.at == len(self.words):
            raise StopAsyncIteration
        self.at += 1
        return self.at, self.words[self.at - 1]


def run(c) -> None:
    steps = 0
    try:
        while True:
            c.send(None)
            steps += 1
    except StopIteration as e:
        print("returned", e.value, "after", steps, "steps")


async def loops() -> int:
    total = 0
    async for v in Count(3):
        total += v
    print("total", total)
    async for v in Count(5):
        if v == 2:
            continue
        if v == 4:
            break
        print("item", v)
    else:
        print("not printed")
    async for v in Count(1):
        print("only", v)
    else:
        print("else runs")
    async for v in Count(0):
        print("never")
    else:
        print("empty else runs")
    async for i, w in Pairs(["a", "b"]):
        print(i, w)
    seen = []
    for outer in range(2):
        async for v in Count(2):
            seen.append(outer * 10 + v)
    print(seen)
    return total


run(loops())


async def raises() -> None:
    async for v in Count(3):
        if v == 2:
            raise StopAsyncIteration
        print("before", v)


c = raises()
try:
    while True:
        c.send(None)
except StopAsyncIteration:
    print("the body's StopAsyncIteration goes on")


class BadNext:
    def __aiter__(self) -> "BadNext":
        return self

    def __anext__(self) -> int:
        return 3


async def bad() -> None:
    async for v in BadNext():
        print("not reached", v)


try:
    bad().send(None)
except TypeError as e:
    print("TypeError", e)


async def early() -> str:
    async for v in Count(10):
        if v == 3:
            return "returned at " + str(v)
    return "end"


run(early())
