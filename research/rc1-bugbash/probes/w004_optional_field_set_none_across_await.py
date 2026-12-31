import asyncio

class Conn:
    def __init__(self) -> None:
        self.sock: str | None = "open"
    async def use(self) -> str:
        if self.sock is not None:
            await asyncio.sleep(0)
            try:
                return self.sock.upper()
            except AttributeError:
                return "AttributeError"
        return "none"

async def closer(c: Conn) -> None:
    c.sock = None

async def main() -> None:
    c = Conn()
    t = asyncio.create_task(c.use())
    await asyncio.sleep(0)
    await closer(c)
    print(await t)

asyncio.run(main())
