import asyncio

async def leaf(n: int) -> int:
    await asyncio.sleep(0)
    if n == 3:
        raise ArithmeticError("leaf 3")
    return n

async def mid(ns: list[int]) -> int:
    total = 0
    for n in ns:
        total += await asyncio.create_task(leaf(n))
    return total

async def main() -> None:
    print(await mid([1, 2]))
    try:
        await mid([1, 3, 5])
    except ArithmeticError as e:
        print("propagated", e)

asyncio.run(main())
