import asyncio

async def countdown(n: int, log: list[int]) -> int:
    steps = 0
    while n > 0:
        await asyncio.sleep(0)
        log.append(n)
        n -= 1
        steps += 1
    return steps

async def main() -> None:
    a: list[int] = []
    b: list[int] = []
    r = await asyncio.gather(countdown(3, a), countdown(2, b))
    print(r, a, b)

asyncio.run(main())
