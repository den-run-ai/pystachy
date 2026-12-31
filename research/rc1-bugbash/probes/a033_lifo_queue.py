import asyncio

async def main() -> None:
    q: asyncio.LifoQueue[int] = asyncio.LifoQueue()
    for i in range(4):
        q.put_nowait(i)
    print([q.get_nowait() for _ in range(4)])

asyncio.run(main())
