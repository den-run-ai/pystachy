import asyncio

async def consumer(cond: asyncio.Condition, items: list[int], out: list[int]) -> None:
    async with cond:
        await cond.wait_for(lambda: len(items) > 0)
        out.append(items.pop())

async def main() -> None:
    cond = asyncio.Condition()
    items: list[int] = []
    out: list[int] = []
    t = asyncio.create_task(consumer(cond, items, out))
    await asyncio.sleep(0)
    async with cond:
        items.append(99)
        cond.notify_all()
    await t
    print(out)

asyncio.run(main())
