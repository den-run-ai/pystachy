# error: Queue() does not bind its type variable '_T'
# asyncio.Queue is a generic class of its items' type in Pystachy, as concurrent.futures' Future
# is: name the type where the queue goes, q: asyncio.Queue[int] = asyncio.Queue(), or in the
# call, asyncio.Queue[int]()
import asyncio


async def main() -> None:
    q = asyncio.Queue()
    q.put_nowait(1)
    print(await q.get())


asyncio.run(main())
