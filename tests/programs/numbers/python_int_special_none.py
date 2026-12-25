# pystachy: python-int
# x.__repr__(), x.__str__(), x.__hash__() and x.__bool__() of an int | None in a module that opts
# in to promoting ints: None answers as CPython's does, and an int past 64 bits as itself (#2258)
def show(x: int | None) -> None:
    print(x.__repr__(), x.__str__(), x.__bool__(), x.__hash__())
    x.__repr__()
    x.__hash__()


def pick(k: int) -> int | None:
    if k == 0:
        return None
    return 3**k if k % 2 == 0 else -(7**k)


show(None)
show(0)
show(2**70)
show(-(2**64))
show(2**63)
for k in range(0, 60, 27):
    print(pick(k).__repr__(), pick(k).__hash__(), pick(k).__bool__(), pick(k).__str__())
