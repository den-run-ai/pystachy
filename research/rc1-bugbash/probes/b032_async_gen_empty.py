import asyncio

async def empty(n: int):
    for i in range(n):
        yield i

async def main() -> None:
    print([x async for x in empty(0)])
    async for _ in empty(0):
        print("never")
    print("done")

asyncio.run(main())
