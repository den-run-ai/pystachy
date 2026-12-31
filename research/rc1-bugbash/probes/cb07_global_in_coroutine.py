import asyncio

log = []
state = 0

async def step(k: int) -> None:
    global state
    await asyncio.sleep(0)
    state = state * 10 + k
    log.append(state)

async def main() -> None:
    await asyncio.gather(step(1), step(2), step(3))
    print(state, log)

asyncio.run(main())
