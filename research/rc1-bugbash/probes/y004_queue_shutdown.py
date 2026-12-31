import asyncio

async def main() -> None:
    q: asyncio.Queue[int] = asyncio.Queue()
    q.put_nowait(1)
    q.shutdown()
    print(await q.get())
    try:
        await q.get()
    except asyncio.QueueShutDown:
        print("shut down")
    try:
        q.put_nowait(2)
    except asyncio.QueueShutDown:
        print("put refused")

asyncio.run(main())
