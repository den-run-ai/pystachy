import asyncio

class MyErr(Exception):
    def __init__(self, code, detail):
        super().__init__(code, detail)
        self.code = code

async def fail() -> None:
    await asyncio.sleep(0)
    raise MyErr(7, "seven")

async def main() -> None:
    try:
        await fail()
    except MyErr as e:
        print(e.code, e.args, str(e))

asyncio.run(main())
