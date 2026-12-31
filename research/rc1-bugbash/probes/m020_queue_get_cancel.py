import asyncio

async def main() -> None:
    q: asyncio.Queue[int] = asyncio.Queue()
    t = asyncio.create_task(q.get())
    await asyncio.sleep(0)
    t.cancel()
    try:
        await t
    except asyncio.CancelledError:
        print("get cancelled")
    q.put_nowait(5)
    print(await q.get())

asyncio.run(main())
