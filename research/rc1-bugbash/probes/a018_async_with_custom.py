import asyncio

class Res:
    def __init__(self, log: list[str]) -> None:
        self.log = log
    async def __aenter__(self):
        self.log.append("enter")
        return self
    async def __aexit__(self, et, ev, tb) -> bool:
        self.log.append("exit " + (et.__name__ if et is not None else "None"))
        return True

async def main() -> None:
    log: list[str] = []
    async with Res(log) as r:
        log.append("body")
    async with Res(log):
        raise ValueError("x")
    print(log)

asyncio.run(main())
