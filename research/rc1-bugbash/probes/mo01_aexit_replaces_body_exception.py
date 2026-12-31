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
        print("got", e)
    except ValueError as e:
        print("wrong one", e)

asyncio.run(main())
