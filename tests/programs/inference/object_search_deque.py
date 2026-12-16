from collections import deque


class Two:
    def __eq__(self, value: object) -> bool:
        return value == 2


xs = deque([1, 2, 3, 2])
s: object = "a"
x: object = Two()
y: object = [2]
print(s in xs, xs.count(s), y in xs, xs.count(y))
print(x in xs, xs.count(x), xs.index(x), xs.index(x, -2))
xs.remove(x)
print(list(xs))
try:
    xs.index(y)
except ValueError as exc:
    print(exc)
try:
    xs.remove(s)
except ValueError as exc:
    print(exc)


class Change:
    def __eq__(self, other: object) -> bool:
        xs.append(9)
        return True


mutate: object = Change()
print(mutate in xs)
try:
    xs.count(mutate)
except RuntimeError as exc:
    print(exc)
try:
    xs.remove(mutate)
except IndexError as exc:
    print(exc)
print(list(xs))
