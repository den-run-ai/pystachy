import asyncio

calls: list[int] = []

class K:
    def __init__(self, v: int) -> None:
        self.v = v
    def __eq__(self, o: object) -> bool:
        calls.append(self.v)
        return isinstance(o, K) and o.v == self.v

async def mk(v: int) -> K:
    await asyncio.sleep(0)
    return K(v)

async def main() -> None:
    rs = await asyncio.gather(mk(1), mk(2), mk(3))
    print(K(2) in rs, calls)

asyncio.run(main())
