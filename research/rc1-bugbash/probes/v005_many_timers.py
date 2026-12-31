import asyncio

async def w(i: int, out: list[int]) -> None:
    await asyncio.sleep((i % 5) * 0.001)
    out.append(i % 5)

async def main() -> None:
    out: list[int] = []
    await asyncio.gather(*[w(i, out) for i in range(500)])
    print(len(out), out[:5], sorted(set(out)))

asyncio.run(main())
