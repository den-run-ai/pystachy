import asyncio

async def main() -> None:
    s = asyncio.Semaphore(3)
    await s.acquire()
    await s.acquire()
    print(s.locked())
    s.release()
    print(s.locked())
    b = asyncio.BoundedSemaphore(1)
    await b.acquire()
    b.release()
    try:
        b.release()
    except ValueError as e:
        print("ValueError", e)

asyncio.run(main())
