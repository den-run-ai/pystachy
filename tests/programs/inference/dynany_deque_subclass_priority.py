# pystachy: dynamic-any
# A deque subclass on the right of a comparison through Any with a deque of other items: CPython
# asks the subclass first, so its items' methods run first, with the reflected operator (#1950)
from collections import deque
from typing import Any


class P:
    def __lt__(self, other: Any) -> bool:
        print("P.lt")
        return True

    def __gt__(self, other: Any) -> bool:
        print("P.gt")
        return False


class Q:
    def __lt__(self, other: Any) -> bool:
        print("Q.lt")
        return False

    def __gt__(self, other: Any) -> bool:
        print("Q.gt")
        return True


class D(deque[Q]):
    pass


def main() -> None:
    p: Any = deque([P()])
    q: Any = D([Q()])
    print(p < q)
    print(q < p)
    print(p > q)
    print(q > p)


main()
