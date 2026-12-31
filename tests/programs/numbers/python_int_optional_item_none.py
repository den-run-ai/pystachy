# pystachy: python-int
# A promoting int and an int | None item that holds None: CPython's TypeError, which names the
# operands in their order, rather than an OverflowError for the promoting int (#2234).
def g(big: int) -> None:
    ys: list[int | None] = [None, 1]
    for k in range(4):
        try:
            if k == 0:
                print(big + ys[0])
            elif k == 1:
                print(ys[0] * big)
            elif k == 2:
                print(big // ys[0])
            else:
                print(ys[1] - big)
        except TypeError as e:
            print("TypeError", e)


g(1 << 80)
