# A comparison that sorts another list, whose own comparison raises into a try inside the first:
# the inner list gets all its items back, and the outer sort goes on, so that a later raise
# leaves the outer list with all its items too, in the order reached (reverse= and key= as well)
class Key:
    def __init__(self, v: int) -> None:
        self.v = v
        self.tag: int = TAGS[0]
        TAGS[0] += 1

    def __lt__(self, other: "Key") -> bool:
        STEP[0] += 1
        step = STEP[0]
        if step == NEST[0]:
            try:
                INNER.sort(reverse=INNER_REV[0])
            except ValueError as e:
                print("inner:", e)
        if step == RAISE[0] or step == RAISE[1]:
            raise ValueError("stop at " + str(step))
        return self.v < other.v


TAGS = [0]
STEP = [0]
NEST = [0]
RAISE = [0, 0]
INNER_REV = [False]
INNER: list[Key] = []


def keys(n: int, seed: int) -> list[Key]:
    out: list[Key] = []
    x = seed
    for _ in range(n):
        x = (x * 1103515245 + 12345) % 2147483648
        out.append(Key(x // 65536 % 50))
    return out


def show(xs: list[Key]) -> str:
    # the items' order, which equal values take from the sort's stability: a checksum of their tags
    h = 0
    for k in xs:
        h = (h * 31 + k.tag + 1) % 1000000007
    return str(h)


def run(n: int, nest: int, inner_raise: int, outer_raise: int, rev: bool, keyed: bool) -> None:
    # the nested sort starts at the outer sort's comparison nest and raises at its inner_raise'th
    # (0: none); the outer sort raises at the comparison outer_raise of both (-1: none)
    global INNER
    TAGS[0] = 0
    outer = keys(n, n + nest)
    INNER = keys(30, nest)
    before = sorted([k.v for k in outer])
    STEP[0] = 0
    NEST[0] = nest
    RAISE[0] = nest + inner_raise if inner_raise > 0 else -1
    RAISE[1] = outer_raise
    INNER_REV[0] = not rev
    try:
        if keyed:
            outer.sort(key=lambda k: Key(-k.v if k.v % 4 == 0 else k.v), reverse=rev)
        else:
            outer.sort(reverse=rev)
        print("sorted", n, show(outer))
    except ValueError as e:
        print("outer:", e)
    print(len(outer), sorted([k.v for k in outer]) == before, show(outer))
    print(len(INNER), show(INNER))


for n in (5, 70, 200):
    for rev in (False, True):
        for keyed in (False, True):
            run(n, 3, 0, -1, rev, keyed)
            run(n, 4, 17, 4 * n, rev, keyed)
            run(n, 6, 40, 2 * n + 150, rev, keyed)
            run(n, 2, 0, 2 * n + 5, rev, keyed)
            run(n, 2, 9, 3 * n, rev, keyed)
