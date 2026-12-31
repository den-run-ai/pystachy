import asyncio

async def more(state: list[int]) -> bool:
    await asyncio.sleep(0)
    state[0] -= 1
    return state[0] >= 0

async def main() -> None:
    state = [3]
    n = 0
    while await more(state):
        n += 1
    print(n, state)

asyncio.run(main())
