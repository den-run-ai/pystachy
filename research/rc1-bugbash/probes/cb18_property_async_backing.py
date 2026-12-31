import asyncio

class Cache:
    def __init__(self) -> None:
        self._v: int | None = None
    @property
    def ready(self) -> bool:
        return self._v is not None
    async def load(self) -> int:
        if self._v is None:
            await asyncio.sleep(0)
            self._v = 42
        return self._v

async def main() -> None:
    c = Cache()
    print(c.ready, await c.load(), c.ready, await c.load())

asyncio.run(main())
