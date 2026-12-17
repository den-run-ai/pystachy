# pystachy: dynamic-any
import sys


def test(a: int) -> None:
    x = a
    print(sys._getframe().f_locals["x"] is a, x > 0)


test(int("1000"))
