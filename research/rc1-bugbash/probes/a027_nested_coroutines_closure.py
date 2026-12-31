import asyncio

def make(k: int):
    async def mul(x: int) -> int:
        await asyncio.sleep(0)
        return x * k
    return mul

async def main() -> None:
    m3 = make(3)
    m5 = make(5)
    print(await m3(2), await m5(2), await asyncio.gather(m3(1), m5(1)))

asyncio.run(main())
