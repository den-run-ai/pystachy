import asyncio

async def f() -> list[int]:
    out = []
    for i in range(3):
        try:
            await asyncio.sleep(0)
            if i == 1:
                raise KeyError(i)
            out.append(i)
        finally:
            continue
    return out

print(asyncio.run(f()))
