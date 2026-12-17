class Box:
    def __init__(self) -> None:
        self.d = {}


class Key:
    def __init__(self, b: Box) -> None:
        self.b = b

    def __hash__(self) -> int:
        self.b.d = {}
        return 1


b = Box()
k = Key(b)
b.d[k] = 7
print(len(b.d))
