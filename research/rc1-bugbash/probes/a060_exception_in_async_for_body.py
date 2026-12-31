import asyncio

async def gen():
    for i in range(5):
        yield i

async def main() -> None:
    try:
        async for i in gen():
            if i == 3:
                raise ValueError(i)
    except ValueError as e:
        print("raised at", e.args[0])

asyncio.run(main())
