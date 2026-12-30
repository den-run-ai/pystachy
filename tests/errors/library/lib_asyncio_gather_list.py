# error: unpacking a list[Coroutine[None,None,int]] into the arguments of asyncio.tasks.gather() is not supported (a tuple's items are)
# A list is not unpacked into the arguments of a function in Pystachy, gather()'s either: pass
# the awaitables as arguments, as in asyncio.gather(a(), b())
import asyncio


async def number(n: int) -> int:
    return n


async def main() -> None:
    coros = [number(i) for i in range(3)]
    print(await asyncio.gather(*coros))


asyncio.run(main())
