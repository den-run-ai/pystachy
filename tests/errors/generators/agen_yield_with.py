# error: a yield where closing an async generator runs its code
# a yield in a with block of an async generator, where closing it runs __exit__: yield outside the
# block
class C:
    def __enter__(self) -> "C":
        return self

    def __exit__(self, a: object, b: object, c: object) -> None:
        pass


async def items(n: int):
    with C():
        yield n
