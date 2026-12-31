# Nested async with blocks that a cancellation unwinds call each __aexit__, the inner one first.
import asyncio


class Resource:
    def __init__(self, name: str, log: list[str]) -> None:
        self.name = name
        self.log = log

    async def __aenter__(self) -> "Resource":
        self.log.append(f"open {self.name}")
        await asyncio.sleep(0)
        return self

    async def __aexit__(self, a: object, b: object, c: object) -> None:
        self.log.append(f"close {self.name}")


async def use(log: list[str]) -> None:
    async with Resource("db", log):
        async with Resource("cache", log):
            await asyncio.sleep(10)


async def main() -> None:
    log: list[str] = []
    t = asyncio.create_task(use(log))
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    t.cancel()
    try:
        await t
    except asyncio.CancelledError:
        log.append("cancelled")
    print(log)


asyncio.run(main())
