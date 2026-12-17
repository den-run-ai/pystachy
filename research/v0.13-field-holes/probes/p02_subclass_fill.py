class Base:
    def __init__(self):
        self.items = []

    def total(self) -> int:
        return sum(self.items)


class Sub(Base):
    def push(self, x: int):
        self.items.append(x)


s = Sub()
s.push(3)
s.push(4)
print(s.total(), Base().total())
