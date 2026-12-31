import asyncio

class CM:
    async def __aenter__(self) -> "CM":
        print("enter")
        return self
    async def __aexit__(self, et, ev, tb) -> bool:
        print("exit", et is not None)
        return False

async def main() -> None:
    try:
        async with CM():
            raise KeyError("k")
    except KeyError as e:
        print("outer", e)

asyncio.run(main())
