import asyncio

async def boom() -> int:
    await asyncio.sleep(0)
    raise RuntimeError("bang")

async def main() -> None:
    t = asyncio.create_task(boom())
    try:
        await t
    except RuntimeError as e:
        print("got", e)
    print(t.done(), type(t.exception()).__name__)

asyncio.run(main())
