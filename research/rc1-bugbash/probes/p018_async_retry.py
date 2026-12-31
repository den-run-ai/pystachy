import asyncio

class Flaky:
    def __init__(self, fails):
        self.fails = fails
        self.calls = 0
    async def call(self):
        self.calls += 1
        await asyncio.sleep(0)
        if self.calls <= self.fails:
            raise ConnectionError(f"fail {self.calls}")
        return "ok"

async def retry(f, attempts):
    for i in range(attempts):
        try:
            return await f.call()
        except ConnectionError as e:
            print("retry after", e)
    return "gave up"

print(asyncio.run(retry(Flaky(2), 5)), asyncio.run(retry(Flaky(9), 2)))
