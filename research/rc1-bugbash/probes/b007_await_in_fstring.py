import asyncio

async def name() -> str:
    await asyncio.sleep(0)
    return "ann"

async def main() -> None:
    print(f"hello {await name()}! {len(await name()):>3}")

asyncio.run(main())
