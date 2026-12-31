import asyncio

async def inner(x: int) -> int:
    await asyncio.sleep(0)
    if x > 2:
        raise ValueError(f"too big: {x}")
    return x

async def main() -> None:
    for x in range(5):
        try:
            print(await inner(x))
        except ValueError as e:
            print("err", e, e.args)

asyncio.run(main())
