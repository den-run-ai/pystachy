import asyncio

async def f() -> None:
    try:
        raise ValueError("first")
    finally:
        await asyncio.sleep(0)

async def main() -> None:
    try:
        await f()
    except ValueError as e:
        print("caught", e)

asyncio.run(main())
