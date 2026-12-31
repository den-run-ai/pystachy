import asyncio

class CM:
    async def __aenter__(self) -> "CM":
        return self
    async def __aexit__(self, et, ev, tb) -> bool:
        await asyncio.sleep(0)
        raise RuntimeError("from exit")

async def main() -> None:
    try:
        async with CM():
            raise ValueError("body")
    except RuntimeError as e:
        print("got", e, type(e.__context__).__name__)

asyncio.run(main())
