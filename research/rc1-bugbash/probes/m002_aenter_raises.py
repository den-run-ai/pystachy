import asyncio

log: list[str] = []

class CM:
    async def __aenter__(self) -> "CM":
        raise KeyError("enter")
    async def __aexit__(self, et, ev, tb) -> bool:
        log.append("exit")
        return False

async def main() -> None:
    try:
        async with CM():
            log.append("body")
    except KeyError:
        log.append("caught")
    print(log)

asyncio.run(main())
