# error: unpacking a list[Coroutine[None,None,int]] into the arguments of asyncio.tasks.gather() is not supported: its *coros_or_futures would be a tuple of Coroutine[None,None,int] items, which a tuple of run-time length cannot hold
# gather() takes a starred list as all of its awaitables (asyncio.gather(*aws)), not after other
# arguments: put them all in the list, as in asyncio.gather(*([first()] + rest))
import asyncio


async def number(n: int) -> int:
    return n


async def main() -> None:
    rest = [number(i) for i in range(2)]
    print(await asyncio.gather(number(9), *rest))


asyncio.run(main())
