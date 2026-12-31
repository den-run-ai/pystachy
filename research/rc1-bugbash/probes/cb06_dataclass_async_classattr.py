import asyncio
from dataclasses import dataclass

@dataclass
class Worker:
    name: str
    done: int = 0
    total_done = 0
    async def work(self, n: int) -> None:
        for _ in range(n):
            await asyncio.sleep(0)
            self.done += 1
            Worker.total_done += 1

async def main() -> None:
    ws = [Worker("a"), Worker("b")]
    await asyncio.gather(ws[0].work(2), ws[1].work(3))
    print(ws, Worker.total_done)

asyncio.run(main())
