# e.args of the exceptions the run time raises: (message,), (), a KeyError's key, an OSError's
# (errno, strerror), a UnicodeEncodeError's five arguments
import math
import os


def args_of(k: int) -> tuple[object, ...]:
    d = {1: "a", 2: "b"}
    s = {"x": 1}
    t = {(1, "a"): 1}
    st = {3, 4}
    try:
        if k == 0:
            int("x")
        elif k == 1:
            print(d[5])
        elif k == 2:
            print(s["nope"])
        elif k == 3:
            print(t[(2, "b")])
        elif k == 4:
            print(t[(3, "c")])
        elif k == 5:
            st.remove(9)
        elif k == 6:
            d.pop(8)
        elif k == 7:
            print(1 // (k - 7))
        elif k == 8:
            print([1][3])
        elif k == 9:
            empty: list[int] = []
            print(next(iter(empty)))
        elif k == 10:
            open("/nonexistent/file.txt")
        elif k == 11:
            print(10.0 ** 400)
        elif k == 12:
            print(math.exp(1000))
        elif k == 13:
            "caf\u00e9".encode("ascii")
        elif k == 14:
            print(os.environ["PYSTACHY_SURELY_UNSET_VARIABLE"])
        elif k == 15:
            nothing: dict[str, int] = {}
            print(nothing.popitem())
        else:
            none: set[int] = set()
            print(none.pop())
    except Exception as e:
        print(type(e).__name__, repr(e))
        return e.args
    return ()


for k in range(17):
    print(k, args_of(k))
