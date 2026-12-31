# An async generator (PEP 525) that async for and an asynchronous comprehension iterate: its
# items, a break that skips the loop's else block, and a loop that runs it.
import asyncio


async def count(n: int):
    for i in range(n):
        await asyncio.sleep(0)
        yield i * 10


async def main() -> None:
    async for x in count(3):
        print("item", x)
    print([x async for x in count(4)])
    async for x in count(5):
        if x == 20:
            break
        print("before break", x)
    else:
        print("else not run")
    async for x in count(2):
        print("full", x)
    else:
        print("else ran")


asyncio.run(main())
