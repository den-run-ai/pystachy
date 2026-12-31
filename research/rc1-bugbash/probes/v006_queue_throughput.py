import asyncio

async def prod(q: asyncio.Queue[int], n: int) -> None:
    for i in range(n):
        await q.put(i)

async def cons(q: asyncio.Queue[int], n: int) -> int:
    s = 0
    for _ in range(n):
        s += await q.get()
    return s

async def main() -> None:
    q: asyncio.Queue[int] = asyncio.Queue(maxsize=8)
    _, s = await asyncio.gather(prod(q, 20000), cons(q, 20000))
    print(s)

asyncio.run(main())
