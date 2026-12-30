# pystachy: python-int
# insert()'s index past 64 bits raises OverflowError where the list takes it, after every argument
# is evaluated, as CPython converts it after evaluating them (#2236): item() prints first.
def item() -> int:
    print("item")
    return 42


def label() -> str:
    print("label")
    return "x"


def where(n: int) -> int:
    print("where")
    return n


xs: list[int] = [1, 2]
try:
    xs.insert(1 << 80, item())
except OverflowError:
    print("overflow")
try:
    xs.insert(-(1 << 80), item())
except OverflowError:
    print("overflow")
try:
    xs.insert(where(1 << 80), item())
except OverflowError:
    print("overflow")
n = 1 << 80
try:
    xs.insert(n, item())
except OverflowError:
    print("overflow")
names: list[str] = ["a"]
try:
    names.insert(1 << 80, label())
except OverflowError:
    print("overflow")
xs.insert(where(1), item())
print(xs, names)
