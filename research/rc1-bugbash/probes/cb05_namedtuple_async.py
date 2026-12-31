import asyncio
from typing import NamedTuple

class Res(NamedTuple):
    name: str
    code: int

async def get(n: str) -> Res:
    await asyncio.sleep(0)
    return Res(n, len(n))

async def main() -> None:
    rs = await asyncio.gather(get("ab"), get("c"))
    print(rs, [r.code for r in rs], rs[0].name)

asyncio.run(main())
