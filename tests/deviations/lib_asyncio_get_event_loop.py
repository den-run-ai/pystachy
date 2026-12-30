# asyncio.get_event_loop() where no loop runs and none was set makes one, as CPython 3.13 does,
# without CPython's DeprecationWarning "There is no current event loop" (lib/compatibility.md#asyncio)
import asyncio


async def answer() -> int:
    return 42


loop = asyncio.get_event_loop()
print(loop.run_until_complete(answer()))
loop.close()
