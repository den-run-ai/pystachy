import asyncio

async def main() -> None:
    state: dict[str, int | None] = {"v": 1}
    async def reset() -> None:
        state["v"] = None
    v = state["v"]
    if v is not None:
        await reset()
        print(v + 1, state["v"])

asyncio.run(main())
