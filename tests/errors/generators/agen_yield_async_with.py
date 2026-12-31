# error: a yield where closing an async generator runs its code
# a yield in an async with block of an async generator, where closing it runs __aexit__: yield
# outside the block
class C:
    async def __aenter__(self) -> "C":
        return self

    async def __aexit__(self, a: object, b: object, c: object) -> None:
        pass


async def items(n: int):
    async with C():
        yield n
