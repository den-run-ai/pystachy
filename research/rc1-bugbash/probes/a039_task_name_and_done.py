import asyncio

async def nop() -> None:
    await asyncio.sleep(0)

async def main() -> None:
    t = asyncio.create_task(nop(), name="worker-1")
    print(t.get_name(), t.done())
    await t
    print(t.done(), t.result())

asyncio.run(main())
