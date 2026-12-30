# asyncio.wait()'s two sets unpacked, as CPython's documentation shows: done, pending = await
# asyncio.wait(fs), here inside a try whose except clause does not run.
import asyncio


async def one() -> int:
    await asyncio.sleep(0)
    return 1


async def main() -> None:
    t = asyncio.create_task(one())
    try:
        done, pending = await asyncio.wait([t])
        print(len(done), len(pending))
    except NotImplementedError as e:
        print("NotImplementedError:", e)
    print(await t)


asyncio.run(main())
