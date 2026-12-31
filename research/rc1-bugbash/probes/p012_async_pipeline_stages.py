import asyncio

async def stage(inq, outq, f):
    while True:
        x = await inq.get()
        if x is None:
            await outq.put(None)
            return
        await outq.put(f(x))

async def main():
    q1, q2, q3 = asyncio.Queue(), asyncio.Queue(), asyncio.Queue()
    t1 = asyncio.create_task(stage(q1, q2, lambda x: x + 1))
    t2 = asyncio.create_task(stage(q2, q3, lambda x: x * 10))
    for i in range(4):
        await q1.put(i)
    await q1.put(None)
    out = []
    while (v := await q3.get()) is not None:
        out.append(v)
    await asyncio.gather(t1, t2)
    print(out)

asyncio.run(main())
