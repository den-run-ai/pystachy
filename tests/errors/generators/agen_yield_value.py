# error: the value of a yield in an async generator (what asend() sends it) is not supported
# x = yield v in an async generator reads what asend() sends: yield as a statement
async def items(n: int):
    for i in range(n):
        got = yield i
        print(got)
