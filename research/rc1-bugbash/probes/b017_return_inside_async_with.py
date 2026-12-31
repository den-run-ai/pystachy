import asyncio

class CM:
    def __init__(self, log: list[str]) -> None:
        self.log = log
    async def __aenter__(self) -> "CM":
        self.log.append("enter")
        return self
    async def __aexit__(self, et, ev, tb) -> None:
        self.log.append(f"exit {et}")

async def f(log: list[str]) -> int:
    async with CM(log):
        return 5

async def main() -> None:
    log: list[str] = []
    print(await f(log), log)

asyncio.run(main())
