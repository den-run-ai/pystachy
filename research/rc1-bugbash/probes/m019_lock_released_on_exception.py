import asyncio

async def main() -> None:
    lock = asyncio.Lock()
    try:
        async with lock:
            raise ValueError("inside")
    except ValueError:
        pass
    print(lock.locked())
    async with lock:
        print("reacquired", lock.locked())

asyncio.run(main())
