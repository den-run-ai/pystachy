# Packs whose iteration runs code: a sole pack is taken once the call's other arguments are
# evaluated, and a generator that raises midway leaves the function uncalled; a pack among other
# arguments is taken where it stands, before the arguments after it run


def gen():
    print("gen start")
    yield 1
    raise ValueError("midway")


def steps():
    print("steps start")
    yield 1
    print("steps end")


def a():
    print("a")
    return 0


def b():
    print("b")
    return 9


def f(*args):
    print("called", args)
    return args


try:
    f(*gen())
except ValueError as e:
    print("ValueError:", e)
f(a(), *steps(), b())
xs = [1, 2]
f(*xs, xs.append(9))
f(xs.append(7), *xs)
ys = [1, 2]


def grow():
    ys.append(3)
    return 0


f(0, *ys, grow())
