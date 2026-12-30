# error: module 'asyncio' has no attribute 'PriorityQueue'
# PriorityQueue and LifoQueue derive from Queue, a generic class, which no class derives from in
# Pystachy: they are left out of the port (lib/compatibility.md#asyncio)
import asyncio


async def main() -> None:
    q = asyncio.PriorityQueue()
    q.put_nowait(2)
    print(q.get_nowait())


asyncio.run(main())
