import asyncio

class Inner:
    def __init__(self) -> None:
        self.name = "inner"

class CM:
    async def __aenter__(self) -> Inner:
        await asyncio.sleep(0)
        return Inner()
    async def __aexit__(self, et, ev, tb) -> None:
        print("exit")

async def main() -> None:
    async with CM() as x:
        print(x.name)

asyncio.run(main())
