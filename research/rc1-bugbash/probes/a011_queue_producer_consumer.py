import asyncio

async def producer(q: asyncio.Queue[int], n: int) -> None:
    for i in range(n):
        await q.put(i)
    await q.put(-1)

async def consumer(q: asyncio.Queue[int], out: list[int]) -> None:
    while True:
        v = await q.get()
        if v < 0:
            break
        out.append(v * 2)

async def main() -> None:
    q: asyncio.Queue[int] = asyncio.Queue(maxsize=2)
    out: list[int] = []
    await asyncio.gather(producer(q, 5), consumer(q, out))
    print(out)

asyncio.run(main())
