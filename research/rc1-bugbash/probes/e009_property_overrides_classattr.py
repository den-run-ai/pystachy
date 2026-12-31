class Base:
    size = 1
    def area(self) -> int:
        return self.size * self.size

class Dyn(Base):
    def __init__(self, n: int) -> None:
        self.n = n
    @property
    def size(self) -> int:
        return self.n + 1

print(Base().area(), Dyn(2).area())
