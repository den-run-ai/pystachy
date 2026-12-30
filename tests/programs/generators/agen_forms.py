# Async generators annotated AsyncGenerator[Y, None], AsyncIterator[Y] and AsyncIterable[Y], of
# None items, with no yield reached, an async generator method, an exception the generator
# raises, and StopAsyncIteration and StopIteration raised in one (PEP 525's RuntimeError).
import asyncio
from collections.abc import AsyncGenerator, AsyncIterable, AsyncIterator


async def annotated(n: int) -> AsyncGenerator[int, None]:
    for i in range(n):
        yield i


async def iterator_words() -> AsyncIterator[str]:
    yield "a"
    yield "b"


async def iterable_floats() -> AsyncIterable[float]:
    yield 0.5


async def nones():
    yield
    yield


async def none_reached(n: int):
    if n > 0:
        return
    yield n


class Counter:
    def __init__(self, n: int) -> None:
        self.n = n

    async def ticks(self):
        for i in range(self.n):
            await asyncio.sleep(0)
            yield i + self.n


async def fails():
    yield 1
    raise ValueError("raised by the generator")


async def stops():
    yield 1
    raise StopAsyncIteration


async def stops_sync():
    yield 1
    raise StopIteration


async def main() -> None:
    print([x async for x in annotated(3)], [w async for w in iterator_words()], [f async for f in iterable_floats()])
    print([v async for v in nones()], [v async for v in none_reached(1)])
    async for t in Counter(2).ticks():
        print("tick", t)
    try:
        async for x in fails():
            print("got", x)
    except ValueError as e:
        print("ValueError:", e)
    for g in ["stops", "stops_sync"]:
        try:
            if g == "stops":
                async for x in stops():
                    print("got", x)
            else:
                async for x in stops_sync():
                    print("got", x)
        except RuntimeError as e:
            print("RuntimeError:", e)


asyncio.run(main())
