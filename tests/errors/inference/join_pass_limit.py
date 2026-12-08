# error: join_pass_limit.py:86: error: expected int | str | None, got float | int | str | None (a join would widen it to float | int | str | None, but joins take at most 8 passes after the first, and this program used them all: annotate it float | int | str | None)
# Each global is bound from the one before at module level and again in its setter, which
# widens it with a branch: every join in the chain needs another pass, and nine globals need
# more than the eight passes joins may take (docs/language/typing.md). The error names the
# limit and the type a join would have given the location.

g0 = 0


def set0(c: int) -> None:
    global g0
    if c > 0:
        g0 = 0.5


g1 = g0


def set1(c: int) -> None:
    global g1
    g1 = g0
    if c > 1:
        g1 = 's1'


g2 = g1


def set2(c: int) -> None:
    global g2
    g2 = g1
    if c > 2:
        g2 = None


g3 = g2


def set3(c: int) -> None:
    global g3
    g3 = g2
    if c > 3:
        g3 = 's3'


g4 = g3


def set4(c: int) -> None:
    global g4
    g4 = g3
    if c > 4:
        g4 = None


g5 = g4


def set5(c: int) -> None:
    global g5
    g5 = g4
    if c > 5:
        g5 = 's5'


g6 = g5


def set6(c: int) -> None:
    global g6
    g6 = g5
    if c > 6:
        g6 = None


g7 = g6


def set7(c: int) -> None:
    global g7
    g7 = g6
    if c > 7:
        g7 = 's7'


g8 = g7


def set8(c: int) -> None:
    global g8
    g8 = g7
    if c > 8:
        g8 = None


for c in range(10):
    set0(c)
    set1(c)
    set2(c)
    set3(c)
    set4(c)
    set5(c)
    set6(c)
    set7(c)
    set8(c)
    print([str(g0), str(g1), str(g2), str(g3), str(g4), str(g5), str(g6), str(g7), str(g8)])
