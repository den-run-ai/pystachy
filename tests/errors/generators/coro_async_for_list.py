# error: 'async for' requires an object with __aiter__ method, got list
async def run() -> None:
    async for x in [1, 2]:
        print(x)


run().send(None)
