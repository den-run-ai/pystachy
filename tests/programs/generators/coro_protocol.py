# The coroutine protocol: send(None), throw(e) and close() run a coroutine through each await
# (PEP 380's delegation), and an object whose __await__ is a generator method is awaitable: its
# bare yields suspend every coroutine that awaits it, and what it returns is the await's value.
# CPython 3.13's errors: a finished coroutine cannot be resumed, a suspended one cannot be
# awaited again, a StopIteration that leaves one is RuntimeError (PEP 479), one that awaits
# after GeneratorExit is reported, one that runs cannot be resumed, and await of an object that
# is not awaitable raises TypeError.
from collections.abc import Coroutine, Generator


class Tick:
    def __init__(self, label: str) -> None:
        self.label = label

    def __await__(self) -> Generator[None, None, str]:
        print("tick", self.label)
        yield
        print("tock", self.label)
        return self.label.upper()


async def steps() -> str:
    a = await Tick("a")
    b = await Tick("b")
    return a + b


def drive(c) -> None:
    n = 0
    try:
        while True:
            c.send(None)
            n += 1
            print("suspended", n)
    except StopIteration as e:
        print("returned", e.value, "after", n)


drive(steps())

# a finished coroutine
done = steps()
drive(done)
try:
    done.send(None)
except RuntimeError as e:
    print("send:", e)
try:
    done.throw(ValueError("late"))
except RuntimeError as e:
    print("throw:", e)
done.close()
print("close of a finished coroutine: no error")


# throw() into a suspended coroutine, which handles it
async def guarded() -> str:
    try:
        await Tick("g")
    except ValueError as e:
        return "handled " + str(e)
    return "not thrown"


g = guarded()
g.send(None)
try:
    g.throw(ValueError("boom"))
except StopIteration as e:
    print("returned", e.value)


# throw() that the coroutine does not handle goes on to the caller; it has finished
async def plain() -> int:
    await Tick("p")
    return 1


p = plain()
p.send(None)
try:
    p.throw(KeyError("k"))
except KeyError as e:
    print("KeyError", e)
try:
    p.send(None)
except RuntimeError as e:
    print("send:", e)

# throw() into a coroutine that has not started raises at once, and finishes it
q = plain()
try:
    q.throw(OSError("never started"))
except OSError as e:
    print("OSError", e)
try:
    q.send(None)
except RuntimeError as e:
    print("send:", e)


# close() raises GeneratorExit where the coroutine awaits: its finally blocks run
async def cleanup() -> None:
    try:
        await Tick("c")
        await Tick("unreached")
    finally:
        print("finally runs")


c = cleanup()
c.send(None)
c.close()
print("closed")


async def stubborn() -> None:
    try:
        await Tick("s")
    except GeneratorExit:
        await Tick("after exit")


s = stubborn()
s.send(None)
try:
    s.close()
except RuntimeError as e:
    print("close:", e)
s.close()
print("closed twice")


# a coroutine suspended where it awaits cannot be awaited by another
async def outer(inner) -> None:
    await inner


inner = plain()
inner.send(None)
o = outer(inner)
try:
    o.send(None)
except RuntimeError as e:
    print("await:", e)
inner.close()


# a finished coroutine cannot be awaited
spent = plain()
drive(spent)
o2 = outer(spent)
try:
    o2.send(None)
except RuntimeError as e:
    print("await:", e)


# StopIteration that leaves a coroutine
async def leaks() -> None:
    raise StopIteration("inside")


try:
    leaks().send(None)
except RuntimeError as e:
    print("leak:", e)


# a running coroutine awaits itself
holder: list[Coroutine[None, None, None]] = []


async def selfish() -> None:
    await holder[0]


me = selfish()
holder.append(me)
try:
    me.send(None)
except ValueError as e:
    print("ValueError", e)


# await of objects that are not awaitable
async def bad_int(x: int) -> None:
    await x


async def bad_none() -> None:
    await None


async def bad_str(x: str) -> None:
    await x


async def bad_list(x: list[int]) -> None:
    await x


class Plain:
    pass


async def bad_obj(x: Plain) -> None:
    await x


for b in [bad_int(1), bad_none(), bad_str("s"), bad_list([1]), bad_obj(Plain())]:
    try:
        b.send(None)
    except TypeError as e:
        print("TypeError", e)


class Wrong:
    def __await__(self) -> int:
        return 5


async def bad_await() -> None:
    await Wrong()


try:
    bad_await().send(None)
except TypeError as e:
    print("TypeError", e)
