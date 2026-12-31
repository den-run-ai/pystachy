import asyncio

async def raiser(kind: int) -> None:
    await asyncio.sleep(0)
    if kind == 0:
        raise ValueError("v")
    elif kind == 1:
        raise TypeError("t")
    raise LookupError("l")

async def main() -> None:
    for k in range(3):
        try:
            await raiser(k)
        except (ValueError, TypeError) as e:
            print("VT", type(e).__name__)
        except Exception as e:
            print("other", type(e).__name__, e)

asyncio.run(main())
