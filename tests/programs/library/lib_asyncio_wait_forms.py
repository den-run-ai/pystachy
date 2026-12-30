# asyncio.wait() of a set of tasks, and of a future made by the loop, which a callback finishes.
import asyncio


async def one(n: int) -> int:
    await asyncio.sleep(0)
    return n


async def main() -> None:
    t = asyncio.create_task(one(1))
    u = asyncio.create_task(one(2))
    done, pending = await asyncio.wait({t, u})
    print(sorted(x.result() for x in done), len(pending))
    loop = asyncio.get_running_loop()
    f = loop.create_future()
    loop.call_soon(f.set_result, None)
    done2, pending2 = await asyncio.wait([f])
    print(len(done2), f in done2, f.result())


asyncio.run(main())
