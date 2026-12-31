import asyncio

async def f() -> None:
    try:
        raise KeyError("first")
    except KeyError:
        await asyncio.sleep(0)
        raise ValueError("second")

async def main() -> None:
    try:
        await f()
    except ValueError as e:
        print(e)

asyncio.run(main())
