import asyncio

class Seen(set):
    def mark(self, x):
        new = x not in self
        self.add(x)
        return new

async def visit(seen: Seen, x: int) -> bool:
    await asyncio.sleep(0)
    return seen.mark(x)

async def main() -> None:
    s = Seen()
    print(await asyncio.gather(*[visit(s, x) for x in [1, 2, 1, 3, 2]]), sorted(s))

asyncio.run(main())
