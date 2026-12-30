# A tuple display of items of several types, iterated where it is written: the loop variable
# takes the type a list display of the items would give them (their base class, T | None, a
# scalar union), and the items are evaluated in order before the first iteration
class Base:
    def name(self):
        return "base"


class Leap(Base):
    def name(self):
        return "leap"


class Code:
    NOT_FOUND = 404
    TEAPOT = 418


def at(x):
    print("eval", x)
    return x


for obj in (Base(), Leap()):
    print(obj.name())
for c in (Code.NOT_FOUND, Code.TEAPOT, 500):
    print(c)
for v in (1, 2.5, "x"):
    print(v)
for w in (1, None, 3):
    print(w is None, w)
print([str(u) for u in (1, 2.5)])
for e in (at("a"), at(2.5)):
    print("body", e)


def total():
    t = 0.0
    for k in (1, 2.5, 3):
        t += k
    return t


print(total())
