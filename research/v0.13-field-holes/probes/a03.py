class Box:
    def __init__(self) -> None:
        self.d = {}


def key(b):
    b.d["first"] = 1
    return 2


b = Box()
b.d[key(b)] = "second"
print(b.d)
