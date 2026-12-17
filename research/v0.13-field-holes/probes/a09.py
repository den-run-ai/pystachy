class Box:
    def __init__(self) -> None:
        self.d = {}


def reset(b):
    b.d = {}
    return []


b = Box()
unused = reset(b)
b.d["ab"] = 7
key = "".join(["a", "b"])
print(len(unused), b.d.get(key, -1))
