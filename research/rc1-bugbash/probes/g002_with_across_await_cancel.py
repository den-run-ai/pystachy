import asyncio

class CM:
    def __init__(self, log: list[str]) -> None:
        self.log = log
    def __enter__(self) -> "CM":
        self.log.append("enter")
        return self
    def __exit__(self, et, ev, tb) -> bool:
        self.log.append("exit " + (et.__name__ if et else "None"))
        return False

async def work(log: list[str]) -> None:
    with CM(log):
        await asyncio.sleep(1)

async def main() -> None:
    log: list[str] = []
    t = asyncio.create_task(work(log))
    await asyncio.sleep(0)
    t.cancel()
    try:
        await t
    except asyncio.CancelledError:
        log.append("cancelled")
    print(log)

asyncio.run(main())
