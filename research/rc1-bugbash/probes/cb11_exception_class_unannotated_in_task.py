import asyncio

class JobError(Exception):
    def __init__(self, job, reason):
        super().__init__(f"{job}: {reason}")
        self.job = job

async def job(n: int) -> int:
    await asyncio.sleep(0)
    if n == 2:
        raise JobError(n, "bad input")
    return n

async def main() -> None:
    for n in range(3):
        t = asyncio.create_task(job(n))
        try:
            print(await t)
        except JobError as e:
            print("failed", e.job, e, e.args)

asyncio.run(main())
