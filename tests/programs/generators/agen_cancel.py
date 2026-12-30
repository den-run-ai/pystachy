# A task cancelled while the async generator it iterates waits in its own await: the generator
# catches the CancelledError and yields again, or lets it propagate; throw() into the coroutine
# that iterates it goes into the generator's await too.
import asyncio


async def guarded():
    try:
        await asyncio.sleep(10)
    except asyncio.CancelledError:
        print("the generator caught the cancellation")
    yield 1
    yield 2


async def unguarded():
    await asyncio.sleep(10)
    yield 1


async def take_guarded() -> str:
    async for x in guarded():
        print("got", x)
    return "the loop ended"


async def take_unguarded() -> str:
    async for x in unguarded():
        print("got", x)
    return "not reached"


class Pause:
    def __await__(self):
        yield


async def catches_thrown():
    try:
        await Pause()
    except ValueError as e:
        print("the generator caught", e)
    yield "after the throw"


async def take_thrown() -> None:
    async for x in catches_thrown():
        print("got", x)
    print("the consumer finished")


async def main() -> None:
    t = asyncio.create_task(take_guarded())
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    t.cancel()
    print(await t, t.cancelled())
    u = asyncio.create_task(take_unguarded())
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    u.cancel()
    try:
        await u
    except asyncio.CancelledError:
        print("propagated", u.cancelled())


asyncio.run(main())
co = take_thrown()
co.send(None)
try:
    co.throw(ValueError("thrown in"))
except StopIteration:
    print("the driver saw the end")
