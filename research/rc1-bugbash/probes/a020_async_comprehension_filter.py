import asyncio

async def nums(n: int):
    for i in range(n):
        yield i

async def main() -> None:
    sq = [i * i async for i in nums(6) if i % 2]
    d = {i: str(i) async for i in nums(3)}
    s = {i % 3 async for i in nums(9)}
    print(sq, d, sorted(s))

asyncio.run(main())
