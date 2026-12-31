# Tasks that each read their own Queue[str], which a dict comprehension makes, until a message
# ends them: every message reaches every subscriber, and gather(*tasks) waits for all.
import asyncio


async def subscriber(name: str, q: asyncio.Queue[str], log: list[str]) -> None:
    while True:
        msg = await q.get()
        if msg == "bye":
            return
        log.append(f"{name} <- {msg}")


async def main() -> None:
    queues = {n: asyncio.Queue[str]() for n in ["ann", "bob"]}
    log: list[str] = []
    subs = [asyncio.create_task(subscriber(n, q, log)) for n, q in queues.items()]
    for msg in ["hi", "news", "bye"]:
        for q in queues.values():
            await q.put(msg)
    await asyncio.gather(*subs)
    print(sorted(log))


asyncio.run(main())
