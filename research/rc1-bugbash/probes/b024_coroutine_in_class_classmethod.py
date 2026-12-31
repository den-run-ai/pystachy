import asyncio

class Svc:
    instances = 0
    @classmethod
    async def create(cls, name: str) -> "Svc":
        await asyncio.sleep(0)
        cls.instances += 1
        s = cls()
        s.name = name
        return s
    def __init__(self) -> None:
        self.name = ""

async def main() -> None:
    a = await Svc.create("a")
    b = await Svc.create("b")
    print(a.name, b.name, Svc.instances)

asyncio.run(main())
