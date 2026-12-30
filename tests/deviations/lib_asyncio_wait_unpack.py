# asyncio.wait()'s two sets unpacked, as CPython's documentation shows: the program compiles, and
# the call raises NotImplementedError with a remedy where CPython runs it (lib/compatibility.md#asyncio)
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
