import asyncio

async def job(d: float) -> float:
    await asyncio.sleep(d)
    return d

async def main() -> None:
    got = []
    try:
        for f in asyncio.as_completed([job(0.0), job(1.0)], timeout=0.05):
            got.append(await f)
    except TimeoutError:
        got.append(-1.0)
    print(got)

asyncio.run(main())
