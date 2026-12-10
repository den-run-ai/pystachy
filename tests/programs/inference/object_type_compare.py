# type() comparisons of values annotated object, in a program where no module opts in to dynamic
# Any: the exact type of what each box holds (a bool's is not int, a subclass's object's is not
# its base), with the object on either side or a typed value on the other, two object values
# compared with each other, and both operands evaluated once, left to right


class Base:
    pass


class Derived(Base):
    pass


def make(k: int) -> object:
    if k == 0:
        return 1
    if k == 1:
        return True
    if k == 2:
        return Derived()
    if k == 3:
        return Base()
    return "s"


calls: list[int] = []


def note(k: int) -> int:
    calls.append(k)
    return k


base: object = Base()
for k in range(5):
    o = make(k)
    print(k, type(o) is int, type(o) == bool, type(o) is Derived, type(o) is Base, type(o) != str)
    print(k, int is type(o), Base == type(o), str is not type(o), type(base) is type(o), type(o) != type(base))
    print(k, type(make(note(k))) is type(make(note(k + 10))), type(make(note(k))) == type(base))
    print(k, type(k) is type(o), type(o) == type(k), type(Derived()) is type(o), type(o) is not type("t"))
print(calls)
