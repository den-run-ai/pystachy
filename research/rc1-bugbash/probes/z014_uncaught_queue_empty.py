import asyncio

async def main() -> None:
    q: asyncio.Queue[int] = asyncio.Queue()
    print("empty?", q.empty())
    q.get_nowait()

asyncio.run(main())
