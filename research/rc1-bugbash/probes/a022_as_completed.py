import asyncio

async def job(n: int) -> int:
    for _ in range(n):
        await asyncio.sleep(0)
    return n

async def main() -> None:
    order = []
    for fut in asyncio.as_completed([job(3), job(1), job(2)]):
        order.append(await fut)
    print(order)

asyncio.run(main())
