import asyncio

async def other() -> None:
    try:
        raise KeyError("other")
    except KeyError:
        await asyncio.sleep(0)

async def f() -> None:
    try:
        raise ValueError("mine")
    except ValueError:
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        raise

async def main() -> None:
    t = asyncio.create_task(other())
    try:
        await f()
    except ValueError as e:
        print("re-raised", e)
    await t

asyncio.run(main())
