import asyncio

async def job() -> int:
    await asyncio.sleep(0)
    return 3

async def main() -> None:
    seen: list[int] = []
    t = asyncio.create_task(job())
    t.add_done_callback(lambda fut: seen.append(fut.result()))
    await t
    await asyncio.sleep(0)
    print(seen)

asyncio.run(main())
