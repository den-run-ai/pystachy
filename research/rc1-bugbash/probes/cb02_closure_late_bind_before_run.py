import asyncio

async def main() -> None:
    msg = "first"
    async def show() -> str:
        return msg
    c = show()
    msg = "second"
    print(await c)

asyncio.run(main())
