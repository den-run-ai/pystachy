# pystachy: python-int
# A coroutine of a module that promotes its ints returns ints past 64 bits whole: through await,
# through StopIteration.value and in str() and repr() of its StopIteration; a driver's step
# counter, a promoting int too, keeps StopIteration.value readable.
async def huge(n: int) -> int:
    return 2 ** n + 1


async def twice(n: int) -> int:
    return await huge(n) * 2


def run(c) -> int:
    steps = 0
    try:
        while True:
            c.send(None)
            steps += 1
            print("step", steps)
    except StopIteration as e:
        print("steps", steps)
        return e.value


print(run(twice(100)))
print(run(huge(3)))
c = huge(70)
try:
    c.send(None)
except StopIteration as e:
    print(str(e), repr(e))
