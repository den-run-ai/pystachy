import asyncio

async def g():
    try:
        yield 1
    finally:
        print("cleanup")

async def main() -> None:
    async for v in g():
        print(v)

asyncio.run(main())
