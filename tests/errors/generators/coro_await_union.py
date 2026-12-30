# error: await of a value of int | str is not supported
async def run(x: int | str) -> None:
    await x


run(1).send(None)
