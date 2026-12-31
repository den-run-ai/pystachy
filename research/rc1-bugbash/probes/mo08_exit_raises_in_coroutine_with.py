import asyncio

class CM:
    def __enter__(self) -> "CM":
        return self
    def __exit__(self, et, ev, tb) -> bool:
        raise OSError("exit failed")

async def main() -> None:
    try:
        with CM():
            await asyncio.sleep(0)
    except OSError as e:
        print("OSError", e)

asyncio.run(main())
