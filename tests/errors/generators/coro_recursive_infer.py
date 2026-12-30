# error: cannot infer what count() returns: it calls itself before a return statement does
async def count(n):
    if n > 0:
        return await count(n - 1) + 1
    return 0


count(3).send(None)
