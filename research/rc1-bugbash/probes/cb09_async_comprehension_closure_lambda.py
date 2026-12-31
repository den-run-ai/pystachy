import asyncio

async def nums(n: int):
    for i in range(n):
        yield i

async def main() -> None:
    fs = [lambda x, i=i: x * i async for i in nums(3)]
    print([f(10) for f in fs])

asyncio.run(main())
