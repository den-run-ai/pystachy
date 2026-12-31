import asyncio

async def g():
    yield 1
    raise StopIteration

async def main() -> None:
    try:
        async for v in g():
            print(v)
    except RuntimeError as e:
        print("RuntimeError", e)

asyncio.run(main())
