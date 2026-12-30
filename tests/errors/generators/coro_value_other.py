# error: the attributes of an exception (e.value) are not supported
# A function of the program's, called in the try statement's body, might raise a StopIteration of
# its own, whose value the coroutine did not return: e.value stays rejected there.
async def answer() -> int:
    return 42


def note() -> None:
    print("still running")


def run(c) -> int:
    try:
        c.send(None)
        note()
    except StopIteration as e:
        return e.value
    return 0


print(run(answer()))
