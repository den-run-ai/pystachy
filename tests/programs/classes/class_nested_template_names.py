# Other names of a nested class template, whose __init__ has unannotated parameters: an alias
# its outer class body binds, a class deriving from it, a subclass's own nested class of the
# same name through that subclass's objects, and a method local that shadows its name.
class Outer:
    class Inner:
        def __init__(self, v):
            self.v = v

    Alias = Inner

    def local(self) -> int:
        Inner = 5
        return Inner


class Sub(Outer):
    class Inner:
        def __init__(self, v):
            self.v = v * 10


class Derived(Outer.Inner):
    def twice(self) -> int:
        return self.v * 2


x = Outer.Alias(3)
print(type(x).__name__, type(x).__qualname__, isinstance(x, Outer.Inner), x.v)
o = Outer()
print(o.Alias(4).v, o.local(), Outer.Inner("s").v)
print(Sub.Inner(1).v, Outer.Inner(1).v, Sub().Inner(2).v, type(Sub.Inner(0)).__qualname__)
d = Derived(4)
print(d.twice(), isinstance(d, Outer.Inner), type(d).__name__)
