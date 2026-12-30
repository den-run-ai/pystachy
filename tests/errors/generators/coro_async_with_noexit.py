# error: 'Half' object does not support the asynchronous context manager protocol (missed __aexit__ method)
class Half:
    async def __aenter__(self) -> int:
        return 1


async def run() -> None:
    async with Half():
        print("not reached")


run().send(None)
