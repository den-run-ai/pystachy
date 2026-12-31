import asyncio

async def layer(n: int) -> None:
    if n == 0:
        raise ValueError("bottom")
    try:
        await layer(n - 1)
    except ValueError as e:
        raise ValueError(f"{n}") from e

async def main() -> None:
    try:
        await layer(50)
    except ValueError as e:
        print(e)

asyncio.run(main())
