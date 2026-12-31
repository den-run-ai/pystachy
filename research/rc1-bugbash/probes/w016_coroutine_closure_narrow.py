import asyncio

def make(v: int | None):
    async def run() -> int:
        if v is None:
            return -1
        await asyncio.sleep(0)
        return v * 3
    return run

async def main() -> None:
    print(await make(2)(), await make(None)())

asyncio.run(main())
