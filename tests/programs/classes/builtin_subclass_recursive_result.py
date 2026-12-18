# A function compiled for a list subclass argument to a list[float] parameter that calls itself
# before a return statement: the call is taken to return the annotation's list[float], and the
# function then returns its argument, the subclass's object, as CPython does. The recursive
# call's result was a plain list there; the function is compiled again returning the subclass
class Vec(list[float]):
    def total(self) -> float:
        return sum(self)


def keep(v: list[float], n: int) -> list[float]:
    if n > 0:
        w = keep(v, n - 1)
        print(type(w).__name__, len(w))
    return v


k = keep(Vec([1.0, 2.5]), 2)
print(type(k).__name__, k.total())
p = keep([0.5], 1)
print(type(p).__name__, p)
