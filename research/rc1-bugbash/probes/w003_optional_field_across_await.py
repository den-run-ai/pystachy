import asyncio

class Conn:
    def __init__(self) -> None:
        self.sock: str | None = None
    async def use(self) -> str:
        if self.sock is not None:
            await asyncio.sleep(0)
            return self.sock.upper()
        return "none"

async def closer(c: Conn) -> None:
    await asyncio.sleep(0)
    c.sock = "reset"

async def main() -> None:
    c = Conn()
    c.sock = "open"
    r = await asyncio.gather(c.use(), closer(c))
    print(r[0])

asyncio.run(main())
