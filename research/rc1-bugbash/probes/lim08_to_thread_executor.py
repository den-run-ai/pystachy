import asyncio

def blocking(x: int) -> int:
    return x * 2

async def main() -> None:
    print(await asyncio.to_thread(blocking, 4))

asyncio.run(main())
