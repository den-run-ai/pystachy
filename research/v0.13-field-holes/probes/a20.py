class Base:
    def __init__(self) -> None:
        self.xs = []


class Left(Base):
    def put(self) -> None:
        self.xs.append(1)


class Right(Base):
    def put(self) -> None:
        self.xs.append("a")


a = Left()
b = Right()
a.put()
b.put()
print(a.xs, b.xs)
