import asyncio
from functools import partial

async def scale(x: int, k: int) -> int:
    await asyncio.sleep(0)
    return x * k

async def main() -> None:
    triple = partial(scale, k=3)
    print(await triple(4), await asyncio.gather(*[triple(i) for i in range(3)]))

asyncio.run(main())
