import asyncio

class Service:
    async def run(self, n: int) -> int:
        await asyncio.sleep(0)
        return n + 1
