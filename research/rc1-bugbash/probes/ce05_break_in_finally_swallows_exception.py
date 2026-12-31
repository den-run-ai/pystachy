import asyncio

async def f() -> str:
    for i in range(3):
        try:
            await asyncio.sleep(0)
            raise ValueError(i)
        finally:
            break
    return "loop ended"

print(asyncio.run(f()))
