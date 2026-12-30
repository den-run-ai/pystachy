# error: unpacking a list[Coroutine[None,None,int]] into the arguments of asyncio.tasks.gather() is not supported: its *coros_or_futures would be a tuple of Coroutine[None,None,int] items, which a tuple of run-time length cannot hold
# A list is not unpacked into the arguments of a function in Pystachy, gather()'s either: pass
# the awaitables as arguments, as in asyncio.gather(a(), b())
import asyncio


async def number(n: int) -> int:
    return n


async def main() -> None:
    coros = [number(i) for i in range(3)]
    print(await asyncio.gather(*coros))


asyncio.run(main())
