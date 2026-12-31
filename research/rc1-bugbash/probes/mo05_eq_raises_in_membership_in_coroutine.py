import asyncio

class K:
    def __init__(self, v: int) -> None:
        self.v = v
    def __eq__(self, o: object) -> bool:
        if isinstance(o, K) and o.v == 2:
            raise KeyError("eq on 2")
        return isinstance(o, K) and o.v == self.v

async def main() -> None:
    items = [K(1), K(2), K(3)]
    await asyncio.sleep(0)
    for probe in [K(1), K(3)]:
        try:
            print(probe in items)
        except KeyError as e:
            print("KeyError", e)

asyncio.run(main())
