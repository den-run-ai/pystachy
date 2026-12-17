class Holder:
    def __init__(self) -> None:
        self.items: list[object] = []
        self.last: object = None
    def add(self, v: object) -> None:
        self.items.append(v)
        self.last = v
h = Holder()
h.add(1); h.add("two"); h.add([3])
print(h.items, h.last, h.items[0] == 1, h.last == [3], len(h.items))
