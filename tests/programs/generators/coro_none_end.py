# An unannotated coroutine that returns a number on one path and ends by a bare return on another
# returns int | None, as a def does (#2298; it was rejected, tests/errors/generators/ until v0.15.1).
async def find(xs: list[int], k: int):
    for x in xs:
        if x == k:
            return x
    return


for k in [2, 3]:
    try:
        find([1, 2], k).send(None)
    except StopIteration as e:
        print(k, e.value, e.args)
