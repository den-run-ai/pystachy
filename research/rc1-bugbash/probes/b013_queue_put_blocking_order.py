import asyncio

async def prod(q: asyncio.Queue[str], name: str, log: list[str]) -> None:
    for i in range(2):
        await q.put(f"{name}{i}")
        log.append(f"put {name}{i}")

async def main() -> None:
    q: asyncio.Queue[str] = asyncio.Queue(maxsize=1)
    log: list[str] = []
    ps = [asyncio.create_task(prod(q, n, log)) for n in "ab"]
    got = []
    for _ in range(4):
        got.append(await q.get())
    await asyncio.gather(*ps)
    print(got)
    print(log)

asyncio.run(main())
