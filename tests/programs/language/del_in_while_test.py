# A while test runs before each pass, so it reads a local that the loop's body deleted on the
# pass before: UnboundLocalError, as for a read in the body (del_in_loop.py) (#2248)
def scalar() -> None:
    x = 1
    n = 0
    try:
        while (print("was", x), n < 3)[1]:
            del x
            n += 1
    except UnboundLocalError as e:
        print("scalar", n, e)


def items() -> None:
    xs = [1, 2, 3]
    n = 0
    try:
        while len(xs) > n:
            del xs
            n += 1
    except UnboundLocalError as e:
        print("items", n, e)


def text() -> None:
    s = "abc"
    n = 0
    try:
        while s.upper() and n < 3:
            n += 1
            del s
    except UnboundLocalError as e:
        print("text", n, e)


def last_pass() -> None:
    # only the last pass deletes it: the test that would end the loop raises
    x = 1
    n = 0
    try:
        while (print("was", x), n < 2)[1]:
            n += 1
            if n == 2:
                del x
        print("not reached")
    except UnboundLocalError as e:
        print("last_pass", n, e)


def nested() -> None:
    # the body of an inner loop deletes it
    x = 5
    n = 0
    try:
        while x > n:
            for i in range(1):
                del x
            n += 1
    except UnboundLocalError as e:
        print("nested", n, e)


def rebound(xs: list[int]) -> None:
    # the test's := binds it again before each pass
    i = 0
    while (x := xs[i]) > 0:
        print("body", x)
        del x
        i += 1
    print("rebound", x, i)


def left(xs: list[int]) -> None:
    # a break after the body's del leaves it unbound, though the test's := bound it
    i = 0
    while (x := xs[i]) > 0:
        del x
        break
    try:
        print(x)
    except UnboundLocalError as e:
        print("left", e)


def before(xs: list[int]) -> None:
    # the test reads it before its own := binds it again
    x = 9
    i = 0
    try:
        while [print("was", x), (x := xs[i])] and x > 0:
            del x
            i += 1
    except UnboundLocalError as e:
        print("before", i, e)


def restored() -> None:
    # the body binds it again after its del
    s = "a"
    n = 0
    while len(s) < 4:
        t = s
        del s
        s = t + "b"
        n += 1
    print("restored", s, n)


def never(flag: bool) -> None:
    # a del that no pass runs
    x = 3
    total = 0
    while x > 0:
        total += x
        x -= 1
        if flag:
            del x
    print("never", total, x)


scalar()
items()
text()
last_pass()
nested()
rebound([3, 2, 0])
left([3, 0])
before([3, 0])
restored()
never(False)
