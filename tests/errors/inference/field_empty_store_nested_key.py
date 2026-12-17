# error: expected str, got int
# An item assignment whose key's code fills the dict first: that fill types it (dict[str, int]),
# and the assignment is checked against that type; CPython stores both items (#118)
class Box:
    def __init__(self) -> None:
        self.d = {}


def key(b):
    b.d["first"] = 1
    return 2


b = Box()
b.d[key(b)] = "second"
print(b.d)
