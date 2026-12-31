import asyncio

log: list[str] = []

async def gen():
    for i in range(3):
        log.append(f"yield {i}")
        yield i
    log.append("gen end")

async def main() -> None:
    try:
        async for v in gen():
            if v == 1:
                raise KeyError("consumer")
    except KeyError:
        log.append("caught")
    print(log)

asyncio.run(main())
