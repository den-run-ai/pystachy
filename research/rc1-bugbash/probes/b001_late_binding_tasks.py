import asyncio

async def main() -> None:
    tasks = []
    for i in range(3):
        async def w() -> int:
            await asyncio.sleep(0)
            return i
        tasks.append(asyncio.create_task(w()))
    print(await asyncio.gather(*tasks))

asyncio.run(main())
