# error: find() returns int and ends without a value elsewhere
async def find(xs: list[int], k: int):
    for x in xs:
        if x == k:
            return x
    return


find([1, 2], 2).send(None)
