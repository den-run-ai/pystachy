import asyncio
from enum import Enum

class St(Enum):
    A = 1
    B = 2
    C = 3

async def advance(s: St) -> St:
    await asyncio.sleep(0)
    return St(s.value % 3 + 1)

async def main() -> None:
    s = St.A
    seen = []
    for _ in range(4):
        s = await advance(s)
        seen.append(s.name)
    print(seen)

asyncio.run(main())
