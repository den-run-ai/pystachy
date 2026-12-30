# error: types.coroutine is not supported
import types


@types.coroutine
def pause():
    yield


async def run() -> None:
    await pause()


run().send(None)
