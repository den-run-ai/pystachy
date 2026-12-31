import asyncio

def ids():
    n = 0
    while True:
        n += 1
        yield n

async def user(name: str, g, out: list[str]) -> None:
    for _ in range(2):
        await asyncio.sleep(0)
        out.append(f"{name}{next(g)}")

async def main() -> None:
    g = ids()
    out: list[str] = []
    await asyncio.gather(user("a", g, out), user("b", g, out))
    print(out)

asyncio.run(main())
