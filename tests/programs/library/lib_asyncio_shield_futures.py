# A shield and a gathering where asyncio takes a future: ensure_future() gives each as it is (as
# CPython's shield() and gather() return futures), shield() shields each, wait() takes them in
# its set, and as_completed() yields them, and coroutines of their results, as they finish.
import asyncio


async def work(n: int) -> int:
    for _ in range(n):
        await asyncio.sleep(0)
    return n


async def main() -> None:
    s = asyncio.shield(work(1))
    f = asyncio.ensure_future(s)
    print("ensure_future(shield):", f is s, await f)
    g = asyncio.gather(work(2), work(1))
    h = asyncio.ensure_future(g)
    print("ensure_future(gather):", h is g, await h)
    print("shield(shield):", await asyncio.shield(asyncio.shield(work(2))))
    print("shield(gather):", await asyncio.shield(asyncio.gather(work(1), work(2))))
    done_shield = asyncio.shield(work(1))
    await done_shield
    print("shield(done shield):", await asyncio.shield(done_shield))

    shields = [asyncio.shield(work(3)), asyncio.shield(work(1))]
    done, pending = await asyncio.wait(shields)
    print("wait:", len(done), len(pending), sorted([d.result() for d in done]))
    first = [asyncio.shield(work(4)), asyncio.shield(work(1))]
    done, pending = await asyncio.wait(first, return_when=asyncio.FIRST_COMPLETED)
    print("wait first:", [d.result() for d in done], len(pending))
    for p in pending:
        await p
    gathers = [asyncio.gather(work(2)), asyncio.gather(work(1))]
    gdone, gpending = await asyncio.wait(gathers)
    print("wait gathers:", sorted([d.result() for d in gdone]), len(gpending))

    print("as_completed:", [await c for c in asyncio.as_completed([asyncio.shield(work(3)), asyncio.shield(work(1)), asyncio.shield(work(2))])])
    order = [asyncio.shield(work(2)), asyncio.shield(work(1))]
    async for fut in asyncio.as_completed(order):
        print("async for:", fut is order[1] or fut is order[0], fut.result())
    print("as_completed gathers:", [await c for c in asyncio.as_completed([asyncio.gather(work(2), work(2)), asyncio.gather(work(1))])])


asyncio.run(main())
