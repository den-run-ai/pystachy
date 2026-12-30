# pystachy: python-int
# A str method's width past 64 bits raises OverflowError after every argument is evaluated, as
# CPython converts it after evaluating them (#2236): fill() prints first. (A start or stop past 64
# bits, which CPython clamps, is a documented boundary: docs/python-int.md.)
def fill() -> str:
    print("fill")
    return "*"


def stop() -> int:
    print("stop")
    return 4


def big() -> int:
    print("big")
    return 1 << 80


s = "ab"
for k in range(3):
    try:
        if k == 0:
            print(s.ljust(big(), fill()))
        elif k == 1:
            print(s.center(1 << 70, fill()))
        else:
            print(s.rjust(-(1 << 70), fill()))
    except OverflowError:
        print("overflow")
print(s.ljust(4, fill()), s.rjust(3, fill()))
xs = [5, 6, 7]
print(xs.index(6, 0, stop()), "abcabc".find("c", 1, stop()), "abcabc".count("b", 1, stop()))
