class A:
    def __init__(self):
        self.d = {}

    def count(self) -> int:
        return len(self.d)

    def put(self, k: str, v: list[int]):
        self.d[k] = v


a = A()
print(a.count())
a.put("x", [1, 2])
a.put("y", [])
print(a.count(), sorted(a.d), a.d["x"])
