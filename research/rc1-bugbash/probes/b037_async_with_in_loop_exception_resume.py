import asyncio

class Guard:
    def __init__(self, i: int, log: list[str]) -> None:
        self.i = i
        self.log = log
    async def __aenter__(self) -> int:
        await asyncio.sleep(0)
        return self.i
    async def __aexit__(self, et, ev, tb) -> bool:
        self.log.append(f"{self.i}:{et.__name__ if et else '-'}")
        return et is KeyError

async def main() -> None:
    log: list[str] = []
    for i in range(3):
        async with Guard(i, log) as g:
            if g == 1:
                raise KeyError(g)
    print(log)

asyncio.run(main())
