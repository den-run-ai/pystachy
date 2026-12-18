# A tuple for the Sequence[T] parameter of a constructor whose class has a base and subclasses:
# tuple(args) of a tuple of a run-time length is that tuple, and a parameter whose default is a
# module's sentinel passes the class's own tuple on
from collections.abc import Sequence
from typing import Any, Final

_dummy: Final[Any] = object()


class Type:
    def __init__(self, line: int = -1) -> None:
        self.line = line

    def show(self) -> str:
        return "type"


class Instance(Type):
    def __init__(self, name: str, args: Sequence[Type], line: int = -1) -> None:
        super().__init__(line)
        self.name = name
        self.args = tuple(args)

    def show(self) -> str:
        return self.name + "[" + ", ".join([a.show() for a in self.args]) + "]"

    def copy_modified(self, *, args: list[Type] = _dummy) -> "Instance":
        return Instance(self.name, args if args is not _dummy else self.args, self.line)


class Group(Type):
    def __init__(self, kids: Sequence[Type] | None = None) -> None:
        super().__init__()
        self.kids: tuple[Type, ...] = ()
        if kids is not None:
            self.kids = tuple(kids)

    def show(self) -> str:
        return "group(" + ", ".join([k.show() for k in self.kids]) + ")"


class Many(Group):
    def __init__(self, kids: Sequence[Type]) -> None:
        super().__init__(kids)
        self.n = len(kids)


class Callable_(Type):
    def __init__(self, ret: Type, variables: Sequence[Instance] | None = None) -> None:
        super().__init__()
        self.ret = ret
        self.variables: tuple[Instance, ...]
        if variables is None:
            self.variables = ()
        else:
            self.variables = tuple(variables)

    def show(self) -> str:
        return "def [" + ", ".join([v.show() for v in self.variables]) + "] -> " + self.ret.show()

    def copy(self, ret: Type) -> "Callable_":
        return Callable_(ret, self.variables)


a = Instance("a", [])
b = Instance("b", [a, Type()])
c = b.copy_modified()
d = b.copy_modified(args=[a])
e = Instance("e", (a, b))
f = Callable_(a, [b, e])
g = f.copy(b)
h = Callable_(a)
for x in [a, b, c, d, e]:
    print(x.show(), len(x.args))
print(c.args is b.args, g.variables is f.variables, len(h.variables))
print(f.show(), g.show(), h.show())
n = Many(b.args)
m = Many((a, a, a))
print(n.show(), n.n, n.kids is b.args, m.show(), m.n, Many([]).show(), Group().show(), Many((a, Type())).n)
