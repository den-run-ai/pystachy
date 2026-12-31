class H:
    def __hash__(self) -> int:
        raise TypeError("unhashable H")

class S(set):
    pass

s = S()
try:
    s.add(H())
except TypeError as e:
    print("TypeError", e, len(s))
