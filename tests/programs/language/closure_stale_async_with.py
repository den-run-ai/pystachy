# A closure tests a variable that its owner binds again, then loops; an async with whose
# __aenter__ awaits suspends it, and the owner sets the variable to None meanwhile. The read at
# the loop's next start tests the variable again: CPython's TypeError.
import asyncio


class Gate:
    async def __aenter__(self) -> "Gate":
        await asyncio.sleep(0)
        return self

    async def __aexit__(self, a: object, b: object, c: object) -> None:
        return None


async def main() -> None:
    x: int | None = 5

    async def inner() -> None:
        if x is not None:
            for k in range(2):
                try:
                    print(k, x + 1)
                except TypeError as e:
                    print(k, "TypeError", e)
                async with Gate():
                    pass

    t = asyncio.create_task(inner())
    await asyncio.sleep(0)
    x = None
    await t


asyncio.run(main())
