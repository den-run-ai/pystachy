import asyncio

async def main() -> None:
    t = asyncio.current_task()
    print(t is not None)
    print(len(asyncio.all_tasks()))

asyncio.run(main())
