# Exception classes whose __init__ has parameters without annotations: one class each, whose
# parameters take the types its constructions pass, as if annotated. Each class below is typed
# by another kind of construction: raises in a function, a left-out default, None with another
# type, subclasses' super().__init__() and Base.__init__(self, ...), objects never raised, a
# function template, a closure, a lambda and a comprehension, calls of class objects, a chain of
# subclasses, each typing its base, and scalars of several types, which give their union


class AppError(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code
        self.msg = msg


def load(name: str) -> str:
    if name == "":
        raise AppError(400, "empty name")
    if not name.isalpha():
        raise AppError(422, f"bad name {name!r}")
    return name.upper()


for name in ["ok", "", "x1"]:
    try:
        print(load(name))
    except AppError as e:
        print(e.code + 1, e.msg, str(e), repr(e), e.args, type(e.code).__name__)


class Limits(Exception):
    def __init__(self, lo, hi, unit="s"):
        self.lo = lo
        self.hi = hi
        self.unit = unit


try:
    raise Limits(1.5, 2.5)
except Limits as e:
    print(e.hi - e.lo, e.unit, e.args, str(e))
try:
    raise Limits(0.0, 9.75, unit="ms")
except Limits as e:
    print(e.lo, e.hi, e.unit, e.args)


class Coded(Exception):
    def __init__(self, msg, code=None):
        super().__init__(msg)
        self.code = code


def f(n: int) -> None:
    if n > 1:
        raise Coded("big", n)
    raise Coded("small")


for n in [0, 5]:
    try:
        f(n)
    except Coded as e:
        print(e, e.code, e.code is None, e.args, repr(e))


class Hint(Exception):
    def __init__(self, msg, hint):
        super().__init__(msg)
        self.hint = hint


for h in [None, "try again"]:
    try:
        raise Hint("bad", h)
    except Hint as e:
        print(e, e.hint, e.hint is None)


class Node:
    def __init__(self, name: str) -> None:
        self.name = name


class At(Exception):
    def __init__(self, node, why):
        super().__init__(why)
        self.node = node


def check_node(n: Node | None) -> None:
    raise At(n, "bad node")


for nd in [Node("a"), None]:
    try:
        check_node(nd)
    except At as e:
        print(e.node.name if e.node is not None else "-", e)


class HttpError(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


class NotFound(HttpError):
    def __init__(self, path):
        super().__init__(404, f"no {path}")
        self.path = path


class Teapot(HttpError):
    def __init__(self) -> None:
        HttpError.__init__(self, 418, "teapot")


for exc in [HttpError(500, "boom"), NotFound("/x"), Teapot()]:
    try:
        raise exc
    except HttpError as e:
        print(type(e).__name__, e.code, e, e.args)
try:
    raise NotFound("/y")
except NotFound as e:
    print(e.path, e.code)


class Pair(Exception):
    def __init__(self, a, b):
        super().__init__(a, b)
        self.a = a
        self.b = b


class Plain(Exception):
    def __init__(self, a, b):
        self.a = a
        self.b = b


p = Pair(1, 2)
q = Plain(1, "two")
print(p.a + p.b, p.args, str(p), repr(p))
print(q.a, q.b, q.args, str(q), repr(q))


class Bad(Exception):
    def __init__(self, what):
        super().__init__(f"bad {what}")
        self.what = what


def check(x):
    if x < 0:
        raise Bad(x)
    return x


try:
    print(check(3))
    check(-2)
except Bad as e:
    print(e, e.what * 10)


def outer(n: int):
    def inner() -> None:
        raise Bad(n)
    return inner


try:
    outer(6)()
except Bad as e:
    print(e.what)
errs = [Bad(i) for i in range(3)]
mk = lambda k: Bad(k + 100)
print([e.what for e in errs], mk(9).what, str(mk(1)))


class Kind(Exception):
    def __init__(self, code):
        super().__init__(f"code {code}")
        self.code = code


class SubKind(Kind):
    pass


first = Kind(3)
print(first.code)


def make_kind(k: type[Kind], v: int) -> None:
    try:
        raise k(v)
    except Kind as e:
        print(type(e).__name__, e.code, e)


make_kind(SubKind, 9)
make_kind(Kind, 4)
kinds = {"e": Kind, "f": SubKind}
for name in ["e", "f"]:
    try:
        raise kinds[name](5)
    except Kind as e:
        print(name, e.code, type(e).__name__)


class Level0(Exception):
    def __init__(self, v):
        super().__init__(v)
        self.v = v


class Level1(Level0):
    def __init__(self, v, w):
        super().__init__(v)
        self.w1 = w


class Level2(Level1):
    def __init__(self, v, w):
        super().__init__(v, w)
        self.w2 = w


class Level3(Level2):
    def __init__(self, v, w):
        super().__init__(v, w)
        self.w3 = w


class Level4(Level3):
    def __init__(self, v, w):
        super().__init__(v, w)
        self.w4 = w


class Level5(Level4):
    def __init__(self, v, w):
        super().__init__(v, w)
        self.w5 = w


try:
    raise Level5(6, 'w')
except Level0 as e:
    print(type(e).__name__, e.v, e.args)



class Measure(Exception):
    def __init__(self, value, unit="m"):
        super().__init__(value, unit)
        self.value = value
        self.unit = unit


def check_measure(x: float) -> None:
    if x < 0:
        raise Measure(x)


for m in [Measure(3), Measure(2.5, "s"), Measure(True)]:
    print(m.value, type(m.value).__name__, m.args, str(m), repr(m), m.value == 3, isinstance(m.value, int))
try:
    check_measure(-1.5)
except Measure as e:
    print(e.value, e.value < 0, e)


class Missing(Exception):
    def __init__(self, key=None):
        super().__init__(key)
        self.key = key


def find(d: dict[str, int], k: str) -> int:
    if k not in d:
        raise Missing(k)
    if d[k] < 0:
        raise Missing(-1)
    if d[k] == 0:
        raise Missing()
    return d[k]


for k in ["a", "b", "c", "z"]:
    try:
        print(find({"a": 1, "c": -2, "z": 0}, k))
    except Missing as e:
        print("missing", repr(e.key), type(e.key).__name__, e, isinstance(e.key, str))
