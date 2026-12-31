import asyncio

async def fail() -> int:
    await asyncio.sleep(0)
    raise ValueError("task failed")

async def gen():
    yield 1
    yield await asyncio.create_task(fail())

async def main() -> None:
    got = []
    try:
        async for v in gen():
            got.append(v)
    except ValueError as e:
        print(got, e)

asyncio.run(main())
