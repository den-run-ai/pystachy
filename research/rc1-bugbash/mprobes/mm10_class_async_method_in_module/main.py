import asyncio
from svc import Service

async def main() -> None:
    s = Service()
    print(await s.run(2))

asyncio.run(main())
