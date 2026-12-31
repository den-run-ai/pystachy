import asyncio

async def stage(n: int) -> int:
    await asyncio.sleep(0)
    if n == 2:
        raise ValueError("stage2")
    return n

async def pipeline() -> list[int]:
    out = []
    for i in range(4):
        try:
            out.append(await stage(i))
        except ValueError as e:
            out.append(-1)
            print("handled", e)
        finally:
            print("after", i)
    return out

print(asyncio.run(pipeline()))
