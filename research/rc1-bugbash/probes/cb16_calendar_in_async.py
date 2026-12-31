import asyncio
import calendar

async def days(y: int, m: int) -> int:
    await asyncio.sleep(0)
    return calendar.monthrange(y, m)[1]

async def main() -> None:
    print(await asyncio.gather(*[days(2024, m) for m in range(1, 13)]))

asyncio.run(main())
