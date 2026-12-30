# error: 'int' object does not support the asynchronous context manager protocol
async def run() -> None:
    async with 5:
        print("not reached")


run().send(None)
