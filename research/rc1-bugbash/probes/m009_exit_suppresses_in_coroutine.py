import asyncio

class Quiet:
    def __enter__(self) -> "Quiet":
        return self
    def __exit__(self, et, ev, tb) -> bool:
        return True

async def work() -> str:
    with Quiet():
        await asyncio.sleep(0)
        raise ValueError("hidden")
    return "after"

print(asyncio.run(work()))
