# error: asyncio.gather() of more than 8 awaitables of different kinds is not supported
# gather() takes up to eight awaitables of different kinds (a task beside coroutines) one by one,
# which CPython takes in any number: gather tasks only, or coroutines only, or await some first
import asyncio


async def work(n: int) -> int:
    await asyncio.sleep(0)
    return n


async def main() -> None:
    t = asyncio.create_task(work(0))
    print(await asyncio.gather(t, work(1), work(2), work(3), work(4), work(5), work(6), work(7), work(8)))


asyncio.run(main())
