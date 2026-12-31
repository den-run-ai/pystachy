import asyncio

class A:
    def __init__(self) -> None:
        self.v = 1
class B:
    def __init__(self) -> None:
        self.w = "b"

async def show(x: A | B) -> str:
    if isinstance(x, A):
        await asyncio.sleep(0)
        return f"A{x.v}"
    await asyncio.sleep(0)
    return "B" + x.w

async def main() -> None:
    print(await show(A()), await show(B()))

asyncio.run(main())
