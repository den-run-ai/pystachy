# Each iteration rebinds a, which drops the object the last one bound; the object of the last
# iteration stays bound after the loop until the function returns (#2148)
import gc
import weakref


class Node:
    pass


def churn() -> int:
    junk = [Node() for i in range(50000)]
    gc.collect()
    return len(junk)


def loop() -> None:
    rs: list[weakref.ref[Node]] = []
    for i in range(3):
        a = Node()
        rs.append(weakref.ref(a))
    n = churn()
    print("loop", [r() is None for r in rs], n)


loop()
