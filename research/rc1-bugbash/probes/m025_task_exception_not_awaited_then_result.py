import asyncio

async def bad() -> int:
    raise ValueError("x")

async def main() -> None:
    t = asyncio.create_task(bad())
    await asyncio.sleep(0)
    print(t.done())
    try:
        t.result()
    except ValueError as e:
        print("result raised", e)

asyncio.run(main())
