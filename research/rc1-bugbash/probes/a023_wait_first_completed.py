import asyncio

async def job(n: int) -> int:
    for _ in range(n):
        await asyncio.sleep(0)
    return n

async def main() -> None:
    tasks = [asyncio.create_task(job(n)) for n in (3, 1, 5)]
    done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    print(sorted(t.result() for t in done), len(pending))
    for t in pending:
        t.cancel()

asyncio.run(main())
