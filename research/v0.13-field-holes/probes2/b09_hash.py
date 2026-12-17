class B:
    def __init__(self):
        self.d = {}


class Key:
    def __init__(self, b: B):
        self.b = b

    def __hash__(self) -> int:
        self.b.d = {}
        return 17


b = B()
b.d[Key(b)] = 42
print(len(b.d))
