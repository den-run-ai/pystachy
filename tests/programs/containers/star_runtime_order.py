# The order of a call with a star whose length only the run time knows: the callee first, then
# the arguments in order, each star's items taken where it stands, but a sole star's once the
# keyword arguments are evaluated (as CPython's call takes it); a None to unpack raises CPython's
# TypeError once it is reached


def trace(name, value):
    print("eval", name)
    return value


class C:
    def m(self, *xs, k=None):
        return (xs, k)


def get(c):
    print("callee")
    return c


def f(*args, k=None):
    return (args, k)


xs = [1, 2]


def grow():
    xs.append(3)
    return "k"


print(get(C()).m(trace("a", 0), *trace("xs", [1, 2]), trace("b", 9), k=trace("k", "v")))
print(f(*xs, k=grow()))
xs = [1, 2]
print(f(0, *xs, k=grow()))


def maybe(flag):
    if flag:
        return [1, 2]
    return None


print(f(*maybe(True)))
try:
    print(f(*maybe(False)))
except TypeError as e:
    print("TypeError:", e)
