# A class attribute bound to None without an annotation takes T | None from the first other value
# the program gives it: here the subclasses' class bodies, whose objects read their own class's
# value, also through a base-typed parameter, and share one list until an object assigns its own.
class Base:
    values = None
    label = None

    def total(self) -> int:
        if self.values is None:
            return -1
        return sum(self.values)


class Ints(Base):
    values = [1, 2, 3]
    label = "ints"


class More(Ints):
    values = [10, 20]


class Reset(Ints):
    values = None


def show(b: Base) -> None:
    print(type(b).__name__, b.values, b.label, b.total(), isinstance(b, Ints))


for o in [Base(), Ints(), More(), Reset()]:
    show(o)
print(Base.values, Ints.values, More.values, Reset.values, Reset.label)
i = Ints()
i.values.append(4)
print(Ints.values, Ints().values, More.values)
i.values = [7]
print(i.values, Ints.values, i.total(), Ints().total())
