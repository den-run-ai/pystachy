import asyncio

async def job(name: str, delay: int, out: list[str]) -> str:
    for _ in range(delay):
        await asyncio.sleep(0)
    out.append(name)
    return name.upper()

async def main() -> None:
    out: list[str] = []
    res = await asyncio.gather(job("a", 3, out), job("b", 1, out), job("c", 2, out))
    print(res, out)

asyncio.run(main())
