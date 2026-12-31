# error: an asynchronous generator expression (an await in a generator expression) is no iterable
# list() of a generator expression that awaits: an asynchronous generator, which CPython refuses
# with TypeError ('async_generator' object is not iterable); an asynchronous list comprehension,
# [await double(x) for x in xs], makes the list
async def double(x: int) -> int:
    return x * 2


async def main() -> None:
    print(list(await double(x) for x in [1, 2]))
