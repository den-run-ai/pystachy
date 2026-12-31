# error: parameter 'code' of E.__init__() needs a type annotation: it is passed Node here and int at
# (a call of a class object passes a Node, a construction an int, which no one type holds: an
# error, not the runtime TypeError of a class object call whose argument __init__ does not take)
class Node:
    pass


class E(Exception):
    def __init__(self, code):
        self.code = code


class F(E):
    pass


first = E(3)
print(first.code)


def make(k: type[E], v: Node) -> None:
    try:
        raise k(v)
    except E as e:
        print(type(e.code).__name__)


make(F, Node())
