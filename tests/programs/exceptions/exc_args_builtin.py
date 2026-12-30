# e.args of the builtin exceptions a program raises: what the constructor took, kept through a
# re-raise, a chain and a store; str(e) and repr(e) as before
import sys


def show(e: BaseException) -> None:
    print(type(e).__name__, e.args, len(e.args), str(e), repr(e))


def raises(k: int) -> None:
    if k == 0:
        raise ValueError("bad value", 42)
    if k == 1:
        raise KeyError("missing")
    if k == 2:
        raise ValueError
    if k == 3:
        raise ValueError("")
    if k == 4:
        raise OSError(2, "No such file", "f.txt")
    if k == 5:
        raise OSError(1, "denied")
    if k == 6:
        raise TypeError(1.5, None, (1, "a"), True)
    if k == 7:
        raise RuntimeError()
    raise LookupError("last")


for k in range(9):
    try:
        raises(k)
    except Exception as e:
        show(e)

caught: list[Exception] = []
for k in range(3):
    try:
        raises(k)
    except Exception as e:
        caught.append(e)
for e in caught:
    print(e.args)

try:
    try:
        raise ValueError("inner", 1)
    except ValueError as e:
        print("inner", e.args)
        raise
except ValueError as e:
    print("re-raised", e.args)

try:
    try:
        raise KeyError(7)
    except KeyError as e:
        raise RuntimeError("outer", 2) from e
except RuntimeError as e:
    print("chained", e.args)
    c = e.__cause__
    if c is not None:
        print("cause", c.args)

try:
    assert 1 == 2, "not equal"
except AssertionError as e:
    print("assert", e.args)

try:
    assert 1 == 2
except AssertionError as e:
    print("bare assert", e.args)

for code in range(5):
    try:
        if code == 0:
            sys.exit()
        elif code == 1:
            sys.exit(3)
        elif code == 2:
            sys.exit("bye")
        elif code == 3:
            sys.exit((1, 2))
        else:
            raise SystemExit(None)
    except SystemExit as e:
        print("exit", e.args, repr(str(e)))

e2 = ValueError("made", 3)
print(e2.args, e2.args[0], e2.args[1:], "made" in e2.args)
a, b = e2.args
print(a, b)
for x in e2.args:
    print(type(x).__name__, x)

items = [1, 2]
try:
    raise ValueError("listed", items)
except ValueError as e:
    items.append(3)
    print(e.args, e.args[1] is items)
