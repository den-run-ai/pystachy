# gather() of coroutines and tasks that return None gives a list of None, as each child's result
# is (workers that only act).
import asyncio

done: list[str] = []


async def act(name: str) -> None:
    await asyncio.sleep(0)
    done.append(name)


async def main() -> None:
    print(await asyncio.gather(act("a"), act("b"), act("c")))
    t = asyncio.create_task(act("d"))
    u = asyncio.create_task(act("e"))
    print(await asyncio.gather(t, u), done)


asyncio.run(main())
