import asyncio

async def main() -> None:
    q: asyncio.PriorityQueue[tuple[int, str]] = asyncio.PriorityQueue()
    for item in [(3, "c"), (1, "a"), (2, "b")]:
        await q.put(item)
    out = []
    while not q.empty():
        out.append(await q.get())
    print(out)

asyncio.run(main())
