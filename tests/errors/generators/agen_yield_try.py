# error: a yield where closing an async generator runs its code
# a yield in a try statement of an async generator, where closing it runs the finally block
# (CPython does so later, through the event loop): yield outside the try statement
async def items(n: int):
    try:
        yield n
    finally:
        print("closed")
