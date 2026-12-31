import asyncio

async def setter(fut: asyncio.Future[int]) -> None:
    await asyncio.sleep(0)
    fut.set_result(42)

async def main() -> None:
    loop = asyncio.get_running_loop()
    fut: asyncio.Future[int] = loop.create_future()
    asyncio.create_task(setter(fut))
    print(await fut, fut.done())

asyncio.run(main())
