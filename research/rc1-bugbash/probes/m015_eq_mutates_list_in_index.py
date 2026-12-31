items: list["E"] = []

class E:
    def __init__(self, v: int) -> None:
        self.v = v
    def __eq__(self, o: object) -> bool:
        if len(items) < 6:
            items.append(E(-1))
        return isinstance(o, E) and o.v == self.v

items.extend([E(1), E(2), E(3)])
print(items.index(E(3)) if E(3) in items else -1, len(items))
