# xh reads itself through the package (in f), so its code records where it ends; its submodule
# named ended keeps an initializer of its own
import subcyc.xh
import subcyc.xh.ended

n = 3


def f() -> int:
    return subcyc.xh.n
