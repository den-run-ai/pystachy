import asyncio

class CM:
    async def __aenter__(self) -> "CM":
        return self
    async def __aexit__(self, et, ev, tb) -> None:
        print("exit")

async def g():
    async with CM():
        yield 1

async def main() -> None:
    async for v in g():
        print(v)

asyncio.run(main())
