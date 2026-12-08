# pystachy: dynamic-any
# type() of an Any value that holds a Callable: the type of what the Callable was made from, a
# function, a bound method, a builtin or a class, whatever Callable type erased it.
from typing import Any, Callable


class Counter:
    def __init__(self, step: int) -> None:
        self.step = step

    def bump(self, value: int) -> int:
        return value + self.step


class Faster(Counter):
    def bump(self, value: int) -> int:
        return value + 2 * self.step


def increment(value: int) -> int:
    return value + 1


def adder(step: int) -> Callable[[int], int]:
    def add(value: int) -> int:
        return value + step

    return add


function: Callable[[int], int] = increment
closure: Callable[[int], int] = adder(3)
lam: Callable[[int], int] = lambda value: value - 1
method: Callable[[int], int] = Counter(1).bump
inherited: Callable[[int], int] = Faster(1).bump
builtin: Callable[[str], int] = len
joiner: Callable[[list[str]], str] = ",".join
conv: Callable[[str], int] = int
lower: Callable[[str], str] = str.lower

held: list[Any] = [function, closure, lam, method, inherited, builtin, joiner, conv]
for h in held:
    print(type(h), type(h).__name__, type(h).__qualname__, type(h).__module__)
names = ["function", "closure", "lambda", "method", "inherited", "len", "join", "int"]
for i in range(len(held)):
    print(names[i], [type(held[i]) is type(held[j]) for j in range(len(held))])

# the same types as values boxed directly, and other classes
f: Any = function
m: Any = method
b: Any = builtin
c: Any = conv
print(type(f) is type(increment), type(m) is type(Counter(5).bump), type(b) is type(len), type(c) is type(str))
print(type(f) == type(m), type(m) != type(b), type(b) is not type(c), type(c) is type)
print(type(f) is int, type(m) is Counter, type(c) is int, type(b) == type(3))

# a builtin type's method read through it: not a function's, a method's or a builtin's type
d: Any = lower
print(type(d), type(d).__name__, type(d).__qualname__, type(d) is type(f), type(d) is type(b), type(d) is type(m), type(d) is type(c))
print(lower("ABC"), method(1), inherited(4), conv("12"), joiner(["a", "b"]))
