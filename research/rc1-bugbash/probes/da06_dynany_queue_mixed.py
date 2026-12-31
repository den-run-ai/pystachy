# pystachy: dynamic-any
import asyncio

async def main():
    q = asyncio.Queue()
    for v in [1, "a", None]:
        await q.put(v)
    out = []
    while not q.empty():
        out.append(await q.get())
    print(out)

asyncio.run(main())
