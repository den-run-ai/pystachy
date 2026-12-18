# A field that an unannotated helper's result types (deferred until a store or read types it) is
# read first by reflection: vars(), getattr(), hasattr() and copy.copy() type it as a read does
import copy


def pick(k):
    return k * 2


def name_of(k):
    return "n" + str(k)


class B:
    def __init__(self):
        self.v = pick(1)
        self.s = name_of(2)
        self.o = None

    def set_o(self):
        self.o = pick(5)


b = B()
print(vars(b))
for k, v in vars(b).items():
    print(k, v)
print(dict(vars(b)))
print(getattr(b, "s"), hasattr(b, "v"))
c = copy.copy(b)
print(c.v, c.s, c.o)
b.set_o()
print(b.__dict__)
