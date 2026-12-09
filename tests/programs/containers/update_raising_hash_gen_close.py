# set.update() and set.difference_update() of an object whose __iter__ yields close its generator
# when an element's __hash__ raises: its finally block runs before the caller's except block, as
# in CPython, and the elements taken before the raise stay (#1841)
class H:
    def __init__(self, n: int) -> None:
        self.n = n

    def __hash__(self) -> int:
        if self.n == 2:
            raise KeyError("hash")
        return self.n

    def __eq__(self, o: object) -> bool:
        return isinstance(o, H) and o.n == self.n


class Yields:
    def __iter__(self):
        try:
            yield H(1)
            yield H(2)
            yield H(3)
        finally:
            print("finally")


s: set[H] = set()
try:
    s.update(Yields())
except KeyError as e:
    print("KeyError", e)
print(len(s))
d: set[H] = {H(1), H(3)}
try:
    d.difference_update(Yields())
except KeyError as e:
    print("KeyError", e)
print(len(d))
t = set()
try:
    t.update(Yields())
except KeyError as e:
    print("KeyError", e)
print(len(t))
